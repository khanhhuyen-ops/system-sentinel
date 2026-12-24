"""Check the local telemetry inventory and align verified journal intervals."""

import argparse
from pathlib import Path
import tomllib

from sentinel.collection.validation import validate_local
from sentinel.io import write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/datasets.toml"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        with args.config.open("rb") as file:
            settings = tomllib.load(file)["local"]
        root = args.root or Path(settings["root"])
        report_path = args.report or Path(settings["report"])
        if report_path.resolve().is_relative_to(root.resolve()):
            raise ValueError("report must be outside the raw root")
        report = validate_local(root, settings["sampling_gap_factor"])
        write_json(report_path, report)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Local validation error: {exc}\n")
    print(f"{report['status']}: local {report['local']['valid_sessions']} valid sessions, {report['local']['samples']} samples")
    for source, summary in sorted(report["by_source"].items()):
        print(f"{source}: {summary['valid_sessions']}/{summary['sessions']} valid sessions, {summary['samples']} samples")
    print(f"Report saved to {report_path}")
    if report["status"] != "valid":
        parser.exit(1)


if __name__ == "__main__":
    main()
