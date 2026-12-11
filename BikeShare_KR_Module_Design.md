# Bike-Share Rebalancing: Knowledge Representation Module

## 1. Module purpose

The Knowledge Representation (KR) component determines whether a selected station can receive bikes and returns its maximum refill limit with an explanation. The Bayesian Network estimates morning shortage risk; the KR component enforces station and dock constraints; the resource planner must keep each allocation at or below the KR limit.

The KR module does not estimate demand. Its hand-off follows the shared repository README:

`station snapshot → station limits → bikeshare.pipeline.run_pipeline → resource planner`

The station-rules result must be a `dict[str, dict]`; each station entry contains an integer `max_delivery` and a text `reason`.

## 2. Reuse of the earlier KR assignment

The prior respiratory-encounter project already provides a useful implementation pattern:

- Owlready2 ontology with class hierarchies and typed object/data properties
- A shared rule table
- Project-written forward and backward chaining with proof traces
- HermiT classification and consistency checking
- Eight competency questions and synthetic cases
- Separate source facts, inferred conclusions, and expected outcomes

For the bike-share project, retain the reusable ontology, trace, query, and validation structure. Replace respiratory entities and clinical predicates with station entities, morning snapshots, dock constraints, and refill decisions. Keep the numerical capacity calculation in project-owned Python logic; the ontology reasoner is suitable for classifying entities and checking consistency, not for doing arithmetic over dock counts.

## 3. Proposed representation

### Classes

| Class | Meaning |
|---|---|
| `Station` | One of the 20 stations selected using July–August 2024 trip counts |
| `StationMetadata` | Station ID, name, location, and capacity metadata |
| `MorningSnapshot` | One station's operational state immediately before the 7:00 a.m. decision |
| `StationStatus` | Status category: open, temporarily closed, closed, or unknown |
| `RefillDecision` | Eligibility, maximum refill, reason code, and supporting facts |
| `DataQualityIssue` | Missing or inconsistent snapshot values that prevent safe allocation |

### Typed relations

The schema should declare at least ten typed properties. The following set provides more than the assignment minimum.

| Property | Type | Domain → range / value |
|---|---|---|
| `hasMetadata` | Object | `Station` → `StationMetadata` |
| `hasMorningSnapshot` | Object | `Station` → `MorningSnapshot` |
| `snapshotForStation` | Object | `MorningSnapshot` → `Station` |
| `hasStatus` | Object | `MorningSnapshot` → `StationStatus` |
| `hasRefillDecision` | Object | `Station` → `RefillDecision` |
| `supportedByFact` | Object | `RefillDecision` → source fact or snapshot |
| `hasQualityIssue` | Object | `MorningSnapshot` → `DataQualityIssue` |
| `stationId` | Data | `StationMetadata` → string |
| `stationName` | Data | `StationMetadata` → string |
| `latitude` | Data | `StationMetadata` → decimal |
| `longitude` | Data | `StationMetadata` → decimal |
| `dockCapacity` | Data | `StationMetadata` → non-negative integer |
| `unavailableDockCount` | Data | `MorningSnapshot` → non-negative integer |
| `bikesAt0700` | Data | `MorningSnapshot` → non-negative integer |
| `reserveDockCount` | Data | `MorningSnapshot` → non-negative integer; default 2 |
| `snapshotDate` | Data | `MorningSnapshot` → date |
| `snapshotTime` | Data | `MorningSnapshot` → time |
| `snapshotSource` | Data | `MorningSnapshot` → `observed` or `simulated` |
| `maxDelivery` | Data | `RefillDecision` → non-negative integer |
| `eligibleForRefill` | Data | `RefillDecision` → Boolean |
| `reasonCode` | Data | `RefillDecision` → string |

### Fact count

The trip files provide station IDs, names, and coordinates. Representing each of the 20 selected stations as an individual and recording its ID, name, latitude, and longitude yields at least 80 station facts, above the 30-fact/entity minimum. Keep the July–August station selection fixed when processing September. The uploaded repository README describes the archives as Jersey City and Hoboken data, while the original project statement says Jersey City. If the scope remains Jersey City only, filter Hoboken stations before ranking and freeze the same Jersey City top 20 for September.

