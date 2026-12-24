"""Preview or explicitly run one bounded workload during a controlled session."""

import argparse
from collections import deque
from contextlib import nullcontext
import csv
from datetime import timedelta
import multiprocessing as mp
import os
from pathlib import Path
import platform
import shutil
import signal
import tempfile
import time

import psutil

from sentinel.collection.journal import Event, save_event
from sentinel.collection.session import DEVICE_ID, FIELDS, SCHEMA_VERSION, parse_utc, read_metadata, utc_now, valid_session_id

MIB = 1024**2
RAM_MIB = 32
DISK_MIB = 16
CPU_TICK_S = 0.1
CPU_BUDGET_S = 0.035
WORKLOADS = {
    "cpu_spike": (True, False, False),
    "memory_burst": (False, True, False),
    "disk_io_burst": (False, False, True),
    "mixed_resources": (True, True, True),
}


def _preflight(session_path: Path, workload: str) -> tuple[dict, float]:
    metadata = read_metadata(session_path.with_suffix(".json"))
    alias = metadata.get("device_id", "")
    if (
        metadata.get("source_type") != "controlled_local" or metadata.get("status") != "running"
        or metadata.get("schema_version") != SCHEMA_VERSION or metadata.get("platform") != platform.system()
        or not isinstance(alias, str) or not DEVICE_ID.fullmatch(alias) or alias == "unverified-device"
        or not valid_session_id(metadata.get("session_id"))
    ):
        raise ValueError("start a controlled_local collector session on this device first")
    if metadata.get("intended_label") != "unknown":
        raise ValueError("use an unknown intended label for the controlled session")
    parse_utc(metadata.get("start_time_utc"))
    interval = float(metadata["sample_interval_s"])
    if not 0.1 <= interval <= 4:
        raise ValueError("use a sampling interval between 0.1 and 4 seconds for this test")
    with session_path.with_suffix(".csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("controlled session uses an unexpected CSV header")
        recent = deque(reader, maxlen=2)
    if len(recent) < 2 or any(row["session_id"] != metadata["session_id"] for row in recent):
        raise ValueError("wait until the controlled session has recorded two baseline samples")
    freshness = (utc_now() - parse_utc(recent[-1]["timestamp_utc"])).total_seconds()
    if not 0 <= freshness <= 2 * interval + 1:
        raise ValueError("the last telemetry sample is stale")

    _, memory, disk = WORKLOADS[workload]
    if psutil.cpu_percent(interval=0.25) >= 80:
        raise ValueError("system CPU is already at or above 80% during the headroom check")
    if psutil.virtual_memory().available < (512 + (RAM_MIB if memory else 0)) * MIB:
        raise ValueError("insufficient available RAM for a bounded trial")
    if disk and shutil.disk_usage(session_path.parent).free < (256 + DISK_MIB) * MIB:
        raise ValueError("disk trial needs the file budget and 256 MiB free headroom")
    return metadata, interval


def _work(load: tuple[bool, bool, bool], seconds: int, scratch: Path, connection) -> None:
    """One worker, bounded by its own clock and a separate parent deadline."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    cpu, memory, disk = load
    with connection:
        connection.send(("start", utc_now()))
        start = time.monotonic()
        end = start + seconds
        allocation = bytearray(RAM_MIB * MIB) if memory else None
        if allocation is not None:
            for page in range(0, len(allocation), 4096):
                allocation[page] = 1
        handle = scratch.open("x+b") if disk else nullcontext()
        spin_seconds = 0.0
        with handle as file:
            payload = b"\x5a" * MIB if disk else None
            operations = 0
            ticks = int(seconds / CPU_TICK_S)
            for tick in range(ticks):
                now = time.monotonic()
                if now >= end:
                    break
                tick_end = min(end, start + (tick + 1) * CPU_TICK_S)
                cpu_end = time.process_time() + CPU_BUDGET_S
                if disk and operations < (tick + 1) * (2 * DISK_MIB) // ticks:
                    if operations < DISK_MIB:
                        file.write(payload)
                        if operations == DISK_MIB - 1:
                            file.flush()
                            os.fsync(file.fileno())
                            file.seek(0)
                    else:
                        file.read(MIB)
                    operations += 1
                if cpu:
                    spin_start = time.process_time()
                    while time.process_time() < cpu_end and time.monotonic() < tick_end:
                        pass
                    spin_seconds += time.process_time() - spin_start
                time.sleep(max(0.0, tick_end - time.monotonic()))
        if (disk and operations != 2 * DISK_MIB) or (cpu and spin_seconds < 0.01):
            raise RuntimeError("workload did not complete the planned operations before its deadline")
        del allocation
        connection.send(("end", utc_now()))


def _run_workload(workload: str, seconds: int, scratch: Path) -> tuple[dict, str]:
    context = mp.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    timestamps = {}
    outcome = "finished"
    with receiver, sender:
        worker = context.Process(target=_work, args=(WORKLOADS[workload], seconds, scratch, sender), daemon=True)
        worker.start()
        sender.close()
        try:
            worker.join(timeout=seconds + 5)
            if worker.is_alive():
                outcome = "timeout"
            elif worker.exitcode != 0:
                outcome = f"worker_exit_{worker.exitcode}"
        except KeyboardInterrupt:
            outcome = "cancelled"
        finally:
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=2)
                if worker.is_alive():
                    worker.kill()
                    worker.join(timeout=2)
            if not worker.is_alive():
                worker.close()
        try:
            while receiver.poll():
                phase, stamp = receiver.recv()
                timestamps[phase] = stamp
        except EOFError:
            pass
    if outcome == "finished" and not {"start", "end"} <= timestamps.keys():
        outcome = "missing_worker_timestamps"
    return timestamps, outcome


def run_trial(session_path: Path, workload: str, seconds: int) -> str:
    session_path = session_path.resolve().with_suffix(".csv")
    directory = session_path.parent
    lock = directory / f".{session_path.stem}.scenario.lock"
    lock_handle = lock.open("x", encoding="utf-8")
    try:
        lock_handle.close()
        metadata, interval = _preflight(session_path, workload)
        identifier = metadata["session_id"]
        if any((directory / "events").glob(f"event_{identifier}_*.json")):
            raise ValueError("use a new independent session for this trial")
        print(f"Running {workload} for up to {seconds} seconds. Ctrl+C cancels.", flush=True)
        with tempfile.TemporaryDirectory(prefix=".sentinel-trial-", dir=directory) as temporary:
            timestamps, outcome = _run_workload(workload, seconds, Path(temporary) / "trial.bin")
        if "start" not in timestamps:
            return outcome
        start = timestamps["start"]
        end = timestamps.get("end", utc_now())
        recovery_end = end
        if outcome == "finished":
            try:
                time.sleep(max(4, 2 * interval))
            except KeyboardInterrupt:
                pass
            recovery_end = utc_now()

        final = read_metadata(session_path.with_suffix(".json"))
        if final.get("end_time_utc"):
            session_end = parse_utc(final["end_time_utc"])
            if session_end < end:
                outcome = "collector_stopped_during_workload"
            end = min(end, session_end)
            recovery_end = min(recovery_end, session_end)
        phases = (
            (parse_utc(metadata["start_time_utc"]), start, "baseline", "unknown", "collector session start and worker start"),
            (start, end, "workload", "anomaly" if outcome == "finished" else "unknown", f"worker timestamps and process outcome: {outcome}"),
            (end, recovery_end, "recovery", "unknown", "worker end and recovery observation window"),
        )
        for lower, upper, phase, label, method in phases:
            if final.get("end_time_utc"):
                upper = min(upper, session_end)
            if lower < upper:
                path = save_event(directory, Event(identifier, lower, upper, workload, label, "controlled_local", method, phase=phase))
                print(f"Recorded {phase} ({label}) in {path}")
        return outcome
    finally:
        lock_handle.close()
        lock.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=WORKLOADS)
    parser.add_argument("--seconds", type=int, choices=range(4, 21), default=8, metavar="4..20")
    parser.add_argument("--session", type=Path, help="Path of a running controlled_local CSV or its JSON sidecar")
    parser.add_argument("--execute", action="store_true", help="Confirm permission to run active load on this device")
    args = parser.parse_args()
    cpu, memory, disk = WORKLOADS[args.scenario]
    print(
        f"{args.scenario}: {args.seconds}s, CPU {'up to 35% of one logical CPU' if cpu else 'no spin loop'}, "
        f"RAM payload {RAM_MIB if memory else 0} MiB, disk write/read {DISK_MIB if disk else 0} MiB each."
    )
    if not args.execute:
        print("Preview only. No workload or files created.")
        return
    if args.session is None:
        parser.error("--execute requires --session pointing to an authorized controlled_local capture")
    try:
        outcome = run_trial(args.session, args.scenario, args.seconds)
    except (OSError, ValueError, KeyError, psutil.Error) as exc:
        parser.exit(1, f"Trial refused or interrupted: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Trial cancelled.\n")
    print(f"Trial outcome: {outcome}")
    if outcome != "finished":
        parser.exit(130 if outcome == "cancelled" else 1)


if __name__ == "__main__":
    main()
