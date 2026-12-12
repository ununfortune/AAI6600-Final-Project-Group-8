"""Bike-share station knowledge base and refill-limit rules.

This module provides the station-rule component described in the group
README. Its public hand-off is:

    dict[station_id, {"max_delivery": int, "reason": str}]

The knowledge base uses typed station/snapshot/decision frames and an
explicit production-rule table. The forward- and backward-chaining
structure follows the team's earlier KR assignment, while the domain
facts and rules are adapted to bike-share operations.

No third-party package is required. A station snapshot must describe the
state known before the 7:00 a.m. dispatch decision. If historical station
state is unavailable, mark its source as "simulated".
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping, Sequence, TypedDict

StationStatus = Literal["open", "temporarily_closed", "closed", "unknown"]
SnapshotSource = Literal["observed", "simulated"]


class StationLimit(TypedDict):
    """Exact output shape consumed by the shared planning pipeline."""

    max_delivery: int
    reason: str


@dataclass(frozen=True)
class TypedRelation:
    """A declared relation in the frame-based knowledge representation."""

    name: str
    domain: str
    range: str
    description: str


# More than ten typed relations are declared to satisfy the KR component
# schema requirement and make fact provenance inspectable.
RELATION_SCHEMA: tuple[TypedRelation, ...] = (
    TypedRelation("station_has_id", "Station", "string", "Stable station key"),
    TypedRelation("station_has_name", "Station", "string", "Display name"),
    TypedRelation("station_in_city", "Station", "string", "Municipality"),
    TypedRelation("station_has_latitude", "Station", "float", "Latitude"),
    TypedRelation("station_has_longitude", "Station", "float", "Longitude"),
    TypedRelation("station_selected_from", "Station", "string", "Selection period"),
    TypedRelation("station_has_snapshot", "Station", "MorningSnapshot", "Daily state"),
    TypedRelation("snapshot_for_station", "MorningSnapshot", "Station", "Snapshot owner"),
    TypedRelation("snapshot_has_date", "MorningSnapshot", "date", "Service date"),
    TypedRelation("snapshot_has_time", "MorningSnapshot", "time", "Observation time"),
    TypedRelation("snapshot_has_status", "MorningSnapshot", "StationStatus", "Open/closed state"),
    TypedRelation("snapshot_has_capacity", "MorningSnapshot", "integer", "Total docks"),
    TypedRelation("snapshot_has_unavailable_docks", "MorningSnapshot", "integer", "Unusable docks"),
    TypedRelation("snapshot_has_bikes", "MorningSnapshot", "integer", "Bikes present before dispatch"),
    TypedRelation("snapshot_has_reserve", "MorningSnapshot", "integer", "Docks reserved for returns"),
    TypedRelation("snapshot_has_source", "MorningSnapshot", "SnapshotSource", "Observed or simulated"),
    TypedRelation("station_has_decision", "Station", "RefillDecision", "Derived station limit"),
    TypedRelation("decision_for_station", "RefillDecision", "Station", "Decision owner"),
    TypedRelation("decision_has_max_delivery", "RefillDecision", "integer", "Maximum replenishment"),
    TypedRelation("decision_has_reason", "RefillDecision", "string", "Human-readable explanation"),
    TypedRelation("decision_derived_from", "RefillDecision", "MorningSnapshot", "Supporting evidence"),
    TypedRelation("snapshot_has_quality_issue", "MorningSnapshot", "string", "Input validation issue"),
)


@dataclass(frozen=True)
class StationFrame:
    """Relatively stable facts for one selected station."""

    station_id: str
    station_name: str = ""
    city: str = ""
    latitude: float | None = None
    longitude: float | None = None
    selection_period: str = "2024-07_to_2024-08"

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> "StationFrame":
        station_id = _required_string(row, ("station_id", "id"), "station_id")
        latitude = _optional_float(row, ("latitude", "lat"))
        longitude = _optional_float(row, ("longitude", "lon", "lng"))
        return cls(
            station_id=station_id,
            station_name=str(row.get("station_name", row.get("name", "")) or ""),
            city=str(row.get("city", "") or ""),
            latitude=latitude,
            longitude=longitude,
            selection_period=str(
                row.get("selection_period", "2024-07_to_2024-08")
            ),
        )


@dataclass(frozen=True)
class MorningSnapshot:
    """Station state supplied to the 7:00 a.m. restocking decision."""

    station_id: str
    service_date: str
    as_of: str
    status: StationStatus
    dock_capacity: int | None
    unavailable_dock_count: int | None
    bikes_at_0700: int | None
    reserve_dock_count: int | None = 2
    snapshot_source: SnapshotSource = "simulated"

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> "MorningSnapshot":
        station_id = _required_string(row, ("station_id", "id"), "station_id")
        status = _normalize_status(row.get("status", row.get("station_status")))
        return cls(
            station_id=station_id,
            service_date=str(
                row.get("service_date", row.get("snapshot_date", row.get("date", "")))
                or ""
            ),
            as_of=str(row.get("as_of", row.get("snapshot_time", "06:55")) or ""),
            status=status,
            dock_capacity=_optional_int(row, ("dock_capacity", "capacity")),
            unavailable_dock_count=_optional_int(
                row, ("unavailable_dock_count", "unavailable_docks"), default=None
            ),
            bikes_at_0700=_optional_int(
                row, ("bikes_at_0700", "bikes_present", "current_bikes"), default=None
            ),
            reserve_dock_count=_optional_int(
                row, ("reserve_dock_count", "reserve_docks"), default=2
            ),
            snapshot_source=_normalize_source(
                row.get("snapshot_source", row.get("source", "simulated"))
            ),
        )


@dataclass(frozen=True)
class ProductionRule:
    """One production rule: all premise facts imply one conclusion."""

    rule_id: str
    premises: tuple[str, ...]
    conclusion: str
    explanation: str


# The rule table and chaining functions adapt the structure of the earlier
# KR assignment. Data-quality rules are separated from operating policy.
RULES: tuple[ProductionRule, ...] = (
    ProductionRule("R1", ("status_closed",), "delivery_blocked", "Closed stations cannot receive deliveries."),
    ProductionRule("R2", ("status_temporarily_closed",), "delivery_blocked", "Temporarily closed stations cannot receive deliveries."),
    ProductionRule("R3", ("status_unknown",), "review_required", "Unknown station status must be reviewed."),
    ProductionRule("R4", ("snapshot_invalid",), "review_required", "Invalid or incomplete capacity facts must be reviewed."),
    ProductionRule("R5", ("status_open",), "station_open", "The station is open for the dispatch window."),
    ProductionRule("R6", ("snapshot_valid",), "capacity_facts_valid", "The dock and inventory facts are internally consistent."),
    ProductionRule("R7", ("station_open", "capacity_facts_valid"), "capacity_check_allowed", "An open station with valid facts can be checked for delivery space."),
    ProductionRule("R8", ("capacity_check_allowed", "space_after_reserve"), "positive_delivery_limit", "At least one dock remains after preserving the return reserve."),
    ProductionRule("R9", ("capacity_check_allowed", "no_space_after_reserve"), "zero_capacity_limit", "Existing bikes and the return reserve use all remaining docks."),
    ProductionRule("R10", ("review_required",), "delivery_blocked", "A station is not assigned bikes while required facts are unresolved."),
)


@dataclass(frozen=True)
class RefillDecision:
    """Rich internal decision record; only two fields cross the planner API."""

    station_id: str
    service_date: str
    max_delivery: int
    reason: str
    status: StationStatus
    eligible_for_delivery: bool
    rule_trace: tuple[dict[str, Any], ...] = ()
    supporting_facts: tuple[str, ...] = ()
    quality_issues: tuple[str, ...] = ()
    snapshot_source: SnapshotSource = "simulated"

    def planner_value(self) -> StationLimit:
        return {"max_delivery": self.max_delivery, "reason": self.reason}

    def details(self) -> dict[str, Any]:
        return asdict(self)


def forward_chain(facts: Mapping[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Adapt the earlier assignment's fixed-point forward chaining.

    Initial facts are copied. Each conclusion records the rule and premise
    evidence that support it, so a later decision can be explained.
    """
    known: dict[str, Any] = dict(facts)
    trace: list[dict[str, Any]] = []
    changed = True

    while changed:
        changed = False
        for rule in RULES:
            if rule.conclusion in known:
                continue
            if all(premise in known for premise in rule.premises):
                known[rule.conclusion] = {
                    "rule": rule.rule_id,
                    "premises": {
                        premise: known[premise] for premise in rule.premises
                    },
                    "explanation": rule.explanation,
                }
                trace.append({
                    "step": len(trace) + 1,
                    "rule": rule.rule_id,
                    "premises": list(rule.premises),
                    "conclusion": rule.conclusion,
                    "explanation": rule.explanation,
                })
                changed = True
    return known, trace


