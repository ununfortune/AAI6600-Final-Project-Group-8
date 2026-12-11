"""Verify the station-rules handoff to the September replay."""

from dataclasses import replace
from pathlib import Path
import unittest

from bikeshare.evaluation import evaluate, load_inputs
from bikeshare.export_station_limits import september_limits, simulated_snapshots


INPUTS = Path(__file__).resolve().parents[1] / "evaluation" / "inputs"


class StationLimitsExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.forecasts, cls.replay = load_inputs(INPUTS)
        cls.snapshots = list(simulated_snapshots(cls.forecasts[False]))

    def test_rule_limits_drive_replay_and_block_closed_stations(self):
        snapshots = [
            replace(s, status="temporarily_closed")
            if (s.station_id, s.service_date) == ("JC013", "2024-09-16") else s
            for s in self.snapshots
        ]
        limits = september_limits(self.forecasts, snapshots)
        self.assertEqual(len(limits), 30)
        self.assertEqual(sum(len(daily) for daily in limits.values()), 600)
        self.assertEqual(limits["2024-09-15"]["JC013"]["max_delivery"], 10)
        self.assertEqual(limits["2024-09-16"]["JC013"]["max_delivery"], 0)
        self.assertIn("temporarily closed", limits["2024-09-16"]["JC013"]["reason"])
        daily, allocations = evaluate(self.forecasts, self.replay, limits)
        self.assertEqual(len(daily), 270)
        self.assertEqual(len(allocations), 5400)
        closed = allocations[allocations.station.eq("JC013")
                             & allocations.day.astype(str).eq("2024-09-16")]
        self.assertEqual(closed.delivered.tolist(), [0] * 9)

    def test_rejects_incomplete_or_late_snapshots(self):
        with self.assertRaisesRegex(ValueError, "Missing snapshot"):
            september_limits(self.forecasts, self.snapshots[1:])
        late = [replace(self.snapshots[0], as_of="08:00"), *self.snapshots[1:]]
        with self.assertRaisesRegex(ValueError, "at or before 07:00"):
            september_limits(self.forecasts, late)