Capacity, 7:00 a.m. bike inventory, temporary closure, and unusable docks are not historical facts in the trip records. If no historical station snapshot is added, these values must be supplied as clearly marked simulated scenario inputs; do not describe them as observed September 2024 operations.

## 4. Rule policy

These are the user-proposed operating rules and data-integrity safeguards. The first two are the core refill policy; the safeguards make missing or inconsistent inputs visible.

- **R1 — Closed station:** a closed or temporarily closed station receives a refill limit of 0 and a closure reason code.
- **R2 — Open station capacity:** for a valid open-station snapshot, calculate the limit after subtracting unavailable docks, bikes already present, and the two docks reserved for returning users:

  `max_delivery = max(0, dock_capacity - unavailable_dock_count - bikes_at_0700 - reserve_dock_count)`

- **R3 — Unknown status:** do not allocate to a station whose status is unknown; return limit 0 with a review-required reason.
- **R4 — Missing or invalid capacity inputs:** if required values are missing, non-integers, or negative, return a data-quality issue and do not allocate.
- **R5 — Inconsistent inventory:** if `unavailable_dock_count > dock_capacity`, or `bikes_at_0700 > dock_capacity - unavailable_dock_count`, flag the snapshot as inconsistent and do not allocate.
- **R6 — Planner bound:** any downstream allocation must satisfy `0 ≤ allocation ≤ max_delivery` for that station.

R1–R6 express the current proposal. If the team decides that only open/closed station status should be represented as executable rules, the typed relation count above still meets the rubric's “10 rules or typed relations” threshold. Confirm the data-validation defaults with the team before describing them as operator policy.

## 5. Planner hand-off contract

### Input snapshot

```json
{
  "station_id": "JC001",
  "snapshot_date": "2024-09-04",
  "snapshot_time": "06:55",
  "status": "open",
  "dock_capacity": 12,
  "unavailable_dock_count": 1,
  "bikes_at_0700": 5,
  "reserve_dock_count": 2,
  "snapshot_source": "simulated"
}
```

### KR output

The shared README expects the station ID as the dictionary key and `max_delivery` plus `reason` in each value:

```json
{
  "JC001": {
    "max_delivery": 4,
    "reason": "12 total docks - 1 unavailable - 5 bikes present - 2 reserved = 4 refill spaces."
  }
}
```

The planner consumes this map as `limits` inside `PlanningInput`; the pipeline also checks that station IDs and limits align with the forecast and bike budget. The knowledge module may retain richer evidence and reason codes internally, then serialize only the agreed two fields at the hand-off.

## 6. Competency questions

Adapt the existing eight-query pattern to questions such as:

1. Which station entities are in the selected 20-station set?
2. What metadata is recorded for a given station ID?
3. Which stations are open, closed, temporarily closed, or unknown in this snapshot?
4. What is the `max_delivery` for a specified station and date?
5. Why is a station's refill limit zero?
6. Which input facts support a positive refill limit?
7. Which snapshots have missing or inconsistent capacity data?
8. After a temporary closure, which stations remain eligible and what limits are passed to the planner?

Every answer should be derived from loaded facts or rules and should expose the relevant evidence, not be hard-coded as an expected answer.

## 7. Simulated scenarios for the module hand-off

| Scenario | Inputs | Expected KR result |
|---|---|---|
| Open, spare capacity | Capacity 12; unavailable 1; bikes 5; reserve 2 | Eligible; limit 4 |
| Temporarily closed | Any capacity and inventory; status temporarily closed | Not eligible; limit 0; closure reason |
| Open, no space beyond reserve | Capacity 4; unavailable 1; bikes 1; reserve 2 | Eligible station, limit 0; reserve-space reason |
| Unknown status | Status unknown | Not eligible; limit 0; review-required reason |
| Invalid snapshot | Capacity 8; unavailable 1; bikes 8 | Data-quality issue; not eligible |
| Closure demonstration | Change an otherwise open station to temporarily closed | Its limit becomes 0; the planner must recompute allocations under the remaining stations' limits |