def backward_chain(
    goal: str,
    facts: Mapping[str, Any],
    path: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Try to prove a decision predicate and retain attempted rule paths."""
    if goal in facts:
        return {"goal": goal, "status": "proved", "evidence": facts[goal]}
    if goal in path:
        return {"goal": goal, "status": "cycle_blocked"}

    attempts: list[dict[str, Any]] = []
    for rule in RULES:
        if rule.conclusion != goal:
            continue
        children = [backward_chain(p, facts, path + (goal,)) for p in rule.premises]
        attempt = {
            "rule": rule.rule_id,
            "explanation": rule.explanation,
            "premises": children,
        }
        attempts.append(attempt)
        if all(child["status"] == "proved" for child in children):
            return {"goal": goal, "status": "proved", "proof": attempt}
    return {"goal": goal, "status": "unknown", "attempts": attempts}


def validate_snapshot(snapshot: MorningSnapshot) -> list[str]:
    """Check numeric facts for an open station before applying the rules."""
    if snapshot.status != "open":
        return []

    issues: list[str] = []
    fields = {
        "dock_capacity": snapshot.dock_capacity,
        "unavailable_dock_count": snapshot.unavailable_dock_count,
        "bikes_at_0700": snapshot.bikes_at_0700,
        "reserve_dock_count": snapshot.reserve_dock_count,
    }
    for name, value in fields.items():
        if value is None:
            issues.append(f"Missing required field: {name}.")
        elif type(value) is not int:
            issues.append(f"{name} must be an integer.")
        elif value < 0:
            issues.append(f"{name} cannot be negative.")

    if issues:
        return issues

    assert snapshot.dock_capacity is not None
    assert snapshot.unavailable_dock_count is not None
    assert snapshot.bikes_at_0700 is not None
    assert snapshot.reserve_dock_count is not None

    usable_docks = snapshot.dock_capacity - snapshot.unavailable_dock_count
    if snapshot.unavailable_dock_count > snapshot.dock_capacity:
        issues.append("Unavailable docks cannot exceed total dock capacity.")
    elif snapshot.bikes_at_0700 > usable_docks:
        issues.append("Bikes present cannot exceed usable dock capacity.")
    return issues


def evaluate_snapshot(snapshot: MorningSnapshot) -> RefillDecision:
    """Apply station-status and dock-capacity rules to one snapshot."""
    issues = validate_snapshot(snapshot)
    facts: dict[str, Any] = {
        "station_id": snapshot.station_id,
        "service_date": snapshot.service_date,
        "as_of": snapshot.as_of,
        "snapshot_source": snapshot.snapshot_source,
        "status": snapshot.status,
    }

    status_fact = {
        "open": "status_open",
        "closed": "status_closed",
        "temporarily_closed": "status_temporarily_closed",
        "unknown": "status_unknown",
    }[snapshot.status]
    facts[status_fact] = {"value": snapshot.status}

    if issues:
        facts["snapshot_invalid"] = {"issues": issues}
    elif snapshot.status == "open":
        facts["snapshot_valid"] = {
            "dock_capacity": snapshot.dock_capacity,
            "unavailable_dock_count": snapshot.unavailable_dock_count,
            "bikes_at_0700": snapshot.bikes_at_0700,
            "reserve_dock_count": snapshot.reserve_dock_count,
        }

    remaining_after_reserve: int | None = None
    if snapshot.status == "open" and not issues:
        assert snapshot.dock_capacity is not None
        assert snapshot.unavailable_dock_count is not None
        assert snapshot.bikes_at_0700 is not None
        assert snapshot.reserve_dock_count is not None
        remaining_after_reserve = (
            snapshot.dock_capacity
            - snapshot.unavailable_dock_count
            - snapshot.bikes_at_0700
            - snapshot.reserve_dock_count
        )
        if remaining_after_reserve > 0:
            facts["space_after_reserve"] = {"remaining": remaining_after_reserve}
        else:
            facts["no_space_after_reserve"] = {"remaining": remaining_after_reserve}

    known, trace = forward_chain(facts)
    max_delivery = 0
    eligible = False

    if "status_closed" in facts:
        reason = "Station is closed; no delivery is allowed."
    elif "status_temporarily_closed" in facts:
        reason = "Station is temporarily closed; no delivery is allowed."
    elif "review_required" in known:
        if snapshot.status == "unknown":
            reason = "Station status is unknown; review it before assigning bikes."
        else:
            reason = "Station snapshot is incomplete or inconsistent: " + " ".join(issues)
    elif "positive_delivery_limit" in known:
        assert remaining_after_reserve is not None
        max_delivery = max(0, remaining_after_reserve)
        eligible = max_delivery > 0
        reason = (
            f"{snapshot.dock_capacity} total docks - "
            f"{snapshot.unavailable_dock_count} unavailable - "
            f"{snapshot.bikes_at_0700} bikes present - "
            f"{snapshot.reserve_dock_count} reserved for returns = "
            f"{max_delivery} delivery spaces."
        )
    elif "zero_capacity_limit" in known:
        eligible = False
        reason = (
            "No delivery space remains after accounting for existing bikes "
            f"and the {snapshot.reserve_dock_count}-dock return reserve."
        )
    else:
        # Defensive fallback if a future status/rule is added without a result.
        reason = "No delivery limit could be established from the available facts."

    supporting = tuple(
        key for key in (
            "status_open", "status_closed", "status_temporarily_closed",
            "status_unknown", "snapshot_valid", "snapshot_invalid",
            "space_after_reserve", "no_space_after_reserve",
        ) if key in facts
    )
    return RefillDecision(
        station_id=snapshot.station_id,
        service_date=snapshot.service_date,
        max_delivery=max_delivery,
        reason=reason,
        status=snapshot.status,
        eligible_for_delivery=eligible,
        rule_trace=tuple(trace),
        supporting_facts=supporting,
        quality_issues=tuple(issues),
        snapshot_source=snapshot.snapshot_source,
    )


class BikeShareKnowledgeBase:
    """Frame-based station KB with typed relations, queries, and inference."""

    def __init__(self, stations: Iterable[StationFrame] = ()) -> None:
        station_rows = list(stations)
        self._strict_station_membership = bool(station_rows)
        self.stations: dict[str, StationFrame] = {}
        self.snapshots: list[MorningSnapshot] = []
        self.decisions: dict[tuple[str, str], RefillDecision] = {}
        for station in station_rows:
            self.add_station(station)

    def add_station(self, station: StationFrame) -> None:
        if not station.station_id.strip():
            raise ValueError("station_id cannot be empty.")
        if station.station_id in self.stations:
            raise ValueError(f"Duplicate station_id: {station.station_id}")
        self.stations[station.station_id] = station

    def add_snapshot(self, snapshot: MorningSnapshot) -> None:
        if self._strict_station_membership and snapshot.station_id not in self.stations:
            raise ValueError(
                f"Snapshot references station outside the KB: {snapshot.station_id}"
            )
        key = (snapshot.station_id, snapshot.service_date)
        if any((s.station_id, s.service_date) == key for s in self.snapshots):
            raise ValueError(
                f"Duplicate snapshot for {snapshot.station_id} on {snapshot.service_date}"
            )
        if snapshot.station_id not in self.stations:
            # A snapshot can establish a minimal station frame when metadata
            # has not yet been loaded. The data component should provide the
            # richer 20-station profile for final evaluation.
            self.stations[snapshot.station_id] = StationFrame(snapshot.station_id)
        self.snapshots.append(snapshot)

    def evaluate(self, service_date: str | None = None) -> dict[str, StationLimit]:
        selected = self._snapshots_for_date(service_date)
        result: dict[str, StationLimit] = {}
        for snapshot in selected:
            decision = evaluate_snapshot(snapshot)
            self.decisions[(snapshot.station_id, snapshot.service_date)] = decision
            result[snapshot.station_id] = decision.planner_value()
        return result

    def evaluate_with_details(
        self, service_date: str | None = None
    ) -> tuple[dict[str, StationLimit], dict[str, dict[str, Any]]]:
        selected = self._snapshots_for_date(service_date)
        limits: dict[str, StationLimit] = {}
        details: dict[str, dict[str, Any]] = {}
        for snapshot in selected:
            decision = evaluate_snapshot(snapshot)
            self.decisions[(snapshot.station_id, snapshot.service_date)] = decision
            limits[snapshot.station_id] = decision.planner_value()
            details[snapshot.station_id] = decision.details()
        return limits, details

    def _snapshots_for_date(self, service_date: str | None) -> list[MorningSnapshot]:
        if not self.snapshots:
            raise ValueError("The knowledge base contains no morning snapshots.")
        if service_date is None:
            dates = {s.service_date for s in self.snapshots}
            if len(dates) > 1:
                raise ValueError(
                    "Snapshots contain multiple service dates; pass service_date explicitly."
                )
            return list(self.snapshots)
        selected = [s for s in self.snapshots if s.service_date == service_date]
        if not selected:
            raise KeyError(f"No snapshots found for service date {service_date}.")
        return selected

    def query_station(self, station_id: str) -> dict[str, Any]:
        station = self.stations.get(station_id)
        if station is None:
            raise KeyError(f"Unknown station_id: {station_id}")
        snapshots = [s for s in self.snapshots if s.station_id == station_id]
        decisions = {
            service_date: decision.details()
            for (sid, service_date), decision in self.decisions.items()
            if sid == station_id
        }
        return {
            "station": asdict(station),
            "snapshots": [asdict(s) for s in snapshots],
            "decisions": decisions,
        }

    def query_status(
        self, status: str, service_date: str | None = None
    ) -> list[str]:
        normalized = _normalize_status(status)
        selected = self._snapshots_for_date(service_date)
        return sorted(s.station_id for s in selected if s.status == normalized)

    def explain(self, station_id: str, service_date: str | None = None) -> dict[str, Any]:
        matches = [
            s for s in self.snapshots
            if s.station_id == station_id
            and (service_date is None or s.service_date == service_date)
        ]
        if not matches:
            raise KeyError(f"No snapshot for station {station_id}.")
        if len(matches) > 1:
            raise ValueError("Pass service_date when the station has multiple snapshots.")
        snapshot = matches[0]
        decision = self.decisions.get((station_id, snapshot.service_date))
        if decision is None:
            decision = evaluate_snapshot(snapshot)
            self.decisions[(station_id, snapshot.service_date)] = decision
        blocked_goal = backward_chain("delivery_blocked", _initial_fact_view(snapshot))
        positive_goal = backward_chain("positive_delivery_limit", _initial_fact_view(snapshot))
        return {
            "decision": decision.details(),
            "proof_of_delivery_blocked": blocked_goal,
            "proof_of_positive_limit": positive_goal,
        }

    def relation_facts(self) -> list[tuple[str, str, Any]]:
        """Return asserted typed triples: (subject ID, relation, value)."""
        facts: list[tuple[str, str, Any]] = []
        for station in self.stations.values():
            facts.extend([
                (station.station_id, "station_has_id", station.station_id),
                (station.station_id, "station_has_name", station.station_name),
                (station.station_id, "station_in_city", station.city),
                (station.station_id, "station_selected_from", station.selection_period),
            ])
            if station.latitude is not None:
                facts.append((station.station_id, "station_has_latitude", station.latitude))
            if station.longitude is not None:
                facts.append((station.station_id, "station_has_longitude", station.longitude))

        for snapshot in self.snapshots:
            sid = snapshot.station_id
            snap_id = _snapshot_key(snapshot)
            facts.extend([
                (sid, "station_has_snapshot", snap_id),
                (snap_id, "snapshot_for_station", sid),
                (snap_id, "snapshot_has_date", snapshot.service_date),
                (snap_id, "snapshot_has_time", snapshot.as_of),
                (snap_id, "snapshot_has_status", snapshot.status),
                (snap_id, "snapshot_has_source", snapshot.snapshot_source),
            ])
            for relation, value in (
                ("snapshot_has_capacity", snapshot.dock_capacity),
                ("snapshot_has_unavailable_docks", snapshot.unavailable_dock_count),
                ("snapshot_has_bikes", snapshot.bikes_at_0700),
                ("snapshot_has_reserve", snapshot.reserve_dock_count),
            ):
                if value is not None:
                    facts.append((snap_id, relation, value))
            for issue in validate_snapshot(snapshot):
                facts.append((snap_id, "snapshot_has_quality_issue", issue))

        for (station_id, service_date), decision in self.decisions.items():
            decision_id = f"decision::{station_id}::{service_date}"
            facts.extend([
                (station_id, "station_has_decision", decision_id),
                (decision_id, "decision_for_station", station_id),
                (decision_id, "decision_has_max_delivery", decision.max_delivery),
                (decision_id, "decision_has_reason", decision.reason),
                (decision_id, "decision_derived_from", _snapshot_key_for_ids(station_id, service_date)),
            ])
        return facts

    def fact_count(self) -> int:
        return len(self.relation_facts())

    def schema_summary(self) -> dict[str, int]:
        return {
            "station_entities": len(self.stations),
            "morning_snapshot_entities": len(self.snapshots),
            "typed_relation_types": len(RELATION_SCHEMA),
            "asserted_facts": self.fact_count(),
            "production_rules": len(RULES),
        }

    def rubric_coverage(self) -> dict[str, Any]:
        """Report whether the loaded KB meets the minimum KR sizes."""
        summary = self.schema_summary()
        summary["meets_30_fact_minimum"] = summary["asserted_facts"] >= 30
        summary["meets_10_relation_minimum"] = summary["typed_relation_types"] >= 10
        summary["meets_10_rule_minimum"] = summary["production_rules"] >= 10
        return summary


def build_station_limits(
    snapshots: Iterable[MorningSnapshot | Mapping[str, Any]],
) -> dict[str, StationLimit]:
    """Public adapter for the `Station rules` → planner hand-off.

    Pass one service date per call. The returned mapping is compatible with
    the repository README's `dict[str, dict]` contract.
    """
    kb = BikeShareKnowledgeBase()
    for raw in snapshots:
        snapshot = raw if isinstance(raw, MorningSnapshot) else MorningSnapshot.from_mapping(raw)
        kb.add_snapshot(snapshot)
    return kb.evaluate()


def load_station_metadata_csv(path: str | Path) -> list[StationFrame]:
    """Load stable station facts from the top-20 station CSV."""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError(f"No CSV header found in {path}")
        return [StationFrame.from_mapping(row) for row in reader]


def load_project_input(path: str | Path) -> tuple[list[StationFrame], list[MorningSnapshot]]:
    """Read JSON with `stations` and `snapshots` arrays."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    station_rows = data.get("stations", [])
    snapshot_rows = data.get("snapshots", [])
    if not isinstance(station_rows, list) or not isinstance(snapshot_rows, list):
        raise ValueError("JSON input must contain list-valued 'stations' and 'snapshots'.")
    stations = [StationFrame.from_mapping(row) for row in station_rows]
    snapshots = [MorningSnapshot.from_mapping(row) for row in snapshot_rows]
    return stations, snapshots


def process_project_input(
    stations: Iterable[StationFrame],
    snapshots: Iterable[MorningSnapshot],
    service_date: str | None = None,
) -> tuple[dict[str, StationLimit], dict[str, dict[str, Any]], BikeShareKnowledgeBase]:
    """Build the KB, infer limits, and return planner data plus audit details."""
    kb = BikeShareKnowledgeBase(stations)
    for snapshot in snapshots:
        kb.add_snapshot(snapshot)
    limits, details = kb.evaluate_with_details(service_date)
    return limits, details, kb


def demo_input() -> tuple[list[StationFrame], list[MorningSnapshot]]:
    """Three fictional stations for a local interface demo."""
    stations = [
        StationFrame("A", "Demo Station A", "Jersey City", 40.71, -74.04),
        StationFrame("B", "Demo Station B", "Jersey City", 40.72, -74.03),
        StationFrame("C", "Demo Station C", "Jersey City", 40.73, -74.02),
    ]
    snapshots = [
        MorningSnapshot("A", "2024-09-04", "06:55", "open", 12, 0, 3, 2, "simulated"),
        MorningSnapshot("B", "2024-09-04", "06:55", "open", 4, 0, 2, 2, "simulated"),
        MorningSnapshot("C", "2024-09-04", "06:55", "temporarily_closed", None, None, None, 2, "simulated"),
    ]
    return stations, snapshots


def _initial_fact_view(snapshot: MorningSnapshot) -> dict[str, Any]:
    """Create raw predicate facts for a backward proof query."""
    issues = validate_snapshot(snapshot)
    facts: dict[str, Any] = {}
    facts[{
        "open": "status_open",
        "closed": "status_closed",
        "temporarily_closed": "status_temporarily_closed",
        "unknown": "status_unknown",
    }[snapshot.status]] = {"value": snapshot.status}
    if issues:
        facts["snapshot_invalid"] = {"issues": issues}
    elif snapshot.status == "open":
        facts["snapshot_valid"] = {"value": True}
        assert snapshot.dock_capacity is not None
        assert snapshot.unavailable_dock_count is not None
        assert snapshot.bikes_at_0700 is not None
        assert snapshot.reserve_dock_count is not None
        remaining = (
            snapshot.dock_capacity
            - snapshot.unavailable_dock_count
            - snapshot.bikes_at_0700
            - snapshot.reserve_dock_count
        )
        if remaining > 0:
            facts["space_after_reserve"] = {"remaining": remaining}
        else:
            facts["no_space_after_reserve"] = {"remaining": remaining}
    return facts


def _normalize_status(value: Any) -> StationStatus:
    raw = str(value or "unknown").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "active": "open",
        "online": "open",
        "offline": "closed",
        "disabled": "closed",
        "temp_closed": "temporarily_closed",
        "temporary_closed": "temporarily_closed",
        "maintenance": "temporarily_closed",
    }
    raw = aliases.get(raw, raw)
    if raw not in {"open", "temporarily_closed", "closed", "unknown"}:
        return "unknown"
    return raw  # type: ignore[return-value]


