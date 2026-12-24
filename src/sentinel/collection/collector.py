"""Passive machine-level telemetry collector; no privilege escalation or stress tests."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time
import tomllib
import uuid

import psutil

FIELDS = (
    "timestamp_utc", "session_id", "scenario", "label", "sample_interval_s",
    "cpu_percent", "ram_percent", "ram_available_bytes", "swap_percent",
    "disk_read_bytes_s", "disk_write_bytes_s", "net_recv_bytes_s",
    "net_sent_bytes_s", "process_count",
)


@dataclass(frozen=True)
class Counters:
    read: int | None
    write: int | None
    recv: int | None
    sent: int | None


def read_counters() -> Counters:
    try:
        disk = psutil.disk_io_counters()
    except (OSError, psutil.Error, NotImplementedError):
        disk = None
    try:
        net = psutil.net_io_counters()
    except (OSError, psutil.Error, NotImplementedError):
        net = None
    return Counters(
        disk.read_bytes if disk else None, disk.write_bytes if disk else None,
        net.bytes_recv if net else None, net.bytes_sent if net else None,
    )


def rate(current: int | None, previous: int | None, elapsed: float) -> float | None:
    if current is None or previous is None or elapsed <= 0 or current < previous:
        return None
    return (current - previous) / elapsed


def collect(output_dir: Path, interval: float, count: int | None, scenario: str, label: str) -> Path:
    if not 0.1 <= interval <= 3600:
        raise ValueError("interval must be between 0.1 and 3600 seconds")
    if count is not None and count < 1:
        raise ValueError("count must be positive")
    if label not in {"unknown", "normal", "anomaly"}:
        raise ValueError("invalid scenario label")
    output_dir.mkdir(parents=True, exist_ok=True)
    session_id = uuid.uuid4().hex
    filename = output_dir / f"session_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{session_id[:8]}.csv"
    previous = read_counters()
    psutil.cpu_percent(interval=None)  # prime; discard first reading
    previous_time = time.monotonic()
    samples = 0
    print(f"Collecting to {filename}; Ctrl+C to stop.", flush=True)
    with filename.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        file.flush()
        try:
            while count is None or samples < count:
                time.sleep(interval)
                now = time.monotonic()
                elapsed = now - previous_time
                counters = read_counters()
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory()
                swap = psutil.swap_memory()
                row = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "session_id": session_id, "scenario": scenario, "label": label,
                    "sample_interval_s": elapsed,
                    "cpu_percent": cpu, "ram_percent": ram.percent,
                    "ram_available_bytes": ram.available, "swap_percent": swap.percent,
                    "disk_read_bytes_s": rate(counters.read, previous.read, elapsed),
                    "disk_write_bytes_s": rate(counters.write, previous.write, elapsed),
                    "net_recv_bytes_s": rate(counters.recv, previous.recv, elapsed),
                    "net_sent_bytes_s": rate(counters.sent, previous.sent, elapsed),
                    "process_count": len(psutil.pids()),
                }
                writer.writerow(row)
                file.flush()
                samples += 1
                previous, previous_time = counters, now
        except KeyboardInterrupt:
            pass
    print(f"Saved {samples} samples to {filename}", flush=True)
    return filename


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/collector.toml"))
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--interval", type=float)
    parser.add_argument("--count", type=int, help="Stop after N rows; default: run until Ctrl+C")
    parser.add_argument("--scenario", default="unclassified")
    parser.add_argument("--label", choices=["unknown", "normal", "anomaly"], default="unknown")
    args = parser.parse_args()
    if args.config.exists():
        with args.config.open("rb") as file:
            config = tomllib.load(file)["collector"]
    else:
        config = {"interval_seconds": 2.0, "output_dir": "data/raw"}
    output = args.output_dir if args.output_dir is not None else Path(config["output_dir"])
    interval = args.interval if args.interval is not None else float(config["interval_seconds"])
    try:
        collect(output, interval, args.count, args.scenario, args.label)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
