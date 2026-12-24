"""Versioned session schema and metadata for passive telemetry."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import platform
import re
import uuid

from sentinel.io import write_json

SCHEMA_VERSION = "0.2"
COLLECTOR_VERSION = "0.2.0"
LABELS = ("unknown", "normal", "anomaly")
LOCAL_SOURCES = ("real_local", "controlled_local")
OTHER_SOURCES = ("sandbox_smoke_test", "synthetic_test")
DEVICE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
LEGACY_FIELDS = (
    "timestamp_utc", "session_id", "scenario", "label", "sample_interval_s",
    "cpu_percent", "ram_percent", "ram_available_bytes", "swap_percent",
    "disk_read_bytes_s", "disk_write_bytes_s", "net_recv_bytes_s",
    "net_sent_bytes_s", "process_count",
)
RATE_FIELDS = ("disk_read_bytes_s", "disk_write_bytes_s", "net_recv_bytes_s", "net_sent_bytes_s")
SENSOR_FIELDS = ("cpu_temperature", "gpu_utilization", "gpu_memory_usage", "gpu_temperature")
TELEMETRY_FIELDS = LEGACY_FIELDS[5:] + ("cpu_frequency", "system_load", "disk_usage_percent", *SENSOR_FIELDS)
UNAVAILABLE_FIELDS = ("cpu_frequency", "system_load", "disk_usage_percent", *SENSOR_FIELDS)
FIELDS = LEGACY_FIELDS[:5] + TELEMETRY_FIELDS + ("counter_reset_fields", "unavailable_fields")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_utc(value: str) -> datetime:
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("expected an ISO 8601 UTC timestamp")
    result = datetime.fromisoformat(value)
    if result.utcoffset() != timedelta(0):
        raise ValueError("timestamp must include UTC offset +00:00 or Z")
    return result


def valid_session_id(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None


def read_metadata(path: Path) -> dict:
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("session metadata must be a JSON object")
    return metadata


@dataclass
class Session:
    csv_path: Path
    metadata: dict

    @classmethod
    def start(
        cls, output_dir: Path, *, interval: float, count: int | None, duration_s: float | None,
        scenario: str, label: str, source_type: str, device_id: str, notes: str,
    ) -> "Session":
        start = utc_now()
        identifier = uuid.uuid4().hex
        path = output_dir / f"session_{start:%Y%m%dT%H%M%SZ}_{identifier}.csv"
        session = cls(path, {
            "session_id": identifier,
            "device_id": device_id,
            "source_type": source_type,
            "platform": platform.system(),
            "start_time_utc": start.isoformat(),
            "end_time_utc": None,
            "scenario": scenario,
            "intended_label": label,
            "label_status": "unknown" if label == "unknown" else "pending_review",
            "sample_interval_s": interval,
            "sample_count": 0,
            "duration_s": None,
            "requested_count": count,
            "requested_duration_s": duration_s,
            "schema_version": SCHEMA_VERSION,
            "collector_version": COLLECTOR_VERSION,
            "notes": notes,
            "status": "running",
            "stop_reason": None,
        })
        session.save()
        return session

    def save(self) -> None:
        write_json(self.csv_path.with_suffix(".json"), self.metadata)

    def finish(self, *, samples: int, duration_s: float, reason: str) -> None:
        self.metadata.update(
            sample_count=samples,
            duration_s=duration_s,
            end_time_utc=utc_now().isoformat(),
            status="interrupted" if reason in {"error", "low_disk_space"} else "finished",
            stop_reason=reason,
        )
        self.save()
