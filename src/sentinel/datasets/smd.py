"""Acquire the pinned, official SMD files and inspect them without changing splits."""

from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sentinel.io import write_json

REPO = "NetManAIOps/OmniAnomaly"
REPOSITORY = f"https://github.com/{REPO}"
DATA_DIR = "ServerMachineDataset"
PARTS = ("train", "test", "test_label", "interpretation_label")
MACHINE_FILE = re.compile(r"machine-[1-9]\d*-[1-9]\d*\.txt")
DOCS = {"LICENSE": f"{DATA_DIR}/LICENSE", "SOURCE_README.md": "README.md"}
MANIFEST = "manifest.json"
CHUNK_BYTES = 1024 * 1024
SPLIT_POLICY = "Official earlier train and later test per machine, with separate test labels."
QUICK_POLICY = "Lowest numeric machine index from each group, fixed before reading labels."


def schema(features: int) -> dict:
    return {
        "encoding": "ascii",
        "header": False,
        "train_test_format": "comma-separated finite numeric values",
        "feature_count": features,
        "test_label_format": "one binary numeric value (0 or 1) per test row",
        "interpretation_label_format": "start-end:dimension,dimension,... (upstream indices)",
    }


def _canonical_paths(paths: set[str], machines: int) -> bool:
    names = {path.removeprefix("train/") for path in paths if path.startswith("train/")}
    canonical = {f"{part}/{name}" for part in PARTS for name in names}
    return (
        len(names) == machines
        and all(MACHINE_FILE.fullmatch(name) for name in names)
        and paths == canonical | DOCS.keys()
    )


def _hashes(stream, expected_bytes: int, destination=None) -> dict:
    sha256 = hashlib.sha256()
    git_blob = hashlib.sha1(f"blob {expected_bytes}\0".encode("ascii"), usedforsecurity=False)
    size = 0
    while block := stream.read(CHUNK_BYTES):
        size += len(block)
        if size > expected_bytes:
            raise ValueError(f"more than {expected_bytes} expected bytes")
        sha256.update(block)
        git_blob.update(block)
        if destination is not None:
            destination.write(block)
    if size != expected_bytes:
        raise ValueError(f"expected {expected_bytes} bytes, received {size}")
    return {"bytes": size, "sha256": sha256.hexdigest(), "git_blob_sha": git_blob.hexdigest()}


