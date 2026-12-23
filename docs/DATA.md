# Day 3 Experimental Dataset

## Experiment configuration

- Network: 2x2 SUMO grid (4 intersections).
- Controllers: Fixed-Time and MaxPressure.
- Scenarios: 7.
- Random seeds: 1-20.
- Grid setting: 2.
- Total experimental runs: 280 (20 seeds x 7 scenarios x 2 controllers).

## Traffic scenarios

| Scenario | Expected vehicles |
|---|---:|
| low | 720 |
| normal | 1200 |
| high | 2400 |
| peak | 4800 |
| morning_peak | 1500 |
| sudden_surge | 1800 |
| imbalance | 1500 |

Sudden Surge demand was increased from 1600 to 1800 vehicles for this
experimental version. The previous 1600-demand route files are preserved
separately as a backup.

## Dataset location

The complete dataset (280 traffic CSV files, about 105 MB) is stored on the
team's Google Drive:

https://drive.google.com/drive/folders/1MRXz4Owo_UVOhhvehn0ACM_I_bydru9a

Drive structure (`Smart-Traffic-AI-Data/Day_3-Training-Data/`):

| Item | Content |
|---|---|
| `fixed_time/` | 140 CSV files |
| `max_pressure/` | 140 CSV files |
| `data_manifest.csv` | SHA-256 checksum of every CSV |

To use the data, download the two folders into `results/runs/<controller>/`
of your local copy. Filename pattern:

`traffic_data_<controller>_<scenario>_seed<N>.csv`

To verify a download, compare `Get-FileHash <file>` (SHA-256) with the `Hash`
column in `data_manifest.csv`.

Generated run CSVs are excluded from Git by `.gitignore`.

## CSV columns

| Column | Description |
|---|---|
| time | Simulation time |
| intersection_id | Intersection identifier |
| approach | Incoming traffic approach |
| vehicle_count | Vehicle count |
| queue | Queue measurement |
| avg_speed | Average vehicle speed |
| waiting_time | Waiting time measurement |

## Summary file

`results/run_summary.csv` contains the experiment-level metrics.

It currently has 282 records: 280 Day 3 experimental records and 2
additional seed-42 records. Day 3 comparison charts use only seeds 1-20
and grid 2.

## Data quality audit

The completed audit checked 280 traffic CSV files and reported:

- 3,320,448 traffic data rows.
- Missing files: 0.
- Empty files: 0.
- Incorrect headers: 0.
- Files with blank values: 0.
- Duplicate summary keys: 0.
- Missing or invalid experimental run coverage: 0.

## Comparison outputs

Run:

`python analysis/compare_results.py`

The script generates a comparison summary and charts for throughput,
travel time, waiting time, queue, and teleports in `analysis/outputs/`.

# Day 4 Validation and Test Data

## Experiment configuration

Network: 2x2 SUMO grid (4 intersections).
Controllers: Fixed-Time and MaxPressure.
Scenarios: the same 7 scenarios as Day 3 (Sudden Surge demand 1800).
Grid setting: 2.
Total experimental runs: 140.

| Split | Seeds | Runs (7 scenarios x 2 controllers) | Use |
|---|---|---:|---|
| Validation | 21-25 | 70 | Model selection, hyper-parameters, go/no-go gate |
| Test | 101-105 | 70 | Final reporting only |

Test seeds (101-105) are never used for training or tuning. The Day 4 test
runs are baselines only (Fixed-Time and MaxPressure).

## Dataset location

The 140 traffic CSV files are stored on the team's Google Drive, in the same
Smart-Traffic-AI-Data/ folder as the Day 3 data:

| Item | Content |
|---|---|
| Day_4-Validation-Test-Data/fixed_time/ | 70 CSV files |
| Day_4-Validation-Test-Data/max_pressure/ | 70 CSV files |
| data_manifest_day4.csv | SHA-256 checksum of every CSV (also in results/ of this repository) |

To use the data, download the two folders into results/runs/<controller>/ of
your local copy. Filename pattern (same as Day 3):

traffic_data_<controller>_<scenario>_seed<N>.csv

To verify a download, compare Get-FileHash <file> (SHA-256) with the Hash
column in results/data_manifest_day4.csv.

Generated run CSVs are excluded from Git by .gitignore.

## Summary file

results/run_summary.csv now has 422 records: 280 Day 3 records (seeds 1-20),
140 Day 4 records (seeds 21-25 and 101-105) and 2 additional seed-42 records.
The seed-42 records are not part of any comparison.

## Data quality audit

The audit checked the 140 Day 4 summary rows and the 140 traffic CSV files:

