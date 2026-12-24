import csv
from pathlib import Path
import tempfile
import unittest

from sentinel.collection.collector import FIELDS, collect, rate


class TestCollector(unittest.TestCase):
    def test_rate(self):
        self.assertEqual(rate(120, 20, 2), 50)
        self.assertEqual(rate(20, 20, 2), 0)
        self.assertIsNone(rate(10, 20, 2))
        self.assertIsNone(rate(None, 20, 2))
        self.assertIsNone(rate(20, 10, 0))

    def test_collect_smoke(self):
        with tempfile.TemporaryDirectory() as directory:
            path = collect(Path(directory), 0.1, 2, "smoke_test", "unknown")
            with path.open(newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                rows = list(reader)
                self.assertEqual(tuple(reader.fieldnames), FIELDS)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["session_id"], rows[1]["session_id"])
            self.assertEqual(rows[0]["label"], "unknown")
            self.assertGreater(float(rows[0]["sample_interval_s"]), 0)
            self.assertTrue(0 <= float(rows[0]["cpu_percent"]) <= 100)

    def test_invalid_count(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                collect(Path(directory), 2, 0, "test", "unknown")


if __name__ == "__main__":
    unittest.main()
