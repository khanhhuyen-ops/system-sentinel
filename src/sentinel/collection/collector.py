"""Passive machine-level telemetry collector; no privilege escalation or stress tests."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import math
import os
from pathlib import Path
import shutil
import time
import tomllib

import psutil

from sentinel.collection.session import (
    DEVICE_ID, FIELDS, LABELS, LOCAL_SOURCES, RATE_FIELDS, UNAVAILABLE_FIELDS, Session, utc_now,
)

SMOKE_SOURCE = "sandbox_smoke_test"
DEFAULT_MIN_FREE_MIB = 64
MIB = 1024**2


@dataclass(frozen=True)
class Counters:
    read: int | None
    write: int | None
    recv: int | None
    sent: int | None

    def values(self) -> tuple[int | None, ...]:
        return self.read, self.write, self.recv, self.sent


def _read_metric(function, *args, **kwargs):
    if function is None:
        return None
    try:
        return function(*args, **kwargs)
    except (OSError, psutil.Error, NotImplementedError):
        return None


def read_counters() -> Counters:
    # psutil's nowrap cache would hide decreases in the source counters.
    disk = _read_metric(psutil.disk_io_counters, nowrap=False)
    net = _read_metric(psutil.net_io_counters, nowrap=False)
    return Counters(
        getattr(disk, "read_bytes", None), getattr(disk, "write_bytes", None),
        getattr(net, "bytes_recv", None), getattr(net, "bytes_sent", None),
    )


def rate(current: int | None, previous: int | None, elapsed: float) -> float | None:
    if current is None or previous is None or elapsed <= 0 or current < previous:
        return None
    return (current - previous) / elapsed


def _cpu_temperature() -> float | None:
    groups = _read_metric(getattr(psutil, "sensors_temperatures", None)) or {}
    temperatures = [
        sensor.current
        for name in ("coretemp", "k10temp", "cpu_thermal", "cpu-thermal", "zenpower")
        for sensor in groups.get(name, ())
        if sensor.current is not None and math.isfinite(sensor.current)
    ]
    return max(temperatures, default=None)


def _telemetry(output_dir: Path) -> dict:
    cpu = _read_metric(psutil.cpu_percent, interval=None)
    ram = _read_metric(psutil.virtual_memory)
    swap = _read_metric(psutil.swap_memory)
    frequency = _read_metric(getattr(psutil, "cpu_freq", None))
    load = _read_metric(getattr(os, "getloadavg", None))
    disk_usage = _read_metric(psutil.disk_usage, str(output_dir))
    pids = _read_metric(psutil.pids)
    return {
        "cpu_percent": cpu,
        "ram_percent": getattr(ram, "percent", None),
        "ram_available_bytes": getattr(ram, "available", None),
        "swap_percent": getattr(swap, "percent", None),
        "process_count": len(pids) if pids is not None else None,
        "cpu_frequency": getattr(frequency, "current", None) or None,
        "system_load": load[0] if load else None,
        "disk_usage_percent": getattr(disk_usage, "percent", None),
        "cpu_temperature": _cpu_temperature(),
        "gpu_utilization": None,
        "gpu_memory_usage": None,
        "gpu_temperature": None,
    }


def collect(
    output_dir: Path, interval: float, count: int | None, scenario: str, label: str,
    *, duration_s: float | None = None, source_type: str = SMOKE_SOURCE,
    device_id: str | None = None, notes: str = "", flush_every: int = 1,
    min_free_mib: int = DEFAULT_MIN_FREE_MIB,
) -> Path:
    """Record one bounded or manually stopped session. Returns the raw CSV path."""
    if not 0.1 <= interval <= 3600:
        raise ValueError("interval must be between 0.1 and 3600 seconds")
    if count is not None and (type(count) is not int or count < 1):
        raise ValueError("count must be positive")
    if duration_s is not None and (not math.isfinite(duration_s) or duration_s <= interval):
        raise ValueError("duration must be finite and greater than the sampling interval")
    if label not in LABELS:
        raise ValueError("invalid scenario label")
    if not scenario.strip() or len(scenario) > 80 or any(c in scenario for c in "\r\n"):
        raise ValueError("scenario must be a non-empty single line of up to 80 characters")
    if source_type not in (*LOCAL_SOURCES, SMOKE_SOURCE):
        raise ValueError("invalid source type for a passive telemetry session")
    if source_type in LOCAL_SOURCES and not device_id:
        raise ValueError("local sources require a pseudonymous --device-id")
    device_id = device_id or "unverified-device"
    if not DEVICE_ID.fullmatch(device_id) or (source_type in LOCAL_SOURCES and device_id == "unverified-device"):
        raise ValueError("device ID must be a pseudonym using letters, digits, underscore or hyphen")
    if type(flush_every) is not int or flush_every < 1 or type(min_free_mib) is not int or min_free_mib < 0:
        raise ValueError("flush_every must be positive and min_free_mib must be non-negative")
    output_dir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output_dir).free < min_free_mib * MIB:
        raise ValueError(f"less than {min_free_mib} MiB free at {output_dir}")
    started_at = time.monotonic()
    session = Session.start(
        output_dir, interval=interval, count=count, duration_s=duration_s,
        scenario=scenario, label=label, source_type=source_type, device_id=device_id, notes=notes,
    )
    samples = 0
    reason = "error"
    deadline = started_at + duration_s if duration_s is not None else math.inf
    next_space_check = started_at + 30
    print(f"Collecting to {session.csv_path}. Ctrl+C to stop.", flush=True)
    try:
        with session.csv_path.open("x", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            file.flush()
            previous = read_counters()
            _read_metric(psutil.cpu_percent, interval=None)  # discard the initial reading
            previous_time = time.monotonic()
            while count is None or samples < count:
                due = min(previous_time + interval, deadline)
                time.sleep(max(0, due - time.monotonic()))
                now = time.monotonic()
                if now >= deadline:
                    reason = "duration_limit"
                    break
                if now >= next_space_check:
                    if shutil.disk_usage(output_dir).free < min_free_mib * MIB:
                        reason = "low_disk_space"
                        print(f"Stopping with less than {min_free_mib} MiB free.", flush=True)
                        break
                    next_space_check = now + 30
                elapsed = now - previous_time
                counters = read_counters()
                values = _telemetry(output_dir)
                resets = []
                for field, current, last in zip(RATE_FIELDS, counters.values(), previous.values(), strict=True):
                    values[field] = rate(current, last, elapsed)
                    if current is not None and last is not None and current < last:
                        resets.append(field)
                row = {
                    "timestamp_utc": utc_now().isoformat(),
                    "session_id": session.metadata["session_id"], "scenario": scenario, "label": label,
                    "sample_interval_s": elapsed,
                    **values,
                    "counter_reset_fields": "|".join(resets),
                    "unavailable_fields": "|".join(field for field in UNAVAILABLE_FIELDS if values[field] is None),
                }
                writer.writerow(row)
                samples += 1
                if samples % flush_every == 0:
                    file.flush()
                previous, previous_time = counters, now
            else:
                reason = "count_limit"
    except KeyboardInterrupt:
        reason = "user_interrupt"
    finally:
        session.finish(samples=samples, duration_s=time.monotonic() - started_at, reason=reason)
    print(f"Saved {samples} samples to {session.csv_path} ({reason}).", flush=True)
    return session.csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--interval", type=float)
    parser.add_argument("--count", type=int, help="Stop after N rows")
    parser.add_argument("--duration", type=float, metavar="SECONDS", help="Limit the collection time")
    parser.add_argument("--scenario", default="unclassified")
    parser.add_argument("--label", choices=LABELS, default="unknown", help="Intended label, pending journal review")
    parser.add_argument("--source-type", choices=(*LOCAL_SOURCES, SMOKE_SOURCE))
    parser.add_argument("--device-id", help="Pseudonym, required for a local source")
    parser.add_argument("--notes", default="", help="Context for review. Omit private details.")
    args = parser.parse_args()
    try:
        path = args.config or Path("configs/collector.toml")
        config = {}
        if args.config or path.is_file():
            with path.open("rb") as file:
                config = tomllib.load(file)["collector"]
        source_type = args.source_type or config.get("source_type", SMOKE_SOURCE)
        output = args.output_dir or Path(config.get("output_dir", "data/raw"))
        if source_type == SMOKE_SOURCE and args.output_dir is None:
            output /= "smoke"
        interval = args.interval if args.interval is not None else float(config.get("interval_seconds", 2.0))
        collect(
            output, interval, args.count, args.scenario, args.label, duration_s=args.duration,
            source_type=source_type, device_id=args.device_id or config.get("device_id"),
            notes=args.notes, flush_every=config.get("flush_every", 1),
            min_free_mib=config.get("min_free_mib", DEFAULT_MIN_FREE_MIB),
        )
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
