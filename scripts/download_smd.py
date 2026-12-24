"""Download only the official SMD data and its source documents."""

import argparse
from pathlib import Path
import tomllib

from sentinel.datasets.smd import download_smd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/datasets.toml"))
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    try:
        with args.config.open("rb") as file:
            settings = tomllib.load(file)["smd"]
        root = args.root if args.root is not None else Path(settings["root"])
        downloaded = download_smd(root, settings)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"SMD download error: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "SMD download interrupted.\n")
    print(f"{'Downloaded and verified' if downloaded else 'Reused verified files at'} {root}")


if __name__ == "__main__":
    main()
