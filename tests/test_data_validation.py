"""All telemetry and events in this test module are synthetic fixtures."""

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
import uuid

from sentinel.collection.journal import Event, save_event
from sentinel.collection.session import FIELDS, LEGACY_FIELDS, SCHEMA_VERSION, UNAVAILABLE_FIELDS, read_metadata
from sentinel.collection.validation import validate_local
from sentinel.io import write_json


class TestLocalValidation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.start = datetime(2026, 12, 24, tzinfo=timezone.utc)

    def stamp(self, offset):
        return self.start + timedelta(seconds=offset)

    def fixture(self, *, source="real_local", platform="Linux", intended="unknown", legacy=False, row_edit=None):
        identifier = uuid.uuid4().hex
        path = self.root / f"session_synthetic_test_{identifier}.csv"
        rows = []
        fields = LEGACY_FIELDS if legacy else FIELDS
        for offset in range(1, 4):
            row = dict.fromkeys(fields, "") | {
                "timestamp_utc": self.stamp(offset).isoformat(), "session_id": identifier,
                "scenario": "synthetic_test", "label": intended, "sample_interval_s": 1.0,
                "cpu_percent": 20.0, "ram_percent": 42.0, "ram_available_bytes": 200,
                "swap_percent": 0.0, "disk_read_bytes_s": 1.0, "disk_write_bytes_s": 0,
                "net_recv_bytes_s": 10.0, "net_sent_bytes_s": 1.0, "process_count": 5,
            }
            if not legacy:
                row["unavailable_fields"] = "|".join(UNAVAILABLE_FIELDS)
            rows.append(row)
        if row_edit:
            row_edit(rows)
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        if not legacy:
            write_json(path.with_suffix(".json"), {
                "schema_version": SCHEMA_VERSION, "collector_version": "0.2.0", "session_id": identifier,
                "device_id": "fixture-01", "source_type": source, "platform": platform, "scenario": "synthetic_test",
                "intended_label": intended, "label_status": "unknown" if intended == "unknown" else "pending_review",
                "start_time_utc": self.start.isoformat(), "end_time_utc": self.stamp(4).isoformat(),
                "sample_interval_s": 1.0, "sample_count": len(rows), "duration_s": 4.0,
                "requested_count": len(rows), "requested_duration_s": None,
                "status": "finished", "stop_reason": "count_limit", "notes": "synthetic fixture",
            })
        return path, identifier

    def event(self, identifier, start, end, label="normal", source="real_local"):
        return Event(identifier, self.stamp(start), self.stamp(end), "synthetic_test", label, source, "fixture log")

    def test_verified_intervals_are_half_open_and_unknown_stays_unknown(self):
        _, identifier = self.fixture(source="controlled_local", intended="anomaly")
        for start, end, label in ((1, 2, "normal"), (2, 3, "anomaly"), (3, 4, "unknown")):
            save_event(self.root, self.event(identifier, start, end, label, "controlled_local"))
        report = validate_local(self.root)
        self.assertEqual(report["status"], "valid")
        self.assertEqual(report["local"]["labels"], {"normal": 1, "anomaly": 1, "unknown": 1})
        self.assertEqual(report["local"]["verification_fraction"], 2 / 3)
        self.assertEqual(report["local"]["events"], 3)

    def test_intent_cannot_create_ground_truth_and_smoke_is_separate(self):
        self.fixture(intended="normal", platform="Windows")
        self.fixture(source="sandbox_smoke_test")
        self.fixture(source="synthetic_test")
        report = validate_local(self.root)
        self.assertEqual(report["local"]["samples"], 3)
        self.assertEqual(report["local"]["labels"], {"normal": 0, "anomaly": 0, "unknown": 3})
        self.assertEqual(report["by_source"]["sandbox_smoke_test"]["samples"], 3)
        self.assertEqual(report["by_source"]["synthetic_test"]["samples"], 3)
        self.assertEqual(set(report["local_by_platform"]), {"Windows"})

    def test_out_of_bounds_and_overlaps_withhold_journal_labels(self):
        _, identifier = self.fixture()
        save_event(self.root, self.event(identifier, 1, 3))
        save_event(self.root, self.event(identifier, 2, 5, "anomaly"))
        report = validate_local(self.root)
        self.assertEqual(report["status"], "invalid")
        self.assertEqual(report["sessions"][0]["errors"]["journal"]["count"], 2)
        self.assertEqual(report["local"]["labels"]["unknown"], 3)

    def test_unknown_session_and_missing_timestamps_are_flagged(self):
        _, identifier = self.fixture()
        save_event(self.root, self.event(uuid.uuid4().hex, 1, 2))
        malformed = self.event(identifier, 1, 2).as_record()
        del malformed["event_start"]
        write_json(self.root / "events" / f"event_{identifier}_synthetic_missing_time.json", malformed)
        report = validate_local(self.root)
        self.assertEqual(len(report["journal_errors"]), 2)
        self.assertIn("journal", report["sessions"][0]["errors"])

    def test_unfinished_and_orphaned_sessions(self):
        path, _ = self.fixture()
        metadata = read_metadata(path.with_suffix(".json"))
        write_json(path.with_suffix(".json"), metadata | {"status": "running", "end_time_utc": None, "duration_s": None})
        write_json(self.root / "session_without_csv.json", metadata)
        report = validate_local(self.root)
        self.assertEqual(report["status"], "invalid")
        self.assertEqual(report["local"]["interrupted_sessions"], 1)
        self.assertEqual(report["orphan_metadata"], ["session_without_csv.json"])
        self.assertTrue(path.exists())

    def test_duplicates_invalid_values_gap_and_counter_reset(self):
        def edit(rows):
            rows[1]["timestamp_utc"] = rows[0]["timestamp_utc"]
            rows[1]["cpu_percent"] = 101
            rows[1]["ram_percent"] = -1
            rows[1]["net_sent_bytes_s"] = -5
            rows[1]["sample_interval_s"] = 1.8
            rows[2]["disk_read_bytes_s"] = ""
            rows[2]["counter_reset_fields"] = "disk_read_bytes_s"

        self.fixture(row_edit=edit)
        report = validate_local(self.root)
        summary = report["local"]
        session = report["sessions"][0]
        self.assertEqual(report["status"], "invalid")
        self.assertEqual(summary["duplicates"], 1)
        self.assertEqual(summary["gaps"], 1)
        self.assertEqual(summary["counter_resets"]["disk_read_bytes_s"], 1)
        self.assertEqual(summary["missing_by_field"]["disk_read_bytes_s"], 1)
        self.assertEqual(summary["unavailable_by_field"]["gpu_temperature"], 3)
        self.assertEqual(session["errors"]["value"]["count"], 2)
        self.assertIn("negative_rate", session["errors"])

    def test_schema_version_and_row_shape_errors(self):
        path, _ = self.fixture()
        metadata = read_metadata(path.with_suffix(".json"))
        write_json(path.with_suffix(".json"), metadata | {"schema_version": "99.0"})
        with path.open("a", encoding="utf-8") as file:
            file.write("partially written row\n")
        report = validate_local(self.root)
        self.assertEqual(report["local"]["schema_errors"], 1)
        self.assertIn("csv", report["sessions"][0]["errors"])
        self.assertIn("sample_count", report["sessions"][0]["errors"])

    def test_legacy_csv_is_readable_but_without_provenance(self):
        self.fixture(legacy=True)
        report = validate_local(self.root)
        session = report["sessions"][0]
        self.assertEqual(session["schema_version"], "0.1")
        self.assertEqual(session["samples"], 3)
        self.assertIn("metadata", session["errors"])
        self.assertEqual(report["local"]["sessions"], 0)
