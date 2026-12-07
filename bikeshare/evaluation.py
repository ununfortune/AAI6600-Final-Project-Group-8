"""Compare replenishment plans against a held-out morning trip replay."""

import argparse
import json
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from bikeshare.pipeline import PlanningInput, run_pipeline
from resource_planning.dynamic_programming import dp_allocation
from resource_planning.greedy import greedy_allocation


SEPTEMBER = [date(2024, 9, 1) + timedelta(days=i) for i in range(30)]
BUDGETS = (0, 20, 40)
INITIAL_BIKES = 5
SCENARIO_LIMIT = 10


def equal_allocation(request):
    """Give each eligible station one bike per round. Break ties by station ID."""
    allocation = dict.fromkeys(sorted(request.limits), 0)
    remaining = request.bike_budget
    while remaining:
        eligible = [s for s, q in allocation.items() if q < request.limits[s]["max_delivery"]]
        if not eligible:
            break
        for station in eligible[:remaining]:
            allocation[station] += 1
            remaining -= 1
    return allocation


def adapt_planner(algorithm):
    """Translate the shared validated request into Member 3's station records."""
    def plan(request):
        stations = [
            {"station_id": s, "max_bikes": limit["max_delivery"],
             "is_open": limit["max_delivery"] > 0, "probabilities": request.risks[s]}
            for s, limit in sorted(request.limits.items())
        ]
        return algorithm(stations, request.bike_budget)
    return plan


PLANNERS = {"Equal": equal_allocation, "Greedy": adapt_planner(greedy_allocation),
            "DP": adapt_planner(dp_allocation)}


def replay_score(peaks, allocation, initial_bikes):
    """Count a station once if recorded net departures ever exceed available bikes."""
    if peaks.keys() != allocation.keys():
        raise ValueError("Replay and allocation cover different stations.")
    return sum(peak > initial_bikes + allocation[s] for s, peak in peaks.items())


def load_inputs(folder):
    # The CPT is fitted on July/August. No September trip information enters a planner.
    cpt = pd.read_csv(folder / "bayesian_cpt.csv", dtype={"station": str}, float_precision="round_trip")
    stations = sorted(cpt.station.unique())
    if len(stations) != 20:
        raise ValueError("Expected the 20 stations selected in training.")
    forecasts = {False: {}, True: {}}
    for (s, weekend), group in cpt.groupby(["station", "weekend"]):
        group = group.sort_values("peak")
        p = group.probability
        if (group.peak.tolist() != list(range(len(group))) or group.peak.max() <= INITIAL_BIKES
                or p.isna().any() or not p.between(0, 1).all() or abs(p.sum() - 1) > 1e-8):
            raise ValueError(f"Invalid fitted distribution for {s}, weekend={weekend}.")
        # The final bin includes overflow. Only thresholds strictly below it are supported.
        forecasts[weekend][s] = [float(p[group.peak > INITIAL_BIKES + q].sum())
                                 for q in range(len(group) - 1 - INITIAL_BIKES)]
    if any(set(curves) != set(stations) for curves in forecasts.values()):
        raise ValueError("Missing weekday or weekend forecast.")

    replay = pd.read_csv(folder / "evaluation_daily.csv", dtype={"station": str},
                         usecols=["day", "station", "peak"])
    replay["day"] = replay.day.map(date.fromisoformat)
    expected = pd.MultiIndex.from_product([SEPTEMBER, stations], names=["day", "station"])
    peaks = replay.set_index(["day", "station"]).peak
    if (not peaks.index.is_unique or len(peaks) != len(expected) or not expected.isin(peaks.index).all()
            or peaks.isna().any() or (peaks < 0).any() or (peaks % 1 != 0).any()):
        raise ValueError("Expected one nonnegative integer peak for every selected station and September date.")
    return forecasts, {day: peaks.loc[day].astype(int).to_dict() for day in SEPTEMBER}


def closure_demo(request, station=None):
    """Replan the same morning and budget after changing one station limit."""
    planner = PLANNERS["DP"]
    before = run_pipeline(request, planner)
    if station is None:
        station = min(before, key=lambda s: (-before[s], s))
    if station not in before:
        raise ValueError(f"Unknown closure-demo station: {station}")
    closed_limits = {**request.limits, station: {"max_delivery": 0, "reason": "Temporary closure"}}
    after = run_pipeline(replace(request, limits=closed_limits), planner)
    return pd.DataFrame([{"day": request.service_date, "budget": request.bike_budget,
                          "station": s, "closed_in_demo": s == station,
                          "before": before[s], "after": after[s], "change": after[s] - before[s]}
                         for s in sorted(before)])


