"""Local data quality checks and journal alignment, without editing raw files."""

from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from datetime import datetime
import math
from pathlib import Path

from sentinel.collection.journal import event_issues, read_event
from sentinel.collection.session import (
    DEVICE_ID, FIELDS, LABELS, LEGACY_FIELDS, LOCAL_SOURCES, OTHER_SOURCES, RATE_FIELDS, SCHEMA_VERSION,
    TELEMETRY_FIELDS, UNAVAILABLE_FIELDS, parse_utc, read_metadata, valid_session_id,
)

PERCENT_FIELDS = {"cpu_percent", "ram_percent", "swap_percent", "disk_usage_percent", "gpu_utilization"}
COUNT_FIELDS = {"ram_available_bytes", "process_count"}
SIGNED_FIELDS = {"cpu_temperature", "gpu_temperature"}
STOP_REASONS = {"count_limit", "duration_limit", "user_interrupt", "error", "low_disk_space"}


def _issue(result: dict, code: str, detail: str) -> None:
    issue = result["errors"].setdefault(code, {"count": 0, "example": detail})
    issue["count"] += 1


def _number(value: object, *, positive: bool = False) -> bool:
    return type(value) in (float, int) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def _metadata(csv_path: Path, result: dict) -> tuple[dict, datetime | None, datetime | None]:
    start = end = None
    try:
        metadata = read_metadata(csv_path.with_suffix(".json"))
    except (OSError, ValueError) as exc:
        _issue(result, "metadata", f"missing or unreadable sidecar: {exc.strerror if isinstance(exc, OSError) else exc}")
        result["interrupted"] = True
        return {}, start, end

    device = metadata.get("device_id")
    source = metadata.get("source_type")
    system = metadata.get("platform")
    scenario = metadata.get("scenario")
    session_id = metadata.get("session_id")
    if source not in (*LOCAL_SOURCES, *OTHER_SOURCES):
        _issue(result, "metadata", "invalid source_type")
    else:
        result["source_type"] = source
    if not isinstance(device, str) or not DEVICE_ID.fullmatch(device) or (
        source in LOCAL_SOURCES and device == "unverified-device"
    ):
        _issue(result, "metadata", "missing or invalid device pseudonym")
    else:
        result["device_id"] = device
    if not isinstance(system, str) or not system.strip():
        _issue(result, "metadata", "missing platform")
    else:
        result["platform"] = system
    if not isinstance(scenario, str) or not scenario.strip():
        _issue(result, "metadata", "missing scenario")
    else:
        result["scenario"] = scenario
    if not valid_session_id(session_id):
        _issue(result, "metadata", "invalid session_id")
    else:
        result["session_id"] = session_id
    if metadata.get("schema_version") != SCHEMA_VERSION:
        _issue(result, "schema", f"expected schema {SCHEMA_VERSION} in the sidecar")
    if not isinstance(metadata.get("collector_version"), str) or not metadata["collector_version"].strip():
        _issue(result, "metadata", "missing collector version")
    if not isinstance(metadata.get("notes"), str):
        _issue(result, "metadata", "missing notes")
    intended = metadata.get("intended_label")
    if intended not in LABELS or metadata.get("label_status") != ("unknown" if intended == "unknown" else "pending_review"):
        _issue(result, "metadata", "invalid intended label or label status")
    if not _number(metadata.get("sample_interval_s"), positive=True):
        _issue(result, "metadata", "invalid nominal sampling interval")
    if type(metadata.get("sample_count")) is not int or metadata["sample_count"] < 0:
        _issue(result, "metadata", "invalid sample_count")

    state = metadata.get("status")
    reason = metadata.get("stop_reason")
    result["stop_reason"] = reason if isinstance(reason, str) else None
    early_stop = reason == "user_interrupt" and any(
        metadata.get(key) is not None for key in ("requested_count", "requested_duration_s")
    )
    result["interrupted"] = state != "finished" or early_stop
    if state != "finished" or not isinstance(reason, str) or reason not in STOP_REASONS - {"error", "low_disk_space"}:
        _issue(result, "interrupted", f"session was not finalized normally: {state}, {reason}")
    if reason == "count_limit" and metadata.get("requested_count") != metadata.get("sample_count"):
        _issue(result, "sample_count", "count limit and metadata sample count differ")
    if _number(metadata.get("duration_s")):
        result["duration_s"] = metadata["duration_s"]
    elif state == "finished":
        _issue(result, "metadata", "missing or invalid monotonic session duration")
    try:
        start = parse_utc(metadata.get("start_time_utc"))
        end = parse_utc(metadata.get("end_time_utc"))
        if end < start:
            raise ValueError("end_time_utc precedes start_time_utc")
        if result["duration_s"] is not None and abs((end - start).total_seconds() - result["duration_s"]) > 1:
            result["warnings"].append("UTC duration differs from monotonic duration by more than 1 second")
    except ValueError as exc:
        _issue(result, "session_bounds", str(exc))
        end = None
    return metadata, start, end


