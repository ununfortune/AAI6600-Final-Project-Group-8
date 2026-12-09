import json
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from bikeshare.evaluation import (
    PLANNERS, PlanningInput, closure_demo, equal_allocation, evaluate,
    load_inputs, replay_score, run_pipeline,
)


ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        data = json.loads((ROOT / "fixtures/three_stations.json").read_text())
        self.request = PlanningInput(date.fromisoformat(data["service_date"]), data["bike_budget"],
                                     data["risks"], data["limits"])

    def test_equal_respects_caps_and_surplus(self):
        for budget, expected in [(0, (0, 0, 0)), (1, (1, 0, 0)),
                                 (2, (1, 1, 0)), (7, (2, 1, 0))]:
            plan = run_pipeline(replace(self.request, bike_budget=budget), equal_allocation)
            self.assertEqual(plan, dict(zip("ABC", expected)))

    def test_replay_equality_and_strict_excess(self):
        peaks = {"A": 7, "B": 5, "C": 0}
        self.assertEqual(replay_score(peaks, {"A": 2, "B": 0, "C": 0}, 5), 0)
        self.assertEqual(replay_score(peaks, {"A": 1, "B": 1, "C": 0}, 5), 1)

    def test_fixture_closure_respects_remaining_capacity(self):
        self.assertEqual(run_pipeline(self.request, PLANNERS["DP"]), {"A": 2, "B": 0, "C": 0})
        comparison = closure_demo(self.request, "A").set_index("station")
        self.assertEqual(comparison.after.to_dict(), {"A": 0, "B": 1, "C": 0})
        self.assertEqual(self.request.limits["A"]["max_delivery"], 2)

    def test_all_september_plans_and_score_against_held_out_peaks(self):
        curves, replay = load_inputs(ROOT / "evaluation/inputs")
        daily, allocations = evaluate(curves, replay)
        self.assertEqual(len(daily), 270)
        self.assertEqual(len(allocations), 5400)
        self.assertTrue((allocations.delivered <= allocations.max_delivery).all())
        self.assertTrue((daily.bikes_used <= daily.budget).all())
        for row in daily[daily.budget == 0].itertuples():
            self.assertEqual(replay_score(replay[row.day], dict.fromkeys(replay[row.day], 0), 5),
                             row.shortage_stations)
        costs = daily.pivot(index=["day", "budget"], columns="method", values="expected_shortage_stations")
        self.assertTrue((costs.DP <= costs.Greedy + 1e-10).all())
        self.assertTrue((costs.DP <= costs.Equal + 1e-10).all())


if __name__ == "__main__":
    unittest.main()