def _files_on_disk(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


def check_manifest(root: Path, settings: dict) -> tuple[dict, list[str]]:
    """Compare the local manifest inventory and SHA-256 against every file."""
    try:
        manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("expected an object")
        if manifest.get("manifest_version") != 1 or manifest.get("repository") != REPOSITORY:
            raise ValueError("unsupported manifest or repository")
        if manifest.get("commit") != settings["commit"]:
            raise ValueError("source commit differs from the pinned commit")
        if manifest.get("schema") != schema(settings["features"]):
            raise ValueError("schema differs from the configured SMD schema")
        files = manifest.get("files")
        if not isinstance(files, dict) or not _canonical_paths(set(files), settings["expected_machines"]):
            raise ValueError("incomplete or unexpected file inventory")
    except (OSError, ValueError) as exc:
        return {}, [f"{MANIFEST}: {exc}"]

    errors = []
    unexpected = _files_on_disk(root) - set(files) - {MANIFEST}
    if unexpected:
        errors.append(f"Unexpected files: {', '.join(sorted(unexpected))}")
    for relative, expected in sorted(files.items()):
        path = root / relative
        try:
            if not isinstance(expected, dict) or type(expected.get("bytes")) is not int or expected["bytes"] < 1:
                raise ValueError("invalid byte count in manifest")
            if path.is_symlink() or not path.is_file():
                raise ValueError("expected a regular file")
            with path.open("rb") as file:
                found = _hashes(file, expected["bytes"])
            if found != expected:
                raise ValueError("SHA-256 or Git blob checksum mismatch")
        except (OSError, ValueError) as exc:
            errors.append(f"{relative}: {exc}")
    if not errors:
        size = sum(entry["bytes"] for name, entry in files.items() if name not in DOCS)
        if manifest.get("dataset_bytes") != size:
            errors.append(f"{MANIFEST}: inconsistent dataset byte total")
    return manifest, errors


def _retry_download(url: str, read, settings: dict):
    for attempt in range(settings["attempts"]):
        try:
            request = Request(url, headers={"User-Agent": "System-Sentinel-SMD/1.0"})
            with urlopen(request, timeout=settings["timeout_seconds"]) as response:
                if response.geturl() != url:
                    raise ValueError("unexpected source redirect")
                return read(response)
        except (OSError, HTTPException, ValueError) as exc:
            retryable = not isinstance(exc, HTTPError) or exc.code in {408, 429, 500, 502, 503, 504}
            if not retryable or attempt + 1 == settings["attempts"]:
                raise ValueError(f"Download failed for {url}: {exc}") from exc
            time.sleep(2**attempt)


def _source_inventory(settings: dict) -> dict:
    revision = settings["commit"]
    tree_url = f"https://api.github.com/repos/{REPO}/git/trees/{revision}?recursive=1"
    tree = _retry_download(tree_url, json.load, settings)
    if tree.get("truncated") is not False or not isinstance(tree.get("tree"), list):
        raise ValueError("GitHub returned an incomplete source tree")
    inventory = {}
    for entry in tree["tree"]:
        remote = entry["path"]
        if entry["type"] == "tree":
            continue
        if remote.startswith(f"{DATA_DIR}/"):
            relative = remote.removeprefix(f"{DATA_DIR}/")
        elif remote == "README.md":
            relative = "SOURCE_README.md"
        else:
            continue
        if (
            entry["type"] != "blob" or entry["mode"] not in {"100644", "100755"}
            or not isinstance(entry.get("size"), int) or entry["size"] < 1
            or not re.fullmatch(r"[0-9a-f]{40}", entry.get("sha", ""))
        ):
            raise ValueError(f"Invalid source file metadata: {remote}")
        inventory[relative] = entry
    if not _canonical_paths(set(inventory), settings["expected_machines"]):
        raise ValueError("Source tree does not match the configured SMD layout")
    return inventory


def download_smd(root: Path, settings: dict) -> bool:
    """Publish the verified files atomically. Return False on verified local reuse."""
    revision = settings["commit"]
    if settings["repository"] != REPOSITORY or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use the official repository and a full pinned commit SHA")
    if not 1 <= settings["attempts"] <= 5 or not 1 <= settings["timeout_seconds"] <= 180:
        raise ValueError("Expected 1–5 download attempts and a timeout of 1–180 seconds")
    if root.exists():
        _, errors = check_manifest(root, settings)
        if errors:
            raise ValueError(f"Existing dataset preserved. Verify or choose a new --root. {'; '.join(errors[:5])}")
        return False

    inventory = _source_inventory(settings)
    if not all(f"train/{name}.txt" in inventory for name in settings["quick_benchmark"]):
        raise ValueError("Quick-benchmark machine missing from the source inventory")
    root.parent.mkdir(parents=True, exist_ok=True)
    total_bytes = sum(entry["size"] for entry in inventory.values())
    if shutil.disk_usage(root.parent).free < total_bytes + 64 * CHUNK_BYTES:
        raise ValueError(f"Insufficient free space for {total_bytes} bytes plus 64 MiB headroom")
    print(f"Downloading {len(inventory)} files, {total_bytes} bytes, from {revision}.", flush=True)
    with tempfile.TemporaryDirectory(prefix=".smd-download-", dir=root.parent) as temporary:
        stage = Path(temporary) / "SMD"
        stage.mkdir()
        for part in PARTS:
            (stage / part).mkdir()

        def fetch(relative: str) -> dict:
            entry = inventory[relative]
            url = f"https://raw.githubusercontent.com/{REPO}/{revision}/{entry['path']}"

            def save(stream) -> dict:
                with (stage / relative).open("wb") as file:
                    result = _hashes(stream, entry["size"], file)
                if result["git_blob_sha"] != entry["sha"]:
                    raise ValueError("Git blob checksum differs from the pinned tree")
                return result

            return _retry_download(url, save, settings)

        license_entry = fetch("LICENSE")
        if not (stage / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"):
            raise ValueError("Dataset license changed. Review the source license before downloading.")
        remaining = sorted(inventory.keys() - {"LICENSE"})
        pool = ThreadPoolExecutor(max_workers=6)
        try:
            files = dict(zip(remaining, pool.map(fetch, remaining), strict=True))
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        files["LICENSE"] = license_entry
        write_json(stage / MANIFEST, {
            "manifest_version": 1,
            "dataset": "Server Machine Dataset (SMD)",
            "repository": REPOSITORY,
            "commit": revision,
            "source_tree": f"{REPOSITORY}/tree/{revision}/{DATA_DIR}",
            "verified_at_utc": datetime.now(timezone.utc).isoformat(),
            "license": "MIT (dataset LICENSE retained)",
            "schema": schema(settings["features"]),
            "split_policy": SPLIT_POLICY,
            "quick_benchmark_policy": QUICK_POLICY,
            "quick_benchmark": settings["quick_benchmark"],
            "dataset_bytes": total_bytes - sum(files[name]["bytes"] for name in DOCS),
            "files": files,
        })
        if root.exists():
            raise ValueError(f"Destination appeared during download and was preserved: {root}")
        stage.rename(root)
    return True


def _valid_interpretation(line: str, features: int, test_rows: int) -> bool:
    match = re.fullmatch(r"(\d+)-(\d+):(\d+(?:,\d+)*)", line.strip())
    if match is None:
        return False
    start, end = map(int, match.group(1, 2))
    return 1 <= start <= end <= test_rows and all(1 <= int(d) <= features for d in match[3].split(","))


def _scan_file(path: Path, part: str, features: int, test_rows: int) -> dict:
    rows = anomalies = invalid = missing_cells = 0
    columns = set()
    first_error = None
    size = 0
    try:
        size = path.stat().st_size
        with path.open(newline="", encoding="ascii") as file:
            records = file if part == "interpretation_label" else csv.reader(file, strict=True)
            for rows, record in enumerate(records, 1):
                try:
                    if part == "interpretation_label":
                        if not _valid_interpretation(record, features, test_rows):
                            raise ValueError("invalid interpretation record or index range")
                        continue
                    columns.add(len(record))
                    missing_cells += sum(not value.strip() for value in record)
                    expected = 1 if part == "test_label" else features
                    if len(record) != expected:
                        raise ValueError(f"expected {expected} columns, found {len(record)}")
                    values = list(map(float, record))
                    if not all(map(math.isfinite, values)):
                        raise ValueError("non-finite value")
                    if part == "test_label":
                        if values[0] not in (0, 1):
                            raise ValueError("test label outside {0, 1}")
                        anomalies += int(values[0])
                except ValueError as exc:
                    invalid += 1
                    first_error = first_error or f"row {rows}: {exc}"
    except (OSError, ValueError, csv.Error) as exc:
        first_error = first_error or str(exc)
    if not rows and first_error is None:
        first_error = "empty file"
    return {
        "rows": rows, "columns": sorted(columns), "anomaly_labels": anomalies, "bytes": size,
        "invalid_rows": invalid, "missing_cells": missing_cells, "error": first_error,
    }


def validate_smd(root: Path, settings: dict) -> dict:
    """Count actual rows, files and labels independently of source documentation."""
    manifest, integrity_errors = check_manifest(root, settings)
    errors = list(integrity_errors)
    invalid_integrity = {issue.split(": ", 1)[0] for issue in integrity_errors}
    files_by_part = {}
    unexpected_files = 0
    for part in PARTS:
        directory = root / part
        if not directory.is_dir():
            errors.append(f"Missing directory: {part}")
        names = {path.name for path in directory.glob("*") if path.is_file()}
        unexpected = names - {name for name in names if MACHINE_FILE.fullmatch(name)}
        errors.extend(f"Unexpected filename: {part}/{name}" for name in sorted(unexpected))
        unexpected_files += len(unexpected)
        files_by_part[part] = names - unexpected

    names = set.union(*files_by_part.values())
    if len(names) != settings["expected_machines"]:
        errors.append(f"Expected {settings['expected_machines']} machines, found {len(names)}")
    results = {}
    for name in sorted(names):
        test_rows = 0
        for part in PARTS:
            relative = f"{part}/{name}"
            result = _scan_file(root / relative, part, settings["features"], test_rows)
            if part == "test":
                test_rows = result["rows"]
            if part == "test_label" and not result["error"] and result["rows"] != test_rows:
                result["error"] = f"{result['rows']} test labels for {test_rows} test rows"
            if result["error"]:
                errors.append(f"{relative}: {result['error']}")
            elif relative in invalid_integrity:
                result["error"] = "file failed the manifest check"
            results[relative] = result

    part_rows = {part: sum(r["rows"] for k, r in results.items() if k.startswith(f"{part}/")) for part in PARTS}
    anomalies = sum(r["anomaly_labels"] for r in results.values())
    count = sum(result["error"] is None for result in results.values())
    return {
        "status": "invalid" if errors else "valid",
        "source_commit": manifest.get("commit"),
        "manifest_verified": not integrity_errors,
        "machine_count": len(names),
        "machine_names": sorted(Path(name).stem for name in names),
        "files_valid": count,
        "files_invalid": len(results) - count + unexpected_files,
        "files_on_disk": sum(map(len, files_by_part.values())) + unexpected_files,
        "feature_dimensions": sorted({n for k, r in results.items() if k.startswith(("train/", "test/")) for n in r["columns"]}),
        "part_rows": part_rows,
        "test_anomaly_labels": anomalies,
        "test_anomaly_fraction": anomalies / part_rows["test_label"] if not errors and part_rows["test_label"] else None,
        "dataset_bytes": sum(r["bytes"] for r in results.values()),
        "missing_cells": sum(r["missing_cells"] for r in results.values()),
        "schema": schema(settings["features"]),
        "errors": errors,
        "files": results,
    }