def _row_values(row: dict, fields: tuple[str, ...], row_no: int, result: dict) -> None:
    active_fields = [field for field in TELEMETRY_FIELDS if field in fields]
    for name in active_fields:
        value = row[name]
        if value == "":
            result["missing_by_field"][name] += 1
            continue
        try:
            number = int(value) if name in COUNT_FIELDS else float(value)
            if not math.isfinite(number) or (name not in SIGNED_FIELDS and number < 0):
                raise ValueError("non-finite or outside allowed range")
            if name in PERCENT_FIELDS and number > 100:
                raise ValueError("percentage must be within 0–100")
        except (ValueError, OverflowError) as exc:
            _issue(result, "negative_rate" if name in RATE_FIELDS and value.startswith("-") else "value", f"row {row_no} {name}: {exc}")

    if fields == FIELDS:
        reset = [field for field in row["counter_reset_fields"].split("|") if field]
        if len(reset) != len(set(reset)) or any(field not in RATE_FIELDS or row[field] for field in reset):
            _issue(result, "counter_reset", f"row {row_no}: invalid reset flags or non-blank reset rate")
        else:
            result["counter_resets"].update(reset)
        unavailable = [field for field in row["unavailable_fields"].split("|") if field]
        missing_optional = {field for field in UNAVAILABLE_FIELDS if not row[field]}
        if set(unavailable) != missing_optional or len(unavailable) != len(set(unavailable)):
            _issue(result, "sensor_flag", f"row {row_no}: unavailable flags do not match blank optional fields")
        else:
            result["unavailable_by_field"].update(unavailable)