These are module-level scenarios, not results from historical station inventory. The exact automated tests and their outputs should be recorded after the implementation is integrated.

## 8. “From assignment to system” report entry

| Original KR assignment | Change for the bike-share system | Why the change is needed |
|---|---|---|
| Represented synthetic respiratory encounters, findings, test evidence, and assessment needs in an Owlready2 ontology | Represent the 20 selected stations, station metadata, morning snapshots, dock constraints, and refill decisions | The new decision concerns station eligibility and refill limits rather than assessment categories |
| Used seven forward-chaining rules and backward explanations over encounter facts | Reuse the rule-table and trace pattern for station constraints; attach each limit to its supporting snapshot facts | The resource planner needs a numeric bound and a reason it can inspect |
| Used HermiT to classify encounters and check ontology consistency | Use ontology reasoning for station/status categories and structural consistency; use project-written Python for integer dock arithmetic | Numeric subtraction and clamping are operational calculations, while ontology axioms represent types and relationships |
| Tested ten synthetic cases and eight competency questions | Test open, closed, near-capacity, unknown-status, invalid-snapshot, and closure-replanning scenarios; query the station KB | These cases demonstrate that KR outputs change the downstream allocation decision |

## 9. Report-ready component description

> The knowledge representation component models the selected Jersey City stations, their metadata, a pre-decision morning snapshot, and the resulting refill decision. It extends the team's earlier Owlready2 project by reusing its ontology-oriented data model, shared rule representation, traceable inference pattern, competency-query approach, and consistency checks. The station rules prevent replenishment at closed or unknown-status stations and reserve two usable docks for incoming return trips. For an open station with valid inputs, the refill limit is computed from total capacity after accounting for unavailable docks, bikes already present, and the return reserve. Each result includes the station ID, eligibility, maximum refill, reason code, and supporting facts so the resource planner can enforce the limit and explain its recommendation. Where historical inventory snapshots are unavailable, operational state and capacity values are treated as simulated scenario inputs rather than measurements from the trip-history files.

Replace this planned description with the actual implementation details after the team settles the status source, capacity source, and validation behavior.

## 10. Provenance and limitations

Citi Bike's System Data page describes historical trip records with trip timestamps and start/end station IDs, names, and coordinates, and lists real-time GBFS data separately. The trip histories alone therefore do not provide a historical 7:00 a.m. inventory, station status, dock capacity, or dock-failure snapshot. Source: https://citibikenyc.com/system-data (accessed December 2026).

The shared README says to run `python -m bikeshare.download_data` from the repository root. It downloads and verifies the July–September archives, extracts the CSVs to `data/raw/`, and Git ignores that directory. Teammates can reproduce the raw inputs with the same command; the large raw archives do not need to be committed to the repository.

The system's operational recommendations are conditional on the station snapshot supplied to the KR module. If that snapshot is simulated, the September evaluation can compare demand-risk estimates and planning behavior under the stated scenario, but it cannot claim to reconstruct actual September 2024 dock inventory or real station closures.

## 11. Implementation checklist

- [ ] Preserve the earlier project’s source code and document which classes, property patterns, chaining logic, queries, and validation patterns were adapted.
- [ ] Select and freeze the 20 stations using combined start- and end-station counts from July–August 2024 only.
- [ ] Keep station IDs as stable keys; do not join on station name alone.
- [ ] Mark every capacity/status/inventory value as observed or simulated and retain its date/source.
- [ ] Return a decision object for every selected station, including explicit zero-limit and data-quality cases.
- [ ] Pass the KR `max_delivery` limit and `reason` to the pipeline in the repository's expected dictionary format.
- [ ] Add at least one automated test for the KR-to-planner hand-off and one for the temporary-closure scenario.
- [ ] Record actual query outputs, test results, and implementation limitations in the final report.
- [ ] Include the required AI-use statement and describe which parts were adapted and implemented by the student.
