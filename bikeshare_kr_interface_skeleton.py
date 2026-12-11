"""Interface scaffold for the bike-share station KR component.

This file defines the boundary between station facts, a pre-7:00 a.m.
snapshot, and the refill-limit result consumed by the planner. The project
owner should implement the inference function by adapting the reasoning
structure from their prior KR assignment.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, time
from typing import Literal, Mapping, Sequence, TypedDict

StationStatus = Literal["open", "temporarily_closed", "closed", "unknown"]
SnapshotSource = Literal["observed", "simulated"]


@dataclass(frozen=True)
class StationFacts:
    """Relatively stable facts identifying one selected station."""

    station_id: str
    station_name: str
    latitude: float | None
    longitude: float | None


@dataclass(frozen=True)
class MorningSnapshot:
    """Operational facts available before the daily rebalancing decision."""

    station_id: str
    snapshot_date: date
    snapshot_time: time
    status: StationStatus
    dock_capacity: int | None
    unavailable_dock_count: int | None
    bikes_at_0700: int | None
    reserve_dock_count: int = 2
    source: SnapshotSource = "simulated"


@dataclass(frozen=True)
class RefillDecision:
    """KR hand-off consumed by the resource planner."""

    station_id: str
    eligible_for_refill: bool
    max_delivery: int
    reason_code: str
    reason: str
    supporting_facts: tuple[str, ...]
    quality_issues: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-friendly representation for module integration."""
        data = asdict(self)
        data["supporting_facts"] = list(self.supporting_facts)
        data["quality_issues"] = list(self.quality_issues)
        return data


class StationLimit(TypedDict):
    """Exact station-rule value expected by the shared pipeline README."""

    max_delivery: int
    reason: str


def infer_refill_limit(snapshot: MorningSnapshot) -> RefillDecision:
    """Infer the station's refill limit and retain an explanation.

    Student implementation point:
    - Adapt the existing shared-rule / forward-chaining pattern from the
      earlier KR notebook.
    - Apply the team's approved status, data-quality, and dock-reserve rules.
    - Return the numeric limit plus a reason and the supporting input facts.
    - Keep the ontology reasoner for class inference/consistency checking;
      implement the integer arithmetic in project-owned Python logic.

    The group-project instructions prohibit generating the component's core
    inference wholesale with AI, so the rule application belongs to the
    student-owned adaptation of the original KR implementation.
    """
    raise NotImplementedError(
        "Implement the station rules by adapting the prior KR assignment."
    )


def planner_payload(
    decisions: Sequence[RefillDecision],
) -> dict[str, StationLimit]:
    """Serialize station limits using the shared repo's data contract."""
    return {
        decision.station_id: {
            "max_delivery": decision.max_delivery,
            "reason": decision.reason,
        }
        for decision in decisions
    }


def index_station_facts(
    stations: Sequence[StationFacts],
) -> Mapping[str, StationFacts]:
    """Index station entities by stable station ID and reject duplicates."""
    indexed: dict[str, StationFacts] = {}
    for station in stations:
        if station.station_id in indexed:
            raise ValueError(f"Duplicate station_id: {station.station_id}")
        indexed[station.station_id] = station
    return indexed
