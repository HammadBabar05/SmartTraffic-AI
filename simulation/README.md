# Simulation (SUMO)

Everything needed to reproduce the traffic simulation used by all controllers.
Run all commands from the repository root.

## 1. Network

An N x N grid of signalised intersections with external entry and exit roads,
2 lanes per road, 200 m between intersections and 200 m entry/exit roads.
Traffic signals exist **only at the inner intersections** (A0, A1, B0, B1 for
the 2x2 grid). The boundary nodes are plain priority junctions.

```powershell
python simulation\make_network.py --grid 2     # -> simulation\network\grid.net.xml
python simulation\make_network.py --grid 3     # -> simulation\network\grid3.net.xml
```

The script calls `netgenerate`, then checks with sumolib that the set of
traffic lights equals the set of inner intersections and that every road has
2 lanes.

Signal program (SUMO default, used by the Fixed-Time baseline), identical at
every intersection:

| Phase | Meaning | Duration |
|---|---|---|
| 0 | North-South green | 42 s |
| 1 | North-South yellow | 3 s |
| 2 | East-West green | 42 s |
| 3 | East-West yellow | 3 s |

Cycle length: 90 s. Edge ids are the same as in the first version of the
network, so existing route files remain valid.

## 2. Traffic scenarios

Generated with `randomTrips.py` (SUMO tools). All use `--seed 42`, begin at
0 s, end at 3600 s, and `--fringe-factor 10` so that trips start and end on the
network boundary.

| Scenario | `-p` (s between vehicles) | Vehicles | Purpose |
|---|---|---|---|
| low | 5 | 720 | light traffic |
| normal | 3 | 1200 | normal traffic |
| high | 1.5 | 2400 | heavy traffic |
| peak | 0.75 | 4800 | stress test (Fixed-Time starts to struggle) |

```powershell
mkdir simulation\routes

python "$env:SUMO_HOME\tools\randomTrips.py" -n simulation\network\grid.net.xml -o simulation\routes\low.trips.xml    -r simulation\routes\low.rou.xml    -b 0 -e 3600 -p 5    --seed 42 --fringe-factor 10
python "$env:SUMO_HOME\tools\randomTrips.py" -n simulation\network\grid.net.xml -o simulation\routes\normal.trips.xml -r simulation\routes\normal.rou.xml -b 0 -e 3600 -p 3    --seed 42 --fringe-factor 10
python "$env:SUMO_HOME\tools\randomTrips.py" -n simulation\network\grid.net.xml -o simulation\routes\high.trips.xml   -r simulation\routes\high.rou.xml   -b 0 -e 3600 -p 1.5  --seed 42 --fringe-factor 10
python "$env:SUMO_HOME\tools\randomTrips.py" -n simulation\network\grid.net.xml -o simulation\routes\peak.trips.xml   -r simulation\routes\peak.rou.xml   -b 0 -e 3600 -p 0.75 --seed 42 --fringe-factor 10
```

Verification: in every Fixed-Time run all generated vehicles reached their
destination (`vehicles_total` equals the expected count) and there were 0
teleports.

## 3. Running a controller

```powershell
python evaluation\run_fixedtime.py   --scenario normal
python evaluation\run_maxpressure.py --scenario peak
```

Options: `--scenario low|normal|high|peak`, `--seed N`, `--gui`.

Each run writes:

| File | Content |
|---|---|
| `results/run_summary.csv` | one row per run (appended) |
| `results/traffic_data_<controller>_<scenario>.csv` | time-series, sampled every 10 s |
| `results/raw/<controller>_<scenario>.tripinfo.xml` | SUMO trip info (not committed) |

### run_summary.csv columns

`controller, scenario, seed, vehicles_total, throughput_3600s, avg_travel_time_s, avg_waiting_time_s, avg_queue_per_step, teleports, sim_end_time_s`

- `avg_travel_time_s`, `avg_waiting_time_s`: mean over all finished trips (SUMO tripinfo).
- `throughput_3600s`: vehicles that reached their destination within the first 3600 s.
- `avg_queue_per_step`: halting vehicles summed over all incoming lanes of the 4 intersections, averaged over every simulation step (a network total, not a per-lane average).
- `teleports`: vehicles SUMO had to teleport because they were stuck (should be 0).

### traffic_data_*.csv (shared schema)

`time,intersection_id,approach,vehicle_count,queue,avg_speed,waiting_time`

| Column | Meaning |
|---|---|
| time | simulation time in seconds |
| intersection_id | A0, A1, B0 or B1 |
| approach | incoming lane id, e.g. `A1A0_0` |
| vehicle_count | vehicles on the lane |
| queue | halting vehicles (speed < 0.1 m/s) |
| avg_speed | mean speed in m/s; **an empty lane reports the lane speed limit (13.89 m/s)**, so check `vehicle_count` before using it |
| waiting_time | SUMO lane waiting time: sum of the current waiting times of all vehicles on the lane (s) |

32 rows per sample (4 intersections x 8 incoming lanes).

## 4. Baseline results (seed 42)

| Controller | Scenario | Avg travel (s) | Avg waiting (s) | Avg queue | Throughput |
|---|---|---|---|---|---|
| Fixed-Time | low | 76.52 | 23.13 | 4.45 | 704 |
| Fixed-Time | normal | 76.86 | 22.48 | 7.17 | 1171 |
| Fixed-Time | high | 81.50 | 24.44 | 15.34 | 2355 |
| Fixed-Time | peak | 101.18 | 34.57 | 41.95 | 4657 |
| MaxPressure | peak | 80.64 | 17.88 | 21.65 | 4690 |

These are single-seed results and should be treated as preliminary until
repeated over several seeds.