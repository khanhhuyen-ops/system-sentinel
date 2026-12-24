"""Exercise the controlled-workload workflow with mocks and no active load."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from datetime import timedelta
import io
from pathlib import Path
import platform
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

from scripts import simulate_scenarios as scenarios
from sentinel.collection.journal import read_event
from sentinel.collection.session import FIELDS, SCHEMA_VERSION, utc_now
from sentinel.io import write_json


class TestScenarios(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        identifier = uuid.uuid4().hex
        self.now = utc_now()
        self.session = self.root / f"session_synthetic_test_{identifier}.csv"
        self.metadata = {
            "session_id": identifier, "device_id": "fixture", "source_type": "controlled_local",
            "schema_version": SCHEMA_VERSION, "platform": platform.system(), "status": "running",
            "intended_label": "unknown", "sample_interval_s": 2.0, "start_time_utc": (self.now - timedelta(seconds=5)).isoformat(),
        }
        write_json(self.session.with_suffix(".json"), self.metadata)
        with self.session.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            for offset in (3, 1):
                writer.writerow({"session_id": identifier, "timestamp_utc": (self.now - timedelta(seconds=offset)).isoformat()})

    def test_default_previews_never_call_trial(self):
        for scenario in scenarios.WORKLOADS:
            with self.subTest(scenario=scenario), patch.object(scenarios, "run_trial") as run, \
                    patch("sys.argv", ["simulate_scenarios.py", scenario]), redirect_stdout(io.StringIO()) as output:
                scenarios.main()
                run.assert_not_called()
                self.assertIn("Preview only", output.getvalue())

    def test_execute_requires_running_session_argument(self):
        with patch("sys.argv", ["simulate_scenarios.py", "cpu_spike", "--execute"]), \
                patch.object(scenarios, "run_trial") as run, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit) as stopped:
            scenarios.main()
        self.assertEqual(stopped.exception.code, 2)
        run.assert_not_called()

    def test_guards_reject_busy_cpu_low_ram_and_low_disk(self):
        cases = (
            (90, 1024, 1024, "CPU"),
            (5, 400, 1024, "RAM"),
            (5, 1024, 100, "disk"),
        )
        for cpu, ram_mib, disk_mib, message in cases:
            with self.subTest(message=message), patch.object(scenarios, "utc_now", return_value=self.now), \
                    patch.object(scenarios.psutil, "cpu_percent", return_value=cpu), \
                    patch.object(scenarios.psutil, "virtual_memory", return_value=SimpleNamespace(available=ram_mib * scenarios.MIB)), \
                    patch.object(scenarios.shutil, "disk_usage", return_value=SimpleNamespace(free=disk_mib * scenarios.MIB)), \
                    self.assertRaisesRegex(ValueError, message):
                scenarios._preflight(self.session, "mixed_resources")

    def test_only_successful_workload_interval_has_anomaly_label(self):
        end = self.now + timedelta(seconds=8)
        with patch.object(scenarios, "_preflight", return_value=(self.metadata, 2)), \
                patch.object(scenarios, "_run_workload", return_value=({"start": self.now, "end": end}, "finished")), \
                patch.object(scenarios, "utc_now", return_value=end + timedelta(seconds=4)), \
                patch.object(scenarios.time, "sleep"), redirect_stdout(io.StringIO()):
            self.assertEqual(scenarios.run_trial(self.session, "cpu_spike", 8), "finished")
        events = sorted((read_event(p) for p in (self.root / "events").glob("*.json")), key=lambda event: event.start)
        self.assertEqual([(e.phase, e.label) for e in events], [("baseline", "unknown"), ("workload", "anomaly"), ("recovery", "unknown")])
        self.assertEqual(events[0].end, events[1].start)
        self.assertEqual(events[1].end, events[2].start)
        self.assertFalse(list(self.root.glob(".sentinel-trial-*")))
        self.assertFalse(list(self.root.glob("*.scenario.lock")))

    def test_timeout_leaves_workload_label_unknown(self):
        with patch.object(scenarios, "_preflight", return_value=(self.metadata, 2)), \
                patch.object(scenarios, "_run_workload", return_value=({"start": self.now}, "timeout")), \
                patch.object(scenarios, "utc_now", return_value=self.now + timedelta(seconds=13)), redirect_stdout(io.StringIO()):
            self.assertEqual(scenarios.run_trial(self.session, "cpu_spike", 8), "timeout")
        events = [read_event(p) for p in (self.root / "events").glob("*.json")]
        self.assertEqual({(e.phase, e.label) for e in events}, {("baseline", "unknown"), ("workload", "unknown")})