def _read_session(path: Path, root: Path, gap_factor: float) -> tuple[dict, dict, dict]:
    result = {
        "file": path.relative_to(root).as_posix(), "session_id": None, "scenario": None,
        "device_id": None, "source_type": "unverified", "platform": None, "schema_version": None,
        "samples": 0, "duration_s": None, "sampling_intervals": 0, "sampling_interval_sum_s": 0.0,
        "gaps": 0, "clock_disagreements": 0, "duplicates": 0, "interrupted": False, "stop_reason": None,
        "labels": dict.fromkeys(LABELS, 0), "intended_labels": Counter(), "events": [],
        "missing_by_field": Counter(), "counter_resets": Counter(), "unavailable_by_field": Counter(),
        "errors": {}, "warnings": [],
    }
    metadata, start, end = _metadata(path, result)
    nominal = metadata.get("sample_interval_s")
    timestamps = []
    seen = set()
    previous = None
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, strict=True)
            fields = tuple(reader.fieldnames or ())
            if fields == LEGACY_FIELDS:
                result["schema_version"] = "0.1"
                result["warnings"].append("Legacy CSV has no reset flags, and provenance requires manual review")
                if metadata:
                    _issue(result, "schema", "v0.1 header does not match the session metadata")
            elif fields == FIELDS:
                result["schema_version"] = SCHEMA_VERSION
            else:
                _issue(result, "schema", "unexpected CSV header or field order")
                return result, metadata, {"start": start, "end": end, "timestamps": timestamps}
            for row_no, row in enumerate(reader, 2):
                result["samples"] += 1
                if None in row or None in row.values():
                    _issue(result, "csv", f"row {row_no}: wrong number of CSV fields")
                    continue
                session_id = row["session_id"]
                if result["session_id"] is None and valid_session_id(session_id):
                    result["session_id"] = session_id
                if not valid_session_id(session_id) or session_id != result["session_id"]:
                    _issue(result, "session_id", f"row {row_no}: invalid or inconsistent session ID")
                if row["label"] not in LABELS or (metadata and row["label"] != metadata.get("intended_label")):
                    _issue(result, "label", f"row {row_no}: invalid or inconsistent intended label")
                else:
                    result["intended_labels"][row["label"]] += 1
                if metadata and row["scenario"] != result["scenario"]:
                    _issue(result, "scenario", f"row {row_no}: scenario differs from the sidecar")
                elapsed = None
                try:
                    elapsed = float(row["sample_interval_s"])
                    if not _number(elapsed, positive=True):
                        raise ValueError("elapsed time must be finite and positive")
                    result["sampling_intervals"] += 1
                    result["sampling_interval_sum_s"] += elapsed
                    if _number(nominal, positive=True) and elapsed > nominal * gap_factor:
                        result["gaps"] += 1
                except ValueError as exc:
                    _issue(result, "interval", f"row {row_no}: {exc}")
                    elapsed = None
                try:
                    stamp = parse_utc(row["timestamp_utc"])
                    timestamps.append(stamp)
                    if stamp in seen:
                        result["duplicates"] += 1
                    if previous is not None:
                        if stamp <= previous:
                            _issue(result, "timestamp_order", f"row {row_no}: timestamp is not strictly increasing")
                        if elapsed is not None and abs((stamp - previous).total_seconds() - elapsed) > max(0.05, elapsed * 0.25):
                            result["clock_disagreements"] += 1
                    if (start is not None and stamp < start) or (end is not None and stamp > end):
                        _issue(result, "sample_bounds", f"row {row_no}: timestamp is outside the session")
                    previous = stamp
                    seen.add(stamp)
                except ValueError as exc:
                    _issue(result, "timestamp", f"row {row_no}: {exc}")
                _row_values(row, fields, row_no, result)
    except (OSError, UnicodeError, csv.Error) as exc:
        _issue(result, "csv", f"could not read CSV: {exc}")
    if not result["samples"]:
        _issue(result, "empty", "no telemetry rows")
    if metadata.get("end_time_utc") is not None and result["samples"] != metadata.get("sample_count"):
        _issue(result, "sample_count", "metadata sample count differs from the CSV row count")
        result["interrupted"] = True
    return result, metadata, {"start": start, "end": end, "timestamps": timestamps}


def _summary(sessions: list[dict]) -> dict:
    labels = Counter(dict.fromkeys(LABELS, 0))
    missing = Counter()
    resets = Counter()
    unavailable = Counter()
    for session in sessions:
        labels.update(session["labels"])
        missing.update(session["missing_by_field"])
        resets.update(session["counter_resets"])
        unavailable.update(session["unavailable_by_field"])
    samples = sum(s["samples"] for s in sessions)
    intervals = sum(s["sampling_intervals"] for s in sessions)
    duration_values = [s["duration_s"] for s in sessions if s["duration_s"] is not None]
    return {
        "sessions": len(sessions), "valid_sessions": sum(not s["errors"] for s in sessions),
        "samples": samples, "duration_s": sum(duration_values), "sessions_with_duration": len(duration_values),
        "verification_fraction": (labels["normal"] + labels["anomaly"]) / samples if samples else None,
        "labels": labels,
        "scenarios": Counter(s["scenario"] for s in sessions if s["scenario"] is not None),
        "device_ids": sorted({s["device_id"] for s in sessions if s["device_id"] is not None}),
        "missing_values": sum(missing.values()), "missing_by_field": missing,
        "counter_resets": resets, "unavailable_by_field": unavailable,
        "gaps": sum(s["gaps"] for s in sessions), "duplicates": sum(s["duplicates"] for s in sessions),
        "clock_disagreements": sum(s["clock_disagreements"] for s in sessions),
        "interrupted_sessions": sum(s["interrupted"] for s in sessions),
        "schema_errors": sum(s["errors"].get("schema", {}).get("count", 0) for s in sessions),
        "mean_sample_interval_s": sum(s["sampling_interval_sum_s"] for s in sessions) / intervals if intervals else None,
        "events": sum(len(s["events"]) for s in sessions),
    }


