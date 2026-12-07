"""Check both planners through the shared pipeline interface."""

from datetime import date
import unittest

from bikeshare.pipeline import PlanningInput
from bikeshare.planning import allocate


class PlanningIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.request = PlanningInput(
            service_date=date(2024, 9, 3),
            bike_budget=2,
            risks={"A": [0.8, 0.7, 0.2], "B": [0.7, 0.4, 0.25], "C": [0.9]},
            limits={
                "A": {"max_delivery": 2, "reason": "Open"},
                "B": {"max_delivery": 2, "reason": "Open"},
                "C": {"max_delivery": 0, "reason": "Closed"},
            },
        )

    def test_selects_planner_and_enforces_closed_station_limit(self):
        self.assertEqual(allocate(self.request, strategy="exact"), {"A": 2, "B": 0, "C": 0})
        self.assertEqual(allocate(self.request, strategy="greedy"), {"A": 0, "B": 2, "C": 0})

    def test_validates_forecast_before_planning(self):
        self.request.risks["A"] = [0.8]
        for strategy in ("exact", "greedy"):
            with self.subTest(strategy=strategy):
                with self.assertRaisesRegex(ValueError, "forecast is missing"):
                    allocate(self.request, strategy=strategy)
