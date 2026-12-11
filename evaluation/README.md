# September evaluation and presentation notes

## Run the comparison

From the repository root, use Python 3.11+ with the evaluation dependencies. This feature branch includes the two resource planners from the team's `resource-planning` branch.

```sh
python -m pip install -r evaluation/requirements.txt
python -m bikeshare.evaluation
python -m unittest discover -s tests -p 'test_evaluation.py'
```

The command runs offline once dependencies are installed. It writes the daily scores, all station allocations, summary table, closure comparison and two presentation figures into `outputs/member5/`. To regenerate the inputs, run the [forecast notebook](../forecasting/bayesian_network.ipynb) on the three project archives, then run `python -m bikeshare.evaluation --inputs outputs/member1`. The two small files in `evaluation/inputs/` are exact copies of the notebook's `bayesian_cpt.csv` and `evaluation_daily.csv`.

## Methods and scope

The July–August morning event counts from the project's JC-series Citi Bike archives determined the 20 stations. The fitted weekday and weekend risk curves use July–August data. The selected set includes 11 Jersey City stations and 9 Hoboken stations, consistent with the project's forecast notebook. All 30 September mornings enter the evaluation, giving 600 station-days per strategy and budget.

At the start of each morning we assume five bikes per station. The default scenario has all 20 stations open, with space for up to ten delivered bikes each after the two-dock reserve. Inventories, available spaces and the demonstration closure are scenario inputs. The same limits, forecast, inventory and budget apply across methods. There is no carryover between mornings.

The equal baseline cycles through station IDs in sorted order, delivering one bike per eligible station each round until capacity or budget runs out. Greedy and DP use the team's planning functions. The shared pipeline checks each station's allocation and total deliveries. Our primary score counts one shortage station-day whenever the morning's peak cumulative departures minus arrivals exceeds opening inventory plus delivery. The peak uses local event times from 07:00 inclusive to 10:00 exclusive, netting simultaneous events. Reaching zero inventory alone does not trigger the score. The secondary score sums the model's forecast shortage probabilities for a plan. Only the scorer receives September trip outcomes.

## Results for the report

The committed tables and figures are in [`results/`](results/).

| Spare bikes per morning | Equal | Greedy | DP |
|---:|---:|---:|---:|
| 0 | 142 | 142 | 142 |
| 20 | 130 | 109 | 110 |
| 40 | 110 | 87 | 83 |

Values are simulated shortage station-days out of 600. Lower is better. With no spare bikes, all three plans produce the same 142 shortages. With 20 spare bikes, greedy records one fewer shortage station-day than DP, even though DP achieves the lowest forecast cost. With 40 bikes, DP records 83 shortages versus 110 under equal allocation, a reduction of 27 station-days (24.5% relative to equal at the same budget). Historical trips record completed rides. The score measures whether those recorded trips could be supported under the assumed inventory. It cannot measure customers who left without riding. The size of the improvement applies to this held-out month and inventory scenario.

![September shortage comparison](results/september.png)

## Live or recorded demonstration (about 90 seconds)

1. **0–20 seconds, introduce the decision.** “Each morning before seven, we choose where to send a limited number of bikes. For a fair comparison, all three methods see the same stations, inventory and budget. We score each plan against trips from a month held out of training.”
2. **20–50 seconds, show the comparison.** Run `python -m bikeshare.evaluation` and open `outputs/member5/september.png`. “At zero bikes the three strategies tie. At 20, greedy and DP finish only one station-day apart. At 40, DP reduces simulated shortages from 110 to 83 compared with equal allocation. DP optimizes forecast risk, so another strategy can still do better on a particular month's recorded trips.”
3. **50–80 seconds, show the operational change.** Open `outputs/member5/closure.png`. “On September 16, with 20 spare bikes, the original DP plan sends 10 to JC013. We simulate its closure before dispatch and rerun the planner. HB202 gains two bikes, HB305 gains four, and HB502 gains four. We still send 20 bikes, with zero going to JC013.” The chart displays the stations whose deliveries change. The full 20-station comparison is in [`results/closure.csv`](results/closure.csv). The demo changes delivery eligibility only and makes no estimate of rerouted rider demand.
4. **80–90 seconds, close.** “These results come from a replay of completed trips with assumed morning inventories. The team can rerun exactly this evaluation with new station limits.”

![Delivery plan before and after closure](results/closure.png)

## Integration handoff

Member 1 supplies the trained conditional probability table and held-out daily peak deficits. Member 3 supplies both algorithms. Member 4 can call `equal_allocation(request)` using the shared `PlanningInput` interface and `replay_score(peaks, allocation, initial_bikes)` once per date. The baseline, scorer and fixture tests can be developed independently of those modules.

Generate and use the 30-day station limits from Part 2:

```sh
python -m bikeshare.export_station_limits
python -m bikeshare.evaluation --limits outputs/september_station_limits.json --output outputs/september_with_station_rules
```

The exporter gets the 20 station IDs from the trained CPT. By default it supplies a simulated 06:55 local snapshot for each station and date: open, 17 docks, zero unavailable docks, five bikes, and a two-dock reserve. The rules derive ten delivery spaces and an explanation from those facts. The resulting JSON has one entry per September date, with a `max_delivery` and `reason` for each station. This scenario matches the published comparison and keeps its result files in a separate directory.

To test different constraints, pass `--snapshots path/to/snapshots.json` to the exporter. Use the station-rules input schema with a `stations` array and a `snapshots` array. Supply exactly one snapshot per training station per day, with five opening bikes and a local timestamp no later than 07:00, because the replay uses a fixed opening inventory and starts at 07:00. Use the same `--inputs` directory for the exporter and evaluation if you regenerate the forecast files. The evaluation's separate closure demo defaults to the station with the largest planned delivery on September 16. Use `--close-station JC013` to select a station explicitly.
