import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

from sentinel.collection.collector import Counters, FIELDS, collect, rate, read_counters
from sentinel.collection.session import SCHEMA_VERSION, parse_utc, read_metadata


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
            self.assertEqual(UUID(rows[0]["session_id"]).version, 4)
            self.assertLess(parse_utc(rows[0]["timestamp_utc"]), parse_utc(rows[1]["timestamp_utc"]))
            self.assertEqual(rows[0]["label"], "unknown")
            self.assertGreater(float(rows[0]["sample_interval_s"]), 0)
            self.assertTrue(0 <= float(rows[0]["cpu_percent"]) <= 100)
            metadata = read_metadata(path.with_suffix(".json"))
            self.assertEqual(metadata["schema_version"], SCHEMA_VERSION)
            self.assertEqual(metadata["sample_count"], 2)
            self.assertEqual(metadata["session_id"], rows[0]["session_id"])
            self.assertEqual(metadata["stop_reason"], "count_limit")

    @patch("sentinel.collection.collector.psutil.disk_io_counters", side_effect=NotImplementedError)
    @patch("sentinel.collection.collector.psutil.net_io_counters", return_value=None)
    def test_missing_raw_counter_uses_no_wrap_cache(self, net, disk):
        self.assertEqual(read_counters(), Counters(None, None, None, None))
        disk.assert_called_once_with(nowrap=False)
        net.assert_called_once_with(nowrap=False)

    @patch("sentinel.collection.collector.psutil.sensors_temperatures", create=True, side_effect=NotImplementedError)
    @patch("sentinel.collection.collector.os.getloadavg", create=True, side_effect=NotImplementedError)
    @patch("sentinel.collection.collector.psutil.cpu_freq", return_value=None)
    @patch("sentinel.collection.collector.psutil.cpu_percent", side_effect=[99.0, 15.0])
    @patch("sentinel.collection.collector.read_counters", side_effect=[Counters(120, 5, None, 40), Counters(100, 5, 10, 40)])
    def test_reset_missing_feature_and_cpu_warmup(self, counters, cpu, freq, load, temp):
        with tempfile.TemporaryDirectory() as directory:
            path = collect(Path(directory), 0.1, 1, "synthetic_test", "unknown")
            with path.open(newline="", encoding="utf-8") as file:
                row = next(csv.DictReader(file))
        self.assertEqual(row["cpu_percent"], "15.0")
        self.assertEqual(row["counter_reset_fields"], "disk_read_bytes_s")
        self.assertEqual(row["disk_read_bytes_s"], "")
        self.assertEqual(row["net_recv_bytes_s"], "")
        self.assertEqual(float(row["disk_write_bytes_s"]), 0)
        self.assertEqual(row["cpu_frequency"], "")
        self.assertIn("system_load", row["unavailable_fields"].split("|"))
        self.assertIn("cpu_temperature", row["unavailable_fields"].split("|"))

    def test_duration_limit_elapsed_rate_and_interrupt(self):
        class Clock:
            now = 0.0

            def sleep(self, seconds):
                self.now += seconds

        clock = Clock()
        counters = [Counters(0, 0, 0, 0), Counters(40, 10, 0, 0), Counters(80, 20, 0, 0)]
        with tempfile.TemporaryDirectory() as directory:
            with patch("sentinel.collection.collector.time.monotonic", side_effect=lambda: clock.now), \
                    patch("sentinel.collection.collector.time.sleep", side_effect=clock.sleep), \
                    patch("sentinel.collection.collector.read_counters", side_effect=counters):
                path = collect(Path(directory), 0.5, None, "synthetic_test", "unknown", duration_s=1.25)
            metadata = read_metadata(path.with_suffix(".json"))
            self.assertEqual(metadata["sample_count"], 2)
            self.assertEqual(metadata["duration_s"], 1.25)
            self.assertEqual(metadata["stop_reason"], "duration_limit")
            with path.open(newline="", encoding="utf-8") as file:
                self.assertEqual(float(next(csv.DictReader(file))["disk_read_bytes_s"]), 80)
            with patch("sentinel.collection.collector.time.sleep", side_effect=[None, KeyboardInterrupt]):
                interrupted = collect(Path(directory), 0.1, None, "synthetic_test", "unknown")
            stopped = read_metadata(interrupted.with_suffix(".json"))
            self.assertEqual(stopped["status"], "finished")
            self.assertEqual(stopped["stop_reason"], "user_interrupt")
            self.assertEqual(stopped["sample_count"], 1)

    def test_invalid_count(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                collect(Path(directory), 2, 0, "test", "unknown")

    def test_local_source_requires_explicit_device_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "pseudonymous"):
                collect(Path(directory), 2, 1, "test", "unknown", source_type="real_local")
            self.assertFalse(list(Path(directory).iterdir()))


if __name__ == "__main__":
    unittest.main()
