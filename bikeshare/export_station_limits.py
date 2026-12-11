"""Export September delivery limits inferred by the station knowledge base."""

import argparse
import json
from datetime import time
from pathlib import Path

from bikeshare.evaluation import INITIAL_BIKES, SCENARIO_LIMIT, SEPTEMBER, load_forecasts
from knowledge_representation.station_rules import (
    BikeShareKnowledgeBase,
    MorningSnapshot,
    StationFrame,
    load_project_input,
)


RETURN_RESERVE = 2
DISPATCH_TIME = time(7)


def simulated_snapshots(station_ids):
    """Yield the evaluation's default simulated station states."""
    for day in SEPTEMBER:
        for station_id in sorted(station_ids):
            yield MorningSnapshot(
                station_id=station_id,
                service_date=day.isoformat(),
                as_of="06:55",
                status="open",
                dock_capacity=INITIAL_BIKES + RETURN_RESERVE + SCENARIO_LIMIT,
                unavailable_dock_count=0,
                bikes_at_0700=INITIAL_BIKES,
                reserve_dock_count=RETURN_RESERVE,
            )


def september_limits(forecasts, snapshots, stations=()):
    """Infer a delivery limit for each trained station on every September date."""
    station_ids = set(forecasts[False])
    expected = {(s, day.isoformat()) for day in SEPTEMBER for s in station_ids}
    seen = set()
    kb = BikeShareKnowledgeBase(stations or [StationFrame(s) for s in sorted(station_ids)])
    for snapshot in snapshots:
        key = (snapshot.station_id, snapshot.service_date)
        if key not in expected:
            raise ValueError(f"Unexpected station/date: {key[0]} on {key[1]}.")
        if snapshot.bikes_at_0700 != INITIAL_BIKES:
            raise ValueError(f"{key[0]} on {key[1]} must start with {INITIAL_BIKES} bikes for the replay.")
        as_of = time.fromisoformat(snapshot.as_of)
        if as_of.tzinfo is not None or as_of > DISPATCH_TIME:
            raise ValueError(f"{key[0]} on {key[1]} needs a local snapshot at or before 07:00.")
        kb.add_snapshot(snapshot)
        seen.add(key)

    if missing := expected - seen:
        station_id, service_date = min(missing)
        raise ValueError(f"Missing snapshot for {station_id} on {service_date} ({len(missing)} missing).")

    limits_by_date = {}
    for day in SEPTEMBER:
        service_date = day.isoformat()
        limits = kb.evaluate(service_date)
        curves = forecasts[day.weekday() >= 5]
        for station_id, limit in limits.items():
            if limit["max_delivery"] >= len(curves[station_id]):
                raise ValueError(f"{station_id} on {service_date}: delivery limit exceeds forecast support.")
        limits_by_date[service_date] = limits
    return limits_by_date


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=Path("evaluation/inputs"),
                        help="Directory containing the trained Bayesian CPT")
    parser.add_argument("--snapshots", type=Path, help="Station-rules JSON with September snapshots")
    parser.add_argument("--output", type=Path, default=Path("outputs/september_station_limits.json"))
    args = parser.parse_args()

    try:
        forecasts = load_forecasts(args.inputs)
        if args.snapshots:
            stations, snapshots = load_project_input(args.snapshots)
        else:
            stations, snapshots = (), simulated_snapshots(forecasts[False])
        limits = september_limits(forecasts, snapshots, stations)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(limits, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    count = sum(len(daily) for daily in limits.values())
    print(f"Wrote {count} station limits for {len(limits)} dates to {args.output}")


if __name__ == "__main__":
    main()
