# AAI 6600 Group 8 — Bike-share restocking

**Course** — AAI6600 Applied Artificial Intelligence

**Instructor** — Richard J Munthali

**Due date** — December 15, 2026

**Group members**

- Jiayi Chen
- Peicheng Song
- Yaxuan Sun
- Chia Chen Wu
- Haonan Zhang

---

> Shared report draft. Edit your assigned section and link to the evidence you used. Replace the drafting prompts before submission.

## Abstract

Summarize the restocking decision, the integrated approach, and the main September finding after all five sections are complete.

## Problem and scope

We allocate a limited pool of spare bikes to selected Jersey City and Hoboken stations before the 7–10 a.m. rush. The system aims to reduce simulated shortage station-days while respecting the daily bike budget and each station's delivery limit.

## Part 1 — Data and Bayesian forecasting

Describe the July–August training period, station selection, the Bayesian network, and its held-out September forecast validation. Define the predicted shortage event and explain how the forecast changes with each possible delivery quantity. [Forecast notebook](forecasting/bayesian_network.ipynb)

## Part 2 — Knowledge representation

Describe the station facts, production rules, and explanations. Include one open-station example and one closure or invalid-snapshot example. Explain which snapshot fields are simulated and how the rules produce limits for the planner. [Station rules](knowledge_representation/)

## Part 3 — Resource planning

State the optimization objective and constraints. Explain how the greedy and exact dynamic programming approaches choose allocations, where their results can differ, and how you verified feasibility. [Planner code and checks](resource_planning/)

## Part 4 — System integration

System integration connects the forecast, station rules, and allocation algorithms through a shared `PlanningInput` contract. Each request carries a service date, a bike budget, a shortage-risk curve for each station, and the station rules’ delivery limits and reasons. A risk curve is indexed by delivery quantity, so entry 0 is the probability of shortage if the station receives no bikes. The planner adapter converts the request into the station records used by the greedy and dynamic programming implementations. Both return the number of bikes to deliver to each station. The pipeline checks that the station IDs match, that the forecast covers every permitted delivery quantity, and that the returned allocation stays within each station’s limit and the total budget. [Shared contract and validation](bikeshare/pipeline.py) · [Planner adapter](bikeshare/planning.py)

For the September replay, the exporter takes the 20 station IDs from the July–August forecast and applies the knowledge base to one simulated 06:55 local snapshot for each station on each of the 30 dates. It writes 600 rule decisions, including a delivery cap and its explanation for each station-day. The evaluation uses those caps and the fitted forecast to generate plans at budgets of 0, 20, and 40 bikes. The held-out September trip outcomes enter only when the plans are scored. All three methods receive the same budget and station limits on a given date. [Station-limits exporter](bikeshare/export_station_limits.py) · [Evaluation code](bikeshare/evaluation.py)

The three-station fixture checks a two-bike request. The exact planner sends both bikes to station A and zero to the closed station C. Integration tests also check that the pipeline rejects incomplete risk curves and that a temporary closure produces a zero delivery limit throughout the replay. All eight tests passed, and the run with exported station limits reproduced the published comparison. [Three-station fixture](fixtures/three_stations.json) · [Integration tests](tests/) · [Published results](evaluation/results/)

To reproduce the full run from the repository root, install the evaluation dependencies and run the exporter before the replay.

```sh
python -m pip install -r evaluation/requirements.txt
python -m bikeshare.export_station_limits
python -m bikeshare.evaluation --limits outputs/september_station_limits.json --output outputs/september_with_station_rules
```

## Part 5 — Evaluation and demo

Describe the September replay, the even-allocation baseline, and the shortage metric. Compare results at 0, 20, and 40 spare bikes per morning, and explain the response to the simulated station closure. [Evaluation methods](evaluation/README.md) · [Results and charts](evaluation/results/)

## Limitations and conclusion

Explain what can be inferred from the completed trip records and how simulated inventories, dock capacity, and station status affect the results. Summarize the strongest finding and the main remaining limitation.

## Contributions

List each member's name, owned component, and contributions to the shared report and demo.

## References

- [Citi Bike system data](https://citibikenyc.com/system-data)
