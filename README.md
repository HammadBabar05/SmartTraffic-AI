# SmartTraffic-AI

**Intelligent Traffic Congestion Prediction and Signal Optimization**

![Python](https://img.shields.io/badge/Python-3.11.9-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![SUMO](https://img.shields.io/badge/SUMO-1.29.0-green)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Overview

SmartTraffic-AI investigates whether short-term traffic prediction and
neighbouring-intersection information can improve
reinforcement-learning-based traffic signal control.

The project builds a simulated closed loop in SUMO:

**Predict → Decide → Act**

1.  **Predict:** A GRU model forecasts the mean vehicle count for each
    incoming approach over the next 60 seconds, using recent SUMO
    traffic data.
2.  **Decide:** A DQN controller selects whether to keep the current
    signal phase or switch to the other green phase. Its state can
    include current traffic, predicted demand, neighbouring queues and
    downstream-road occupancy.
3.  **Act:** A safety layer enforces minimum/maximum green times and
    yellow transitions before the selected signal phase is applied.

The project evaluates the contribution of prediction and additional
traffic information through controlled comparisons and an ablation
study. No improvement is assumed in advance; results will be reported as
measured.

## Research Question

Does adding short-term traffic prediction and neighbouring-intersection
information to a DQN signal controller reduce average travel time,
average waiting time and queue length compared with Fixed-Time,
MaxPressure and a DQN that uses current traffic only?

This project does not claim a new algorithm. Its contribution is a
controlled experimental comparison with an ablation study.

## Scope and Experiments

The core experiment uses a **2×2 SUMO network** with traffic signals at
the four inner intersections: A0, A1, B0 and B1.

The project uses seven traffic scenarios: `low`, `normal`, `high`,
`peak`, `morning_peak`, `sudden_surge` and `imbalance`. Each scenario is
generated with separate seeds.

### Prediction

-   **Main model:** GRU, trained on traffic data generated in SUMO.
-   **Baselines:** Persistence and Historical Average.
-   **Input:** Previous 12 samples (2 minutes), sampled every 10
    seconds, with vehicle count, queue, average speed and waiting time
    for 32 incoming lanes.
-   **Target:** Mean vehicle count per approach over the next 6 samples
    (60 seconds).
-   **Evaluation:** MAE and RMSE, reported by scenario.

The public PeMSD7 dataset is not used because the predictor is trained
on data from the SUMO network used by the controller.

### Signal Control

The planned controller comparison is:

  Controller    Information used
  ------------- ----------------------------------------------------
  Fixed-Time    Fixed signal timings
  MaxPressure   Current traffic pressure
  DQN-A         Current traffic
  DQN-B         Current traffic + predicted demand
  DQN-C         DQN-B + neighbouring-intersection queues
  DQN-D         DQN-C + downstream occupancy and spillback penalty

All adaptive controllers follow the same decision interval and safety
rules: decisions every 10 seconds, minimum green of 10 seconds, maximum
green of 60 seconds, and a yellow phase on every switch.

If the DQN go/no-go gate is not passed, the roadmap's Plan B replaces
the DQN variants with prediction-aware MaxPressure and an equivalent
ablation.

### Network Expansion

A 3×3 network experiment is conditional on passing the 20 December
go/no-go gate. If the gate is not passed, the 3×3 experiment is reported
as a limitation rather than treated as completed work.

## Evaluation

All controllers are evaluated on the same final test seeds (101--105),
across all seven scenarios. Test seeds are not used for training or
tuning.

  -----------------------------------------------------------------------
  Evaluation area         Comparison              Metrics
  ----------------------- ----------------------- -----------------------
  Prediction              GRU, Persistence,       MAE, RMSE
                          Historical Average      

  Signal control          Fixed-Time,             Average travel time,
                          MaxPressure, DQN-A,     average waiting time,
                          DQN-B, DQN-C, DQN-D     average queue

  Secondary traffic       All controllers         Throughput, spillback
  measures                                        samples, teleports
  -----------------------------------------------------------------------

Results are reported as mean ± standard deviation over test seeds, per
scenario. The ablation compares DQN-A → DQN-B → DQN-C → DQN-D so the
effect of each added information source can be examined.

## Tech Stack and Environment

-   Python 3.11.9
-   SUMO 1.29.0, TraCI and sumolib
-   PyTorch for GRU and DQN components
-   pandas and NumPy for data handling
-   Matplotlib and Plotly for analysis and visualisation
-   Streamlit for the dashboard
-   Google Colab with a T4 GPU is allowed for GRU training; SUMO and DQN
    training run on local laptops.

Dependencies are listed in `requirements.txt`. Each team member should
use a local virtual environment (`venv/`), which is not committed to
Git.

### Local Setup

``` bash
python -m venv venv
```

Activate the environment:

**Windows (PowerShell):**

``` powershell
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

``` bash
source venv/bin/activate
```

Install the project dependencies:

``` bash
pip install -r requirements.txt
```

Install and configure SUMO 1.29.0 separately, including access to its
TraCI and sumolib Python modules.

### Dashboard

Run the Streamlit dashboard from the repository root:

``` bash
streamlit run dashboard/app.py
```

The dashboard reads `results/run_summary.csv` for the controller comparison
and performance views, and a traffic CSV from a SUMO run for the monitoring
view. The prediction and decisions views read `results/predictions.csv` and
`results/decision_log.csv`, and show clearly labelled demo data until those
files exist. The dashboard does not run SUMO itself.

## Repository Structure

The agreed target structure and ownership are:

``` text
SmartTraffic-AI/
├── simulation/     network and scenario generators, route files
├── evaluation/     controller runners and experiment scripts
├── control/        MaxPressure, environment and DQN controller
├── prediction/     GRU dataset, training and prediction interface
├── analysis/       result tables, charts and decision explanations
├── dashboard/      Streamlit application
├── docs/           roadmap, data notes, methodology and results
├── results/        run summaries and decision logs
├── models/         trained models (shared separately; not committed)
└── notebooks/      notebooks and experiments
```

Large training datasets, model files and per-run CSV files are not
committed to Git. They are shared through the team drive, with their
location and naming documented in `docs/DATA.md`.

## Team Responsibilities

  -----------------------------------------------------------------------
  Member                              Ownership
  ----------------------------------- -----------------------------------
  Hammad (Person 1)                   `simulation/`, `evaluation/`,
                                      `control/max_pressure.py`,
                                      `control/env.py`

  Hanzala (Person 2)                  `prediction/`, `notebooks/`,
                                      `control/dqn_agent.py`,
                                      `control/train_dqn.py`

  Nooreza (Person 3)                  `dashboard/`, `docs/`, `analysis/`,
                                      root files including `README.md`,
                                      `requirements.txt` and `.gitignore`
  -----------------------------------------------------------------------

Each member edits their assigned folders. Changes to another member's
ownership area, shared interfaces or root files require the agreement
specified in `docs/ROADMAP.md`.

## Project Status and Schedule

The working period is 13--25 December 2026, with code freeze on 25
December. The reserve period (26--30 December) is for reruns, bug fixes
and demo rehearsal; no new features are planned.

The project is currently in development. Final performance results will
be added after the experiments are completed. See `docs/ROADMAP.md` for
the agreed day-by-day plan, gates, interfaces and fallback plan.

## Limitations and Exclusions

-   Traffic is simulated in SUMO; this is not a live traffic monitoring
    system.
-   STGCN training, graph-attention networks, YOLO camera detection,
    emergency-vehicle priority, weather features and real road networks
    are outside the agreed project scope.
-   CoLight is discussed as related work; this project uses simple
    neighbouring-queue features rather than graph attention.
-   The 3×3 experiment is conditional on passing the specified gate.
-   The project tests whether prediction and neighbouring information
    help; positive results are not guaranteed.

## Related Work

The project draws on prior work in traffic forecasting and signal
control:

-   **STGCN (Yu et al., 2018):** related work on spatio-temporal traffic
    forecasting; not implemented in this project.
-   **PressLight (Wei et al., 2019):** informs the pressure-based
    state/reward ideas and MaxPressure baseline.
-   **CoLight (Wei et al., 2019):** motivates considering neighbouring
    intersections; this project uses explicit neighbour-queue features,
    not graph attention.
-   **PRLight (2023):** closely related work on prediction-assisted
    traffic signal control.

See [`docs/papers_comparison.md`](docs/papers_comparison.md) for the
detailed comparison.

## Results

Results will be added after model training, simulation and evaluation
are complete. The short technical summary and final measured findings
will be maintained in `docs/RESULTS.md`.

## References

1.  Yu, B., Yin, H. and Zhu, Z. (2018). *Spatio-Temporal Graph
    Convolutional Networks: A Deep Learning Framework for Traffic
    Forecasting.* IJCAI.
2.  Wei, H. et al. (2019). *PressLight: Learning Max Pressure Control to
    Coordinate Traffic Signals in Arterial Network.* KDD.
3.  Wei, H. et al. (2019). *CoLight: Learning Network-level Cooperation
    for Traffic Signal Control.* CIKM.
    https://doi.org/10.1145/3357384.3357902
4.  Han, X. et al. (2023). *Mitigating Action Hysteresis in Traffic
    Signal Control with Traffic Predictive Reinforcement Learning.* KDD.




