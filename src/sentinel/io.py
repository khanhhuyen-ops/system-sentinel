"""Small file helpers for data tools."""

import json
import os
from pathlib import Path
import tempfile


def write_json(path: Path, data: dict) -> None:
    """Replace a JSON document only after writing its complete contents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
        mode="w", encoding="utf-8", delete=False,
    )
    temporary = Path(handle.name)
    try:
        with handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