Summary rows with a matching CSV file: 140 of 140.
Extra CSV files without a summary row: 0.
Files with incorrect headers: 0.
Files with blank values: 0.
Files that end before 3600 s: 0.
Duplicate summary keys: 0.
Runs with teleports > 0: 0.
Rows whose vehicles_total differs from the scenario demand: 0.

## How the runs were produced

All 140 runs use the same runners as Day 3 (evaluation/run_batch.py). 120 runs
(all scenarios except sudden_surge) come from an earlier local batch. Five of
them (seed 21: low and normal with both controllers, high with Fixed-Time)
were repeated on a fresh clone of the repository and reproduced every metric
exactly. The 20 sudden_surge runs were run with the 1800-vehicle demand;
earlier runs of these seeds with the old 1600-vehicle demand were discarded.

## Comparison outputs

Run:

python analysis/compare_results.py
python analysis/compare_results.py --split val
python analysis/compare_results.py --split test

Each run writes a comparison summary and charts to analysis/outputs/. The
default (train, seeds 1-20) keeps the Day 3 file names; the validation and
test outputs end in _val and _test.


## DQN-A Checkpoints & Training (`dqn_a`)

- **Checkpoint (Best):** `control/checkpoints/dqn_a_best.pth` (Selected at Ep 070 via validation reward on unseen seeds 21â€“25)
- **Checkpoint (Final):** `control/checkpoints/dqn_a_final.pth`
- **Logs:** `control/checkpoints/dqn_a_train_log.csv`, `control/checkpoints/dqn_a_val_log.csv`
- **Team Drive Link:** https://drive.google.com/drive/folders/1MRXz4Owo_UVOhhvehn0ACM_I_bydru9a

### Hyperparameters & Training Setup
- **State / Action Dim:** `19` / `2`
- **Discount Factor (`gamma`):** `0.95`
- **Target Network Update:** `500` steps
- **Episodes:** `70` (validated every `10` episodes)
- **Training Scenarios:** `normal`, `morning_peak`, `high`, `low`, `peak`, `sudden_surge`, `imbalance`
- **Training Seeds:** `1â€“20`
- **Validation Seeds:** `21â€“25` (`peak`, `sudden_surge`)
- **Best Validation Mean Reward:** `-5261.98` (Ep 070)

### Day 8 Gate Evaluation (`evaluation/run_experiments.py`, seeds 21â€“25)
| Scenario | `dqn_a` (s) | `fixed_time` (s) | `max_pressure` (s) | Gate Result |
|---|---:|---:|---:|---|
| `peak` | 20.75 | 40.40 | 20.84 | PASS |
| `sudden_surge` | 7.89 | 26.51 | 11.62 | PASS |


## GRU Prediction Evaluation (`prediction/gru_v1.pth`)

### Overall Results (Test Seeds 101â€“105, 24,770 windows)
| Model | MAE | RMSE |
|---|---:|---:|
| Persistence | 0.7817 | 1.1763 |
| Moving Average (HA) | 0.5750 | 0.8832 |
| **GRU v1 (ours)** | **0.4284** | **0.6522** |

*GRU v1 reduces overall MAE by **45.2%** vs. Persistence and **25.5%** vs. Moving Average.*

### Test Breakdown by Scenario (Seeds 101â€“105)
*(Format: `MAE / RMSE`)*

| Scenario | Persistence | Moving Average (HA) | **GRU v1** |
|---|---:|---:|---:|
| `low` | 0.3801 / 0.5760 | 0.2874 / 0.3946 | **0.2280 / 0.3028** |
| `normal` | 0.5739 / 0.7882 | 0.4065 / 0.5399 | **0.3091 / 0.4056** |
| `imbalance` | 0.6204 / 0.9745 | 0.4191 / 0.6225 | **0.3078 / 0.4348** |
| `morning_peak` | 0.6531 / 0.9373 | 0.4607 / 0.6379 | **0.3454 / 0.4671** |
| `sudden_surge` | 0.7530 / 1.1130 | 0.5907 / 0.9145 | **0.4190 / 0.6305** |
| `high` | 0.9260 / 1.2236 | 0.6272 / 0.8249 | **0.4548 / 0.5923** |
| `peak` | 1.5373 / 2.0177 | 1.2104 / 1.6233 | **0.9168 / 1.2354** |

### Baseline Validation Split (`prediction/eval_baselines.py`, Seeds 21â€“25)
| Split | Persistence (MAE / RMSE) | Moving Average / HA (MAE / RMSE) |
|---|---:|---:|
| Val Overall (21â€“25) | 2.1097 / 2.6935 | 1.1160 / 1.4215 |
| Val `morning_peak` | 2.0028 / 2.5490 | 1.0361 / 1.3192 |
| Val `sudden_surge` | 2.2166 / 2.8306 | 1.1959 / 1.5170 |
