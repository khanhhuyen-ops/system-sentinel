"""Session state and UTC timestamp contract."""

from pathlib import Path
import tempfile
import unittest

from sentinel.collection.session import Session, parse_utc, read_metadata


class TestSession(unittest.TestCase):
    def test_running_metadata_is_visible_before_any_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            session = Session.start(
                Path(directory), interval=2, count=2, duration_s=None,
                scenario="synthetic_test", label="normal", source_type="synthetic_test",
                device_id="fixture-01", notes="fixture",
            )
            path = session.csv_path.with_suffix(".json")
            running = read_metadata(path)
            self.assertEqual(running["status"], "running")
            self.assertEqual(running["label_status"], "pending_review")
            self.assertIsNone(running["end_time_utc"])
            session.finish(samples=1, duration_s=2.1, reason="low_disk_space")
            stopped = read_metadata(path)
            self.assertEqual(stopped["status"], "interrupted")
            self.assertEqual(stopped["sample_count"], 1)
            self.assertEqual(stopped["device_id"], "fixture-01")
            self.assertLessEqual(parse_utc(stopped["start_time_utc"]), parse_utc(stopped["end_time_utc"]))

    def test_utc_parser_requires_timezone_and_zero_offset(self):
        self.assertEqual(parse_utc("2026-12-24T09:00:00Z"), parse_utc("2026-12-24T09:00:00+00:00"))
        for bad in (None, "2026-12-24", "2026-12-24T09:00:00", "2026-12-24T16:00:00+07:00"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_utc(bad)
