# Group 8 · Bike-share restocking

Before the 7–10 a.m. rush, decide how many spare bikes to deliver to each station.
The forecast estimates shortage risk, station rules set delivery limits, and the planner allocates the available bikes.

## Final report

Read the [final project report (PDF)](City_Bike_Final_Report.pdf) in the root of the repository on the `main` branch.
The [earlier Markdown draft](archive/REPORT.md) is available in the archive.

## Project layout

| Part | Folder | What you will find |
|---|---|---|
| 1. Data and Bayesian forecasting | [`forecasting/`](forecasting/) | Data preparation, the forecast notebook, and model-validation notes |
| 2. Knowledge representation | [`knowledge_representation/`](knowledge_representation/) | Station facts, inference rules, and the design notes |
| 3. Resource planning | [`resource_planning/`](resource_planning/) | Greedy and exact dynamic programming algorithms with planner checks |
| 4. System integration | [`bikeshare/`](bikeshare/) | Shared pipeline, data downloader, planner adapter, and station-limits export |
| 5. Evaluation and demo | [`evaluation/`](evaluation/) | Replay inputs, published results, charts, and presentation notes. Run the replay with [`bikeshare.evaluation`](bikeshare/evaluation.py). |

The [three-station fixture](fixtures/three_stations.json) and [integration tests](tests/) are shared across parts. Local downloads go to `data/raw/`, and generated run outputs go to `outputs/`.

## Run the integration example

From the repository root with Python 3.10 or later:

```sh
python -m bikeshare.demo
```

The example uses fixture risks and delivery limits for three fictional stations. It runs the exact planner and checks that it delivers two bikes to station A, zero to B, and zero to closed station C. The inputs and expected output are in `fixtures/three_stations.json`.

Run either planner on a JSON request with these commands:

```sh
python -m bikeshare.planning fixtures/three_stations.json --strategy exact
python -m bikeshare.planning fixtures/three_stations.json --strategy greedy
```

For a real service date, supply a file with `service_date` (YYYY-MM-DD), `bike_budget`, `risks`, and `limits` from the forecast and station rules. The command outputs the date, budget, strategy, and per-station allocation as JSON.

## Shared inputs and outputs

Use the same string station IDs across all modules. Create one set of inputs per service date in local New Jersey time.

| Owner | Hands off | Format |
|---|---|---|
| Forecast | Shortage probabilities after each delivery quantity | `dict[str, list[float]]`. Index 0 means no delivery, index 1 means one bike, and so on. Each list must cover every allowed quantity for that station. |
| Station rules | Delivery limit and explanation | `dict[str, dict]`. Each station has an integer `max_delivery` and a text `reason`. A closed station has a limit of zero. |
| Planner | Proposed allocation | Accepts a `PlanningInput` with `service_date`, `bike_budget`, `risks`, and `limits`. Returns `dict[str, int]` with a quantity for each station. |
| Evaluation | Compares planner allocations with the baseline | Receive the allocation and its service date. Use the held-out trip replay to count simulated shortages. |

Call `bikeshare.planning.allocate(request, strategy="exact")` from Python, or pass `strategy="greedy"`. Both algorithms use `bikeshare.pipeline.run_pipeline` to validate station IDs, required probabilities, station limits, and the total budget.

## Dataset

Use the July, August, and September 2024 Jersey City and Hoboken trip archives. Use July–August to select 20 stations and fit the model. Use September for the held-out replay. Keep local raw files under `data/raw/`.

From the repository root, download the three archives and extract their CSVs:

```sh
python -m bikeshare.download_data
```

The script verifies each official ZIP against its SHA-256 hash and extracts the matching trip CSV. The three CSVs and their ZIPs are available under `data/raw/`. Rerunning the script reuses verified files. Git ignores that directory.

| Archive | Use |
|---|---|
| [July 2024](https://s3.amazonaws.com/tripdata/JC-202407-citibike-tripdata.csv.zip) | Training |
| [August 2024](https://s3.amazonaws.com/tripdata/JC-202408-citibike-tripdata.csv.zip) | Training |
| [September 2024](https://s3.amazonaws.com/tripdata/JC-202409-citibike-tripdata.csv.zip) | Held-out evaluation |

## Start in parallel

Each module owner can develop against the three-station fixture. The allocation command already runs both planners. The evaluation owner can call it with fixture inputs, then use the real forecast and station-rule outputs for the September replay.

## Pull requests

When opening a pull request for your module, include both of the following in the description:

- One command a teammate can run from the repository root to reproduce your result.
- One example of the output that command produces. Use the three-station fixture when it fits your module.

The integration owner uses these to verify the module's output before connecting it to the pipeline.

## September evaluation and live demo

Install the evaluation dependencies, export the September station limits, and run the full replay from the repository root.

```sh
python -m pip install -r evaluation/requirements.txt
python -m bikeshare.export_station_limits
python -m bikeshare.evaluation --limits outputs/september_station_limits.json --output outputs/september_with_station_rules
```

The export applies the knowledge base to 600 simulated station snapshots. The replay combines those limits with the trained forecast and compares all three allocation methods. See the [evaluation setup and presentation notes](evaluation/README.md).
