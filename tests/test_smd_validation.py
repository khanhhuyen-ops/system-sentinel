"""Synthetic, tiny files for the SMD layout and provenance checks."""

import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sentinel.datasets.smd import DATA_DIR, DOCS, MANIFEST, PARTS, REPOSITORY, check_manifest, download_smd, schema, validate_smd
from sentinel.io import write_json


class TestSMD(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "synthetic_test"
        self.root.mkdir()
        self.name = "machine-1-1.txt"
        self.settings = {
            "repository": REPOSITORY, "commit": "a" * 40, "expected_machines": 1, "features": 2,
            "quick_benchmark": ["machine-1-1"], "timeout_seconds": 1, "attempts": 1,
        }
        for part in PARTS:
            (self.root / part).mkdir()
        self.write("train", "0.0,1.0\n2.0,3.0\n")
        self.write("test", "0.0,4.0\n5.0,6.0\n")
        self.write("test_label", "0\n1\n")
        self.write("interpretation_label", "2-2:1,2\n")
        (self.root / "LICENSE").write_text("Synthetic test fixture\n", encoding="ascii")
        (self.root / "SOURCE_README.md").write_text("Synthetic test fixture\n", encoding="ascii")
        self.save_manifest()

    def write(self, part, contents):
        (self.root / part / self.name).write_bytes(contents.encode("ascii"))

    def save_manifest(self):
        files = {}
        for path in self.root.rglob("*"):
            if not path.is_file() or path.name == MANIFEST:
                continue
            content = path.read_bytes()
            files[path.relative_to(self.root).as_posix()] = {
                "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
                "git_blob_sha": hashlib.sha1(f"blob {len(content)}\x00".encode() + content, usedforsecurity=False).hexdigest(),
            }
        write_json(self.root / MANIFEST, {
            "manifest_version": 1, "repository": REPOSITORY, "commit": self.settings["commit"],
            "schema": schema(2), "files": files,
            "dataset_bytes": sum(item["bytes"] for name, item in files.items() if "/" in name),
        })

    def test_valid_files_and_labels(self):
        quality = validate_smd(self.root, self.settings)
        self.assertEqual(quality["status"], "valid")
        self.assertEqual(quality["files_valid"], 4)
        self.assertEqual(quality["feature_dimensions"], [2])
        self.assertEqual(quality["part_rows"]["train"], 2)
        self.assertEqual(quality["test_anomaly_fraction"], 0.5)

    def test_missing_directory_and_missing_file(self):
        (self.root / "test" / self.name).unlink()
        (self.root / "test").rmdir()
        (self.root / "train" / self.name).unlink()
        quality = validate_smd(self.root, self.settings)
        self.assertIn("Missing directory: test", quality["errors"])
        self.assertTrue(quality["files"][f"train/{self.name}"]["error"])
        self.assertFalse(quality["manifest_verified"])

    def test_empty_file(self):
        self.write("train", "")
        self.assertEqual(validate_smd(self.root, self.settings)["files"][f"train/{self.name}"]["error"], "empty file")

    def test_wrong_columns_and_missing_values(self):
        self.write("train", "1\n2,\n")
        quality = validate_smd(self.root, self.settings)
        bad = quality["files"][f"train/{self.name}"]
        self.assertIn("columns", bad["error"])
        self.assertEqual(bad["invalid_rows"], 2)
        self.assertEqual(quality["missing_cells"], 1)

    def test_test_label_length_mismatch(self):
        self.write("test_label", "0\n")
        self.assertIn("1 test labels for 2 test rows", validate_smd(self.root, self.settings)["files"][f"test_label/{self.name}"]["error"])

    def test_non_finite_data_and_invalid_label(self):
        self.write("train", "nan,inf\n")
        self.write("test_label", "2\n0\n")
        errors = validate_smd(self.root, self.settings)["errors"]
        self.assertTrue(any("non-finite value" in issue for issue in errors))
        self.assertTrue(any("outside {0, 1}" in issue for issue in errors))

    def test_interpretation_indexes(self):
        self.write("interpretation_label", "2-3:1,3\n")
        files = validate_smd(self.root, self.settings)["files"]
        self.assertIn("invalid interpretation", files[f"interpretation_label/{self.name}"]["error"])

    def test_manifest_and_checksum(self):
        self.write("train", "1.0,1.0\n2.0,3.0\n")
        _, errors = check_manifest(self.root, self.settings)
        self.assertTrue(any("checksum mismatch" in issue for issue in errors))
        self.assertEqual(validate_smd(self.root, self.settings)["files_invalid"], 1)
        (self.root / MANIFEST).unlink()
        self.assertFalse(validate_smd(self.root, self.settings)["manifest_verified"])

    @patch("sentinel.datasets.smd._source_inventory", side_effect=AssertionError("should not use the network"))
    def test_reuse_verified_dataset_and_preserve_invalid_dataset(self, inventory):
        self.assertFalse(download_smd(self.root, self.settings))
        self.write("test", "interrupted")
        with self.assertRaisesRegex(ValueError, "Existing dataset preserved"):
            download_smd(self.root, self.settings)
        inventory.assert_not_called()
        self.assertEqual((self.root / "test" / self.name).read_text(), "interrupted")

    def test_interrupted_download_never_publishes_partial_dataset(self):
        target = self.root.parent / "unpublished"
        inventory = {}
        upstream = {}
        for path in self.root.rglob("*"):
            if not path.is_file() or path.name == MANIFEST:
                continue
            relative = path.relative_to(self.root).as_posix()
            remote = DOCS.get(relative, f"{DATA_DIR}/{relative}")
            payload = b"MIT License\nSynthetic fixture\n" if relative == "LICENSE" else path.read_bytes()
            stub = f"blob {len(payload)}\x00".encode()
            inventory[relative] = {
                "path": remote, "size": len(payload),
                "sha": hashlib.sha1(stub + payload, usedforsecurity=False).hexdigest(),
            }
            upstream[remote] = payload

        def fetch(url, save, settings):
            remote = url.split(settings["commit"] + "/", maxsplit=1)[1]
            if remote.startswith(f"{DATA_DIR}/train/"):
                return save(BytesIO(upstream[remote][:-2]))
            return save(BytesIO(upstream[remote]))

        with patch("sentinel.datasets.smd._source_inventory", return_value=inventory), \
                patch("sentinel.datasets.smd._retry_download", side_effect=fetch), \
                self.assertRaisesRegex(ValueError, "expected .* bytes, received"):
            download_smd(target, self.settings)
        self.assertFalse(target.exists())
        self.assertFalse(list(self.root.parent.glob(".smd-download-*")))
