"""Record a reviewed UTC interval in the local event journal."""

import argparse
from pathlib import Path

from sentinel.collection.journal import Event, event_issues, read_event, save_event
from sentinel.collection.session import LABELS, parse_utc, read_metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, type=Path, help="Session CSV or JSON path")
    parser.add_argument("--start", help="ISO 8601 UTC start, or omit both times to review the full session")
    parser.add_argument("--end", help="Exclusive ISO 8601 UTC end")
    parser.add_argument("--scenario", help="Activity within the interval. Defaults to the session scenario.")
    parser.add_argument("--label", required=True, choices=LABELS)
    parser.add_argument("--method", required=True, help="How the activity and label were verified")
    parser.add_argument("--notes", default="")
    args = parser.parse_args()
    if bool(args.start) != bool(args.end) or (args.label == "anomaly" and not args.start):
        parser.error("supply both --start and --end for an explicit interval or an anomaly label")
    try:
        session_path = args.session.with_suffix(".json")
        metadata = read_metadata(session_path)
        if not session_path.with_suffix(".csv").is_file():
            raise ValueError("session CSV is missing")
        start = parse_utc(metadata["start_time_utc"])
        end = parse_utc(metadata["end_time_utc"])
        event = Event.from_record({
            "session_id": metadata["session_id"],
            "event_start": args.start or start.isoformat(), "event_end": args.end or end.isoformat(),
            "scenario": args.scenario or metadata["scenario"], "label": args.label,
            "source_type": metadata["source_type"], "verification_method": args.method, "notes": args.notes,
        })
        existing = [
            read_event(path) for path in (session_path.parent / "events").glob(f"event_{event.session_id}_*.json")
        ]
        issues = event_issues([*existing, event], metadata, start, end)
        if issues:
            raise ValueError("; ".join(issues))
        path = save_event(session_path.parent, event)
    except (KeyError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Recorded {event.label} interval in {path}")


if __name__ == "__main__":
    main()