def validate_local(root: Path, gap_factor: float = 1.5) -> dict:
    """Inspect raw capture and count known labels only for valid journal intervals."""
    if not _number(gap_factor, positive=True) or gap_factor <= 1:
        raise ValueError("sampling_gap_factor must exceed 1")
    records = [_read_session(path, root, gap_factor) for path in sorted(root.rglob("session_*.csv"))]
    ids = Counter(result["session_id"] for result, _, _ in records if result["session_id"])
    events = defaultdict(list)
    unreadable_for = set()
    journal_errors = []
    for path in sorted(root.rglob("event_*.json")):
        try:
            event = read_event(path)
            if event.session_id not in ids:
                raise ValueError(f"session ID {event.session_id} not found")
            events[event.session_id].append(event)
        except (ValueError, OSError) as exc:
            unreadable_for.add(path.stem.split("_", 2)[1])
            journal_errors.append(f"{path.relative_to(root)}: {exc}")
    orphan_metadata = [path.relative_to(root).as_posix() for path in sorted(root.rglob("session_*.json")) if not path.with_suffix(".csv").is_file()]
    for result, metadata, timing in records:
        session_id = result["session_id"]
        result["labels"]["unknown"] = result["samples"]
        if ids[session_id] > 1:
            _issue(result, "duplicate_session", "the same session ID appears in multiple CSV files")
        reviewed = events[session_id]
        if session_id in unreadable_for:
            _issue(result, "journal", "an event for this session is unreadable or invalid")
        if not reviewed:
            continue
        if timing["end"] is None or timing["start"] is None or not metadata:
            _issue(result, "journal", "unable to verify event bounds for this session")
            continue
        for issue in event_issues(reviewed, metadata, timing["start"], timing["end"]):
            _issue(result, "journal", issue)
        if result["errors"]:
            continue
        timestamps = timing["timestamps"]
        for event in sorted(reviewed, key=lambda record: record.start):
            count = bisect_left(timestamps, event.end) - bisect_left(timestamps, event.start)
            result["events"].append(event.as_record() | {"aligned_samples": count})
            if not count:
                result["warnings"].append(f"No sampled timestamp in event starting {event.start.isoformat()}")
            if event.label != "unknown":
                result["labels"][event.label] += count
                result["labels"]["unknown"] -= count

    sessions = [result for result, _, _ in records]
    by_source = defaultdict(list)
    by_local_platform = defaultdict(list)
    local = []
    for session in sessions:
        by_source[session["source_type"]].append(session)
        if session["source_type"] in LOCAL_SOURCES:
            local.append(session)
            by_local_platform[session["platform"] or "unverified"].append(session)
    return {
        "status": "invalid" if journal_errors or orphan_metadata or any(s["errors"] for s in sessions)
        else ("valid" if sessions else "empty"),
        "local": _summary(local),
        "by_source": {source: _summary(items) for source, items in by_source.items()},
        "local_by_platform": {system: _summary(items) for system, items in by_local_platform.items()},
        "journal_errors": journal_errors, "orphan_metadata": orphan_metadata, "sessions": sessions,
    }
