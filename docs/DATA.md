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