def limits_for(day, curves, daily_limits):
    if daily_limits is not None:
        return daily_limits[day.isoformat()]
    return {s: {"max_delivery": SCENARIO_LIMIT, "reason": "Simulated open station, 10 refill spaces"}
            for s in curves}


def evaluate(forecasts, replay, daily_limits=None):
    rows, allocations = [], []
    for day in SEPTEMBER:
        curves = forecasts[day.weekday() >= 5]
        limits = limits_for(day, curves, daily_limits)
        for budget in BUDGETS:
            request = PlanningInput(day, budget, curves, limits)
            for method, planner in PLANNERS.items():
                plan = run_pipeline(request, planner)
                rows.append({"day": day, "budget": budget, "method": method,
                             "shortage_stations": replay_score(replay[day], plan, INITIAL_BIKES),
                             "expected_shortage_stations": sum(curves[s][q] for s, q in plan.items()),
                             "bikes_used": sum(plan.values())})
                allocations.extend({"day": day, "budget": budget, "method": method,
                                    "station": s, "max_delivery": limits[s]["max_delivery"],
                                    "delivered": q} for s, q in plan.items())
    return pd.DataFrame(rows), pd.DataFrame(allocations)


def plot_results(summary, closure, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ["#637386", "#278476", "#3159A5"]
    table = summary.pivot(index="budget", columns="method", values="shortage_station_days")
    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    table[list(PLANNERS)].plot.bar(ax=ax, rot=0, color=colors, width=0.76)
    for container in ax.containers:
        ax.bar_label(container, padding=2, fontsize=9)
    ax.set(xlabel="Spare bikes available each morning", ylabel="Shortage station-days (out of 600)",
           title="September 2024  |  Simulated morning shortages")
    ax.set_ylim(0, max(1, table.max().max()) * 1.24)
    ax.legend(title=None, ncols=3)
    fig.savefig(output / "september.png", dpi=170)
    plt.close(fig)

    changed = closure[closure.change != 0].sort_values(["change", "station"])
    fig, ax = plt.subplots(figsize=(8, max(3.4, len(changed) * 0.55 + 1.9)), layout="constrained")
    if changed.empty:
        changed = closure.loc[closure.closed_in_demo]
    changed.set_index("station")[["before", "after"]].plot.barh(ax=ax, color=[colors[0], colors[2]])
    ax.set(xlabel="Bikes delivered", ylabel="Station ID",
           title=f"Temporary closure of {closure.loc[closure.closed_in_demo, 'station'].iloc[0]}  |  DP plan")
    ax.legend(["Before closure", "After closure"])
    ax.xaxis.get_major_locator().set_params(integer=True)
    fig.savefig(output / "closure.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=Path("evaluation/inputs"))
    parser.add_argument("--output", type=Path, default=Path("outputs/member5"))
    parser.add_argument("--limits", type=Path, help="Optional JSON mapping ISO date to station limits")
    parser.add_argument("--close-station", help="Optional closure-demo station receiving a DP delivery")
    args = parser.parse_args()
    forecasts, replay = load_inputs(args.inputs)
    daily_limits = None
    if args.limits:
        daily_limits = json.loads(args.limits.read_text(encoding="utf-8"))
        if set(daily_limits) != {day.isoformat() for day in SEPTEMBER}:
            raise ValueError("The limits file must cover all 30 September dates.")
    daily, allocations = evaluate(forecasts, replay, daily_limits)
    summary = daily.groupby(["budget", "method"], as_index=False, sort=False).agg(
        shortage_station_days=("shortage_stations", "sum"),
        mean_shortage_stations_per_day=("shortage_stations", "mean"),
        mean_expected_shortage_stations=("expected_shortage_stations", "mean"),
        mean_bikes_used=("bikes_used", "mean"))
    day = date(2024, 9, 16)
    curves = forecasts[day.weekday() >= 5]
    limits = limits_for(day, curves, daily_limits)
    closure = closure_demo(PlanningInput(day, 20, curves, limits), args.close_station)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, frame in [("daily", daily), ("allocations", allocations), ("summary", summary),
                        ("closure", closure)]:
        frame.to_csv(args.output / f"{name}.csv", index=False)
    plot_results(summary, closure, args.output)
    print(summary.to_string(index=False, float_format=lambda n: f"{n:.3f}"))
    print(closure.loc[closure.change != 0].to_string(index=False))


if __name__ == "__main__":
    main()
