"""Run a resource planner against the shared forecast and station limits."""

import argparse
import json
from datetime import date
from pathlib import Path

from resource_planning.dynamic_programming import dp_allocation
from resource_planning.greedy import greedy_allocation

from bikeshare.pipeline import PlanningInput, run_pipeline


PLANNERS = {"exact": dp_allocation, "greedy": greedy_allocation}


def allocate(request: PlanningInput, *, strategy: str = "exact") -> dict[str, int]:
    """Return a validated allocation using the selected planning algorithm."""
    if strategy not in PLANNERS:
        raise ValueError(f"Unknown planning strategy: {strategy}")

    def plan(validated: PlanningInput) -> dict[str, int]:
        # The shared contract supplies delivery caps. A zero cap blocks all
        # deliveries, whether a station is closed or has no available docks.
        stations = [
            {
                "station_id": station_id,
                "is_open": True,
                "max_bikes": validated.limits[station_id]["max_delivery"],
                "probabilities": validated.risks[station_id],
            }
            for station_id in sorted(validated.limits)
        ]
        budget = min(validated.bike_budget, sum(station["max_bikes"] for station in stations))
        return PLANNERS[strategy](stations, budget)

    return run_pipeline(request, plan)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="JSON file with the PlanningInput fields")
    parser.add_argument("--strategy", choices=PLANNERS, default="exact")
    args = parser.parse_args()

    try:
        payload = json.loads(args.request.read_text(encoding="utf-8"))
        request = PlanningInput(
            service_date=date.fromisoformat(payload["service_date"]),
            bike_budget=payload["bike_budget"],
            risks=payload["risks"],
            limits=payload["limits"],
        )
        allocation = allocate(request, strategy=args.strategy)
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))

    print(json.dumps({
        "service_date": request.service_date.isoformat(),
        "bike_budget": request.bike_budget,
        "strategy": args.strategy,
        "allocation": allocation,
    }, indent=2))


if __name__ == "__main__":
    main()
