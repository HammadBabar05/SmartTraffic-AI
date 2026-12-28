# Results

Project: Intelligent Traffic Congestion Prediction and Signal Optimization.
Only measured results are reported here. Sections marked "Not yet measured"
are filled in when the corresponding experiments are finished. Nothing in this
file is assumed in advance. Method and metric definitions are in
docs/METHODOLOGY.md, data details in docs/DATA.md.

Source of all tables below: results/run_summary.csv (2x2 grid). In the change
column, a positive value means MaxPressure is better than Fixed-Time (lower
waiting time, travel time and queue; higher throughput).

## 1. Baselines on validation seeds 21-25

Fixed-Time and MaxPressure, 7 scenarios x 5 seeds x 2 controllers = 70 runs,
no run with teleports.

**Average waiting time (s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 22.75 ± 1.19 | 5.37 ± 0.39 | 76.4 |
| normal | 22.44 ± 0.54 | 6.84 ± 0.21 | 69.5 |
| high | 23.45 ± 0.43 | 8.89 ± 0.16 | 62.1 |
| peak | 40.40 ± 3.69 | 20.84 ± 0.79 | 48.4 |
| morning_peak | 22.76 ± 0.57 | 7.76 ± 0.22 | 65.9 |
| sudden_surge | 26.51 ± 1.20 | 11.62 ± 0.96 | 56.2 |
| imbalance | 23.04 ± 0.28 | 8.06 ± 0.21 | 65.0 |

**Average travel time (s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 77.17 ± 2.17 | 56.53 ± 1.18 | 26.7 |
| normal | 77.37 ± 0.97 | 58.68 ± 0.45 | 24.2 |
| high | 80.51 ± 0.61 | 62.92 ± 0.28 | 21.9 |
| peak | 110.48 ± 5.94 | 85.07 ± 1.64 | 23.0 |
| morning_peak | 78.88 ± 0.71 | 60.75 ± 0.63 | 23.0 |
| sudden_surge | 85.66 ± 1.88 | 67.72 ± 1.67 | 20.9 |
| imbalance | 81.68 ± 0.45 | 62.91 ± 0.55 | 23.0 |

**Average queue (vehicles)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 4.37 ± 0.21 | 1.04 ± 0.07 | 76.1 |
| normal | 7.14 ± 0.15 | 2.20 ± 0.07 | 69.2 |
| high | 14.68 ± 0.26 | 5.52 ± 0.09 | 62.4 |
| peak | 48.72 ± 3.45 | 25.37 ± 0.91 | 47.9 |
| morning_peak | 9.00 ± 0.20 | 3.06 ± 0.09 | 66.0 |
| sudden_surge | 12.51 ± 0.55 | 5.42 ± 0.45 | 56.7 |
| imbalance | 9.18 ± 0.12 | 3.25 ± 0.09 | 64.6 |

**Throughput (vehicles in 3600 s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 705.20 ± 1.30 | 709.00 ± 0.71 | 0.5 |
| normal | 1174.80 ± 2.86 | 1181.40 ± 2.19 | 0.6 |
| high | 2346.00 ± 2.00 | 2356.60 ± 3.13 | 0.5 |
| peak | 4645.80 ± 22.42 | 4685.80 ± 11.69 | 0.9 |
| morning_peak | 1487.40 ± 1.14 | 1491.80 ± 1.30 | 0.3 |
| sudden_surge | 1775.00 ± 2.12 | 1781.20 ± 1.92 | 0.3 |
| imbalance | 1467.60 ± 2.30 | 1474.60 ± 2.07 | 0.5 |

## 2. Baselines on test seeds 101-105 (final reporting only)

Same setup, 70 runs, no run with teleports. Test seeds are never used for
training or tuning.

**Average waiting time (s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 22.81 ± 0.85 | 5.17 ± 0.31 | 77.3 |
| normal | 22.48 ± 0.30 | 6.94 ± 0.43 | 69.1 |
| high | 23.29 ± 0.41 | 8.74 ± 0.15 | 62.5 |
| peak | 40.26 ± 2.57 | 21.07 ± 1.46 | 47.7 |
| morning_peak | 23.23 ± 0.57 | 7.68 ± 0.16 | 66.9 |
| sudden_surge | 28.49 ± 1.74 | 11.59 ± 1.08 | 59.3 |
| imbalance | 23.24 ± 0.64 | 8.21 ± 0.08 | 64.7 |

**Average travel time (s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 77.03 ± 1.19 | 56.10 ± 0.54 | 27.2 |
| normal | 77.52 ± 0.57 | 58.90 ± 0.72 | 24.0 |
| high | 80.43 ± 0.55 | 62.77 ± 0.37 | 22.0 |
| peak | 110.59 ± 4.11 | 85.61 ± 2.89 | 22.6 |
| morning_peak | 79.36 ± 0.75 | 60.69 ± 0.33 | 23.5 |
| sudden_surge | 88.56 ± 2.43 | 67.90 ± 1.86 | 23.3 |
| imbalance | 82.08 ± 0.81 | 63.32 ± 0.18 | 22.9 |

**Average queue (vehicles)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 4.39 ± 0.16 | 1.01 ± 0.06 | 77.0 |
| normal | 7.15 ± 0.13 | 2.22 ± 0.14 | 68.9 |
| high | 14.60 ± 0.28 | 5.42 ± 0.10 | 62.8 |
| peak | 47.58 ± 2.16 | 25.69 ± 1.82 | 46.0 |
| morning_peak | 9.16 ± 0.20 | 3.03 ± 0.06 | 67.0 |
| sudden_surge | 13.40 ± 0.82 | 5.42 ± 0.52 | 59.6 |
| imbalance | 9.30 ± 0.26 | 3.31 ± 0.02 | 64.4 |

**Throughput (vehicles in 3600 s)**, mean ± std over seeds

| Scenario | Fixed-Time | MaxPressure | Change (%) |
|---|---:|---:|---:|
| low | 705.00 ± 1.73 | 709.80 ± 0.84 | 0.7 |
| normal | 1175.00 ± 2.12 | 1180.60 ± 1.14 | 0.5 |
| high | 2346.40 ± 3.21 | 2358.80 ± 1.64 | 0.5 |
| peak | 4632.60 ± 23.61 | 4686.00 ± 11.64 | 1.2 |
| morning_peak | 1488.20 ± 1.92 | 1491.20 ± 1.10 | 0.2 |
| sudden_surge | 1774.80 ± 2.86 | 1780.20 ± 0.84 | 0.3 |
| imbalance | 1464.00 ± 1.73 | 1472.80 ± 2.05 | 0.6 |

### DQN-A, B, C and D on test seeds 101-105 (final reporting only)

All six controllers, 7 scenarios x 5 seeds = 210 runs, mean ± std.
The models were chosen on validation seeds only. Source: results/run_summary.csv.

**Average waiting time (s)**

| Scenario | Fixed-Time | MaxPressure | DQN-A | DQN-B | DQN-C | DQN-D |
|---|---:|---:|---:|---:|---:|---:|
| low | 22.81 ± 0.85 | 5.17 ± 0.31 | 4.71 ± 0.17 | 5.07 ± 0.22 | 4.56 ± 0.15 | 4.93 ± 0.18 |
| normal | 22.48 ± 0.30 | 6.94 ± 0.43 | 6.23 ± 0.21 | 6.32 ± 0.22 | 6.01 ± 0.36 | 6.35 ± 0.20 |
| high | 23.29 ± 0.41 | 8.74 ± 0.15 | 8.09 ± 0.12 | 8.20 ± 0.17 | 8.20 ± 0.15 | 8.26 ± 0.14 |
| peak | 40.26 ± 2.57 | 21.07 ± 1.46 | 21.08 ± 1.54 | 21.48 ± 1.41 | 22.33 ± 1.59 | 22.40 ± 1.56 |
| morning_peak | 23.23 ± 0.57 | 7.68 ± 0.16 | 7.08 ± 0.26 | 7.46 ± 0.19 | 7.20 ± 0.20 | 7.29 ± 0.16 |
| sudden_surge | 28.49 ± 1.74 | 11.59 ± 1.08 | 11.34 ± 1.16 | 11.16 ± 0.86 | 11.59 ± 1.02 | 12.14 ± 0.78 |
| imbalance | 23.24 ± 0.64 | 8.21 ± 0.08 | 6.81 ± 0.26 | 6.93 ± 0.20 | 6.71 ± 0.16 | 6.90 ± 0.26 |

**Average travel time (s)**

| Scenario | Fixed-Time | MaxPressure | DQN-A | DQN-B | DQN-C | DQN-D |
|---|---:|---:|---:|---:|---:|---:|
| low | 77.03 ± 1.19 | 56.10 ± 0.54 | 56.18 ± 0.37 | 56.69 ± 0.30 | 56.06 ± 0.30 | 56.68 ± 0.30 |
| normal | 77.52 ± 0.57 | 58.90 ± 0.72 | 58.95 ± 0.54 | 59.09 ± 0.60 | 58.77 ± 0.76 | 59.28 ± 0.54 |
| high | 80.43 ± 0.55 | 62.77 ± 0.37 | 62.91 ± 0.39 | 63.13 ± 0.42 | 63.11 ± 0.35 | 63.27 ± 0.27 |
| peak | 110.59 ± 4.11 | 85.61 ± 2.89 | 87.54 ± 3.28 | 88.85 ± 2.88 | 90.92 ± 3.82 | 91.11 ± 3.87 |
| morning_peak | 79.36 ± 0.75 | 60.69 ± 0.33 | 60.85 ± 0.71 | 61.44 ± 0.58 | 61.07 ± 0.60 | 61.33 ± 0.36 |
| sudden_surge | 88.56 ± 2.43 | 67.90 ± 1.86 | 68.73 ± 2.19 | 68.40 ± 1.55 | 69.21 ± 1.79 | 70.33 ± 1.65 |
| imbalance | 82.08 ± 0.81 | 63.32 ± 0.18 | 62.72 ± 0.48 | 62.90 ± 0.44 | 62.88 ± 0.38 | 63.03 ± 0.58 |

**Average queue (vehicles)**

| Scenario | Fixed-Time | MaxPressure | DQN-A | DQN-B | DQN-C | DQN-D |
|---|---:|---:|---:|---:|---:|---:|
| low | 4.39 ± 0.16 | 1.01 ± 0.06 | 0.91 ± 0.03 | 0.98 ± 0.05 | 0.88 ± 0.03 | 0.96 ± 0.03 |
| normal | 7.15 ± 0.13 | 2.22 ± 0.14 | 1.99 ± 0.07 | 2.02 ± 0.07 | 1.91 ± 0.10 | 2.03 ± 0.07 |
| high | 14.60 ± 0.28 | 5.42 ± 0.10 | 4.98 ± 0.08 | 5.06 ± 0.11 | 5.08 ± 0.09 | 5.10 ± 0.09 |
| peak | 47.58 ± 2.16 | 25.69 ± 1.82 | 25.68 ± 1.97 | 26.03 ± 1.89 | 27.07 ± 1.98 | 27.13 ± 1.86 |
| morning_peak | 9.16 ± 0.20 | 3.03 ± 0.06 | 2.78 ± 0.10 | 2.93 ± 0.07 | 2.82 ± 0.07 | 2.85 ± 0.06 |
| sudden_surge | 13.40 ± 0.82 | 5.42 ± 0.52 | 5.29 ± 0.55 | 5.19 ± 0.41 | 5.39 ± 0.48 | 5.65 ± 0.36 |
| imbalance | 9.30 ± 0.26 | 3.31 ± 0.02 | 2.73 ± 0.10 | 2.78 ± 0.08 | 2.69 ± 0.07 | 2.77 ± 0.09 |

**Throughput (vehicles in 3600 s)**

| Scenario | Fixed-Time | MaxPressure | DQN-A | DQN-B | DQN-C | DQN-D |
|---|---:|---:|---:|---:|---:|---:|
| low | 705.00 ± 1.73 | 709.80 ± 0.84 | 709.00 ± 0.71 | 709.40 ± 2.07 | 709.80 ± 0.84 | 708.80 ± 1.64 |
| normal | 1175.00 ± 2.12 | 1180.60 ± 1.14 | 1182.00 ± 1.00 | 1181.60 ± 0.55 | 1180.40 ± 0.55 | 1181.60 ± 1.52 |
| high | 2346.40 ± 3.21 | 2358.80 ± 1.64 | 2357.20 ± 0.84 | 2358.40 ± 2.88 | 2356.20 ± 2.28 | 2356.60 ± 2.97 |
| peak | 4632.60 ± 23.61 | 4686.00 ± 11.64 | 4683.80 ± 12.07 | 4674.20 ± 12.95 | 4671.80 ± 16.12 | 4669.00 ± 14.32 |
| morning_peak | 1488.20 ± 1.92 | 1491.20 ± 1.10 | 1491.80 ± 1.10 | 1491.20 ± 0.84 | 1492.40 ± 0.55 | 1491.40 ± 1.14 |
| sudden_surge | 1774.80 ± 2.86 | 1780.20 ± 0.84 | 1779.60 ± 1.67 | 1781.40 ± 1.52 | 1780.00 ± 1.41 | 1780.40 ± 2.19 |
| imbalance | 1464.00 ± 1.73 | 1472.80 ± 2.05 | 1472.80 ± 1.92 | 1472.00 ± 1.00 | 1474.20 ± 1.79 | 1473.60 ± 1.14 |

## 3. Prediction: GRU, Persistence, Moving Average

GRU v1 (Hanzala), Persistence and Moving Average, MAE / RMSE of the mean vehicle
count per approach over the next 60 s, validation seeds 21-25. Copied from
docs/DATA.md.

| Model | MAE | RMSE |
|---|---|---|
| Persistence | 0.9249 | 1.3787 |
| Moving Average (HA) | 0.6749 | 1.0183 |
| **GRU v1 (ours)** | **0.4758** | **0.7227** |

*On the validation split, GRU v1 reduces MAE by **48.6%** vs. Persistence and **29.5%** vs. Moving Average.*


**GRU v1 validation breakdown by scenario** (seeds 21-25, copied from docs/DATA.md)

| Scenario | Persistence MAE | Persistence RMSE | HA MAE | HA RMSE | GRU v1 MAE | GRU v1 RMSE |
|---|---:|---:|---:|---:|---:|---:|
| high | 1.0922 | 1.4248 | 0.7438 | 0.9646 | 0.5031 | 0.6601 |
| imbalance | 0.7399 | 1.1535 | 0.5017 | 0.7334 | 0.3409 | 0.4847 |
| low | 0.4392 | 0.6505 | 0.3426 | 0.4641 | 0.2661 | 0.3481 |
| morning_peak | 0.7592 | 1.0836 | 0.5506 | 0.7523 | 0.3906 | 0.5286 |
| normal | 0.6493 | 0.8877 | 0.4759 | 0.6239 | 0.3464 | 0.4546 |
| peak | 1.8861 | 2.4035 | 1.4114 | 1.8718 | 1.0063 | 1.3686 |
| sudden_surge | 0.8756 | 1.2851 | 0.6733 | 1.0165 | 0.4592 | 0.6780 |

**Test seeds 101-105** (both controllers, 24,770 windows, frozen model):

| Model | MAE | RMSE |
|---|---:|---:|
| Persistence | 0.7817 | 1.1763 |
| Moving Average (HA) | 0.5750 | 0.8832 |
| **GRU v1 (ours)** | **0.4284** | **0.6522** |

The validation table uses Fixed-Time data only, so compare models within one
table.

## 4. DQN-A and the go/no-go gate (20 December)

Average waiting time (s), validation seeds 21-25, 2x2 grid, 5 seeds per
scenario. Source: results/run_summary.csv. Training details and the chosen
checkpoint are described in docs/DATA.md.

| Scenario | Fixed-Time | MaxPressure | DQN-A | DQN-A vs Fixed-Time (% lower) | DQN-A minus MaxPressure (s) |
|---|---:|---:|---:|---:|---:|
| peak | 40.40 ± 3.69 | 20.84 ± 0.79 | 20.96 ± 1.65 | 48.1 | +0.12 |
| sudden_surge | 26.51 ± 1.20 | 11.62 ± 0.96 | 11.16 ± 0.67 | 57.9 | -0.46 |

DQN-A passes the gate: its average waiting time is lower than Fixed-Time in both scenarios. The gate compares DQN-A with Fixed-Time only. In `peak` and `sudden_surge`, the difference between DQN-A and MaxPressure is smaller than the seed-to-seed standard deviation, so the two are not clearly different.

Learning curve: `analysis/outputs/dqn_a_learning_curve.png`.

Only the scenarios `peak` and `sudden_surge` were run for the gate; the other
scenarios are not evaluated here. Seed-to-seed spread is based on 5 seeds.

## 5. Ablation: DQN-A, DQN-B, DQN-C, DQN-D

Test seeds 101-105, 2x2 grid. Per-scenario values with standard deviations are
in Section 2.

Average over the seven scenarios (lower is better):

| Controller | Added input | Waiting (s) | Travel (s) | Queue (vehicles) | Spillback samples per run |
|---|---|---:|---:|---:|---:|
| Fixed-Time (42 s green) | - | 26.26 | 85.08 | 15.08 | 11.23 |
| MaxPressure | - | 9.91 | 65.04 | 6.59 | 5.83 |
| DQN-A | current traffic | 9.34 | 65.41 | 6.34 | 3.14 |
| DQN-B | + predicted demand | 9.52 | 65.79 | 6.43 | 4.09 |
| DQN-C | + neighbour queues | 9.52 | 66.00 | 6.55 | 2.31 |
| DQN-D | + downstream occupancy and spillback penalty | 9.75 | 66.43 | 6.64 | 2.66 |

Paired comparisons use the same scenario and seed (35 pairs). "Lower" means the
second controller had the lower value.

| Step | Waiting lower in | Travel lower in | What it shows |
|---|---:|---:|---|
| DQN-A to DQN-B | 9 of 35 | 6 of 35 | Prediction did not help here |
| DQN-B to DQN-C | 23 of 35 | 22 of 35 | Better in most pairs, same average waiting time |
| DQN-C to DQN-D | 12 of 35 | 12 of 35 | Occupancy and penalty did not help here |
| DQN-A to DQN-D | 9 of 35 | 6 of 35 | The simplest variant is better in most pairs |
| MaxPressure to DQN-A | 31 of 35 | 15 of 35 | DQN-A lowers waiting time, not travel time |

### How much comes from a short signal cycle

Fixed-Time uses a 42 s green. A rule with no AI that switches every time the
safety layer allows it (10 s green) already does much better. It was added as a
check after the main experiment (`python evaluation/run_fixed_cycle.py`,
results in `results/fixed_cycle_10s.csv`).

| Controller | Waiting (s) | Travel (s) |
|---|---:|---:|
| Fixed-Time, 42 s green | 26.26 | 85.08 |
| Fixed cycle, 10 s green | 12.17 | 71.53 |
| DQN-A | 9.34 | 65.41 |

Most of the reduction against Fixed-Time therefore comes from the short cycle.
DQN-A reduces waiting time further, from 12.17 s to 9.34 s.

### Conclusion

- All DQN variants are far better than Fixed-Time, but Fixed-Time with a 42 s
  green is a weak baseline on this network.
- Against MaxPressure, DQN-A reduces average waiting time (9.34 s against
  9.91 s) but average travel time is not lower (65.41 s against 65.04 s).
- Research question: adding predicted demand, neighbour queues and downstream
  information did **not** improve on DQN using current traffic only, on this
  2x2 network.
- The GRU itself predicts better than both baselines (Section 3). A better
  forecast did not turn into better signal control here.

These results do not show why. Each variant was trained once, so small
differences between variants may come from training randomness.

## 6. Limitations

- All results come from a simulated 2x2 SUMO network, not from real traffic.
- Each comparison uses 5 seeds per scenario, so standard deviations are based
  on few runs.
- Each DQN variant was trained once, with one training run.
- The 3x3 experiment was not run, so all results are for the 2x2 network only.
- Fixed-Time uses SUMO's default 42 s green and was not tuned.
- Known issue in the GRU normaliser: the feature means were computed in 32-bit
  precision, which makes some of them inaccurate (average speed is stored as
  7.10 m/s; the true mean is higher). Training and inference use the same stored
  values, so the reported results describe the model as it was run.
