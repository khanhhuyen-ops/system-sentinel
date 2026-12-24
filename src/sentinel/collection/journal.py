"""Timestamped label reviews kept alongside, and independent of, raw telemetry."""

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import uuid

from sentinel.collection.session import LABELS, LOCAL_SOURCES, OTHER_SOURCES, parse_utc, valid_session_id
from sentinel.io import write_json

PHASES = ("activity", "baseline", "workload", "recovery")


@dataclass(frozen=True)
class Event:
    session_id: str
    start: datetime
    end: datetime
    scenario: str
    label: str
    source_type: str
    verification_method: str
    notes: str = ""
    phase: str = "activity"

    @classmethod
    def from_record(cls, record: dict) -> "Event":
        if not isinstance(record, dict):
            raise ValueError("expected a JSON object")
        for key in ("scenario", "verification_method"):
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError(f"missing {key}")
        if not valid_session_id(record.get("session_id")):
            raise ValueError("invalid session ID")
        if record.get("label") not in LABELS:
            raise ValueError("invalid event label")
        if record.get("source_type") not in (*LOCAL_SOURCES, *OTHER_SOURCES):
            raise ValueError("invalid event source type")
        start = parse_utc(record.get("event_start"))
        end = parse_utc(record.get("event_end"))
        if end <= start:
            raise ValueError("event_end must be later than event_start")
        notes = record.get("notes", "")
        phase = record.get("phase", "activity")
        if not isinstance(notes, str) or phase not in PHASES:
            raise ValueError("invalid notes or phase")
        return cls(
            record["session_id"], start, end, record["scenario"], record["label"],
            record["source_type"], record["verification_method"], notes, phase,
        )

    def as_record(self) -> dict:
        return {
            "session_id": self.session_id, "event_start": self.start.isoformat(),
            "event_end": self.end.isoformat(), "scenario": self.scenario, "label": self.label,
            "source_type": self.source_type, "verification_method": self.verification_method,
            "notes": self.notes, "phase": self.phase,
        }


def read_event(path: Path) -> Event:
    return Event.from_record(json.loads(path.read_text(encoding="utf-8")))


def event_issues(events: list[Event], metadata: dict, start: datetime, end: datetime) -> list[str]:
    """Check half-open UTC intervals against the owning session and each other."""
    errors = []
    latest_end = start
    for event in sorted(events, key=lambda record: record.start):
        if event.session_id != metadata.get("session_id") or event.source_type != metadata.get("source_type"):
            errors.append(f"{event.start.isoformat()}: event session/source differs from its metadata")
        if event.start < start or event.end > end:
            errors.append(f"{event.start.isoformat()}: event outside session bounds")
        if latest_end > start and event.start < latest_end:
            errors.append(f"{event.start.isoformat()}: overlapping event intervals")
        latest_end = max(latest_end, event.end)
    return errors


def save_event(session_dir: Path, event: Event) -> Path:
    validated = Event.from_record(event.as_record())
    path = session_dir / "events" / f"event_{validated.session_id}_{uuid.uuid4().hex}.json"
    write_json(path, validated.as_record())
    return path
