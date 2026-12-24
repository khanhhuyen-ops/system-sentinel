"""Verify SMD provenance, split files, numeric values and label alignment."""

import argparse
from pathlib import Path
import tomllib

from sentinel.datasets.smd import validate_smd
from sentinel.io import write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/datasets.toml"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        with args.config.open("rb") as file:
            settings = tomllib.load(file)["smd"]
        root = args.root if args.root is not None else Path(settings["root"])
        report_path = args.report if args.report is not None else Path(settings["report"])
        if report_path.resolve().is_relative_to(root.resolve()):
            raise ValueError("report must be outside the raw SMD root")
        report = validate_smd(root, settings)
        write_json(report_path, report)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"SMD validation error: {exc}\n")
    print(f"{report['status']}: {report['machine_count']} machines, {report['files_valid']} valid files, {report['part_rows']}")
    print(f"Report saved to {report_path}")
    if report["errors"]:
        parser.exit(1, "\n".join(report["errors"][:10]) + "\n")


if __name__ == "__main__":
    main()