def _normalize_source(value: Any) -> SnapshotSource:
    raw = str(value or "simulated").strip().lower()
    return "observed" if raw == "observed" else "simulated"


def _required_string(row: Mapping[str, Any], names: Sequence[str], label: str) -> str:
    for name in names:
        value = row.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    raise ValueError(f"Missing required string field: {label}")


def _optional_int(
    row: Mapping[str, Any],
    names: Sequence[str],
    default: int | None = None,
) -> int | None:
    for name in names:
        if name in row:
            value = row[name]
            if value is None or value == "":
                return None
            if type(value) is int:
                return value
            # JSON may encode integer values as strings; decimals are rejected.
            if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
                return int(value)
            return value  # type: ignore[return-value]
    return default


def _optional_float(row: Mapping[str, Any], names: Sequence[str]) -> float | None:
    for name in names:
        if name in row:
            value = row[name]
            if value is None or value == "":
                return None
            try:
                return float(value)
            except (TypeError, ValueError):
                raise ValueError(f"Invalid coordinate in {name}: {value!r}") from None
    return None


def _snapshot_key(snapshot: MorningSnapshot) -> str:
    return _snapshot_key_for_ids(snapshot.station_id, snapshot.service_date)


def _snapshot_key_for_ids(station_id: str, service_date: str) -> str:
    return f"snapshot::{station_id}::{service_date}"


def _json_default(value: Any) -> Any:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Infer bike-share station delivery limits.")
    parser.add_argument("--input", type=Path, help="JSON file containing stations and snapshots")
    parser.add_argument("--service-date", help="Evaluate one date if input includes multiple dates")
    parser.add_argument("--details", action="store_true", help="Print inference traces and KB facts")
    args = parser.parse_args(argv)

    if args.input:
        stations, snapshots = load_project_input(args.input)
    else:
        stations, snapshots = demo_input()

    limits, details, kb = process_project_input(stations, snapshots, args.service_date)
    print(json.dumps(limits, indent=2, ensure_ascii=False, default=_json_default))
    if args.details:
        print("\nKnowledge-base schema and fact summary:")
        print(json.dumps(kb.schema_summary(), indent=2, ensure_ascii=False))
        print("\nInference details:")
        print(json.dumps(details, indent=2, ensure_ascii=False, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
