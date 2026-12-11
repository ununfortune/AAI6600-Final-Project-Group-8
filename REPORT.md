# AAI 6600 Group 8 — Bike-share restocking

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

Explain how the forecast and station-rule outputs enter the planner, how the pipeline validates the handoffs, and how to reproduce the 30-day run. Include the three-station fixture and the tests that verify the modules work together. [Integration code](bikeshare/) · [Run instructions](README.md#september-evaluation-and-live-demo)

## Part 5 — Evaluation and demo

Describe the September replay, the even-allocation baseline, and the shortage metric. Compare results at 0, 20, and 40 spare bikes per morning, and explain the response to the simulated station closure. [Evaluation methods](evaluation/README.md) · [Results and charts](evaluation/results/)

## Limitations and conclusion

Explain what can be inferred from the completed trip records and how simulated inventories, dock capacity, and station status affect the results. Summarize the strongest finding and the main remaining limitation.

## Contributions

List each member's name, owned component, and contributions to the shared report and demo.

## References

- [Citi Bike system data](https://citibikenyc.com/system-data)
