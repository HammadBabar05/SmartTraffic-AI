# SmartTraffic-AI: Project Roadmap

**Project:** Intelligent Traffic Congestion Prediction and Signal Optimization
**Version:** 1.1 (20 December 2026)
**Working period:** 13 December – 25 December 2026 (code freeze: 25 December)
**Reserve period:** 26 – 30 December 2026 (re-runs, bug fixes, demo rehearsal; no new features)
**Team:** Hammad (Person 1), Hanzala (Person 2), Nooreza (Person 3)

> **Change policy.** This document is the agreed plan for the whole project. It changes only through a Pull Request approved by all three members, and every change is recorded in the version log at the end. Daily progress is tracked outside this file (one GitHub Issue per day, see Section 12).

---

## Contents

1. Purpose and research question
2. Scope
3. System architecture
4. Repository structure and ownership
5. Environment
6. Reference implementations and data formats
7. Technical specification
8. Evaluation protocol
9. Interfaces between team members
10. Day-by-day plan (13 – 25 December)
11. Dependencies and critical path
12. Team workflow
13. Risks and fallback plan
14. Related work
15. Version log

---

## 1. Purpose and research question

Fixed-time traffic signals run on a fixed timer regardless of the traffic. Reactive controllers (MaxPressure, DQN) respond to the current queues but do not use what is about to arrive, and do not consider whether the next intersection can accept more vehicles.

This project builds a simulated closed loop **Predict → Decide → Act** in SUMO: a GRU predicts short-term traffic, and a DQN signal controller uses current traffic, predicted traffic and neighbouring-intersection information to choose signal phases.

**Research question.** Does adding short-term traffic prediction and neighbouring-intersection information to a DQN signal controller reduce average travel time, waiting time and queue length compared with Fixed-Time, MaxPressure and a DQN that uses current traffic only?

**Claim policy.** The project does not claim a new algorithm. Prediction-assisted signal control has been studied before (see Section 14). The project contributes a controlled experimental comparison with an ablation study. Any result, positive or negative, is reported as measured.

**Evaluation format.** The project is assessed through a live simulation demo, the source code and the results. No slide deck or formal report is required. `docs/RESULTS.md` is a short technical summary that supports the demo.

---

## 2. Scope

### Core (must be completed by 25 December)

- 2×2 SUMO network with signals at the four inner intersections only
- Seven traffic scenarios, each generated per seed (Section 7.2)
- Data collection through TraCI and a GRU prediction module with Historical Average and Persistence baselines
- Controllers: Fixed-Time, MaxPressure, DQN-A, DQN-B, DQN-C, DQN-D (Section 7.4)
- Neighbour-queue and downstream-occupancy features, spillback metric
- Explainable decision log
- Multi-seed evaluation and ablation study
- Streamlit dashboard and live demo

### Conditional

- **3×3 network experiment (24 December).** Runs only if the gate in Section 10 (20 December) is passed. Otherwise it is reported as a limitation.
- **Plan B controller.** Prediction-aware MaxPressure replaces the DQN variants if the 20 December gate fails (Section 13).

### Excluded

STGCN training, graph attention networks, YOLO camera detection, emergency-vehicle priority, weather features and real road networks (for example Lahore). The public PeMSD7 dataset is not used: the controller runs inside SUMO, so the predictor is trained on SUMO data.

---

## 3. System architecture

```
SUMO simulation (2x2 grid)
        |
   TraCI interface ---> traffic_data CSV (every 10 s)
        |                       |
        |                       v
        |                 GRU predictor  --->  predicted vehicle count per approach (next 60 s)
        v                       |
  State builder  <--------------+
  (current queues, predicted demand, neighbour queues, downstream occupancy)
        |
        v
  DQN controller ---> Safety layer (min/max green, yellow) ---> Signal phase
        |
        v
  Metrics, decision log ---> results/ ---> Streamlit dashboard
```

---

## 4. Repository structure and ownership

Each member edits only the folders assigned to them. A change in another member's folder needs that member's agreement.

| Owner | Folders and files |
|---|---|
| **Hammad** | `simulation/`, `evaluation/`, `control/max_pressure.py`, `control/env.py` |
| **Hanzala** | `prediction/`, `notebooks/`, `control/dqn_agent.py`, `control/train_dqn.py` |
| **Nooreza** | `dashboard/`, `docs/`, `analysis/`, root files (`README.md`, `requirements.txt`, `.gitignore`) |

```
SmartTraffic-AI/
├── simulation/     network and scenario generators, route files, SCENARIOS.md
├── evaluation/     controller runners, batch and experiment scripts
├── control/        max_pressure.py, env.py, dqn_agent.py, train_dqn.py
├── prediction/     dataset, training, predict.py
├── analysis/       result tables, charts, decision explanations
├── dashboard/      Streamlit app
├── docs/           ROADMAP.md, RESULTS.md, DATA.md, papers comparison
├── results/        run_summary.csv, decision logs (large files are not committed)
├── models/         trained models (not committed, shared via the team drive)
└── notebooks/
```

**Large files** (training data, model files, per-run CSVs) are not committed to Git. They are shared through a team drive folder; the location and file naming are documented in `docs/DATA.md`.

---

## 5. Environment

| Item | Version |
|---|---|
| Python | 3.11.9 |
| SUMO (with TraCI, sumolib) | 1.29.0 |
| Deep learning | PyTorch |
| Data and analysis | pandas, NumPy, Matplotlib, Plotly |
| Dashboard | Streamlit |
| Training hardware | Local laptops for SUMO and DQN; Google Colab (T4 GPU) allowed for GRU training |

All dependencies are listed in `requirements.txt`. Each member works in a virtual environment (`venv/`, not committed).

---

## 6. Reference implementations and data formats

These components form the starting codebase. Later work must stay compatible with the formats below.

### 6.1 Signal programs

Fixed-Time uses the SUMO default program, identical at all four intersections:

| Phase | Meaning | Duration |
|---|---|---|
| 0 | North–South green | 42 s |
| 1 | North–South yellow | 3 s |
| 2 | East–West green | 42 s |
| 3 | East–West yellow | 3 s |

MaxPressure (`control/max_pressure.py`): the pressure of a phase is the sum over its movements of (vehicles on the incoming lane − vehicles on the outgoing lane); an outgoing lane that leaves the network counts as 0. The phase with the higher pressure receives green. Minimum green is 10 s and maximum green is 60 s. Every phase change goes through the yellow phase.

### 6.2 Traffic time-series CSV (`traffic_data_<controller>_<scenario>.csv`)

Sampled every 10 s at the four intersections (32 incoming lanes in the 2×2 network).

| Column | Definition |
|---|---|
| `time` | simulation time (s) |
| `intersection_id` | traffic light id (A0, A1, B0, B1) |
| `approach` | incoming lane id (for example `A1A0_0`) |
| `vehicle_count` | vehicles on the lane |
| `queue` | halting vehicles (speed < 0.1 m/s) |
| `avg_speed` | mean speed in m/s; an empty lane reports the lane speed limit (13.89 m/s), so `vehicle_count` must be checked first |
| `waiting_time` | SUMO lane waiting time: sum of the current waiting times of all vehicles on the lane (s) |

### 6.3 Run summary CSV (`results/run_summary.csv`)

One row per run, appended. Columns:

`controller, scenario, grid, seed, vehicles_total, throughput_3600s, avg_travel_time_s, avg_waiting_time_s, avg_queue_per_step, spillback_samples, teleports, sim_end_time_s`

Controller names: `fixed_time`, `max_pressure`, `dqn_a`, `dqn_b`, `dqn_c`, `dqn_d`.

Metric definitions (identical for every controller):

| Metric | Definition |
|---|---|
| Average travel time | mean trip duration over all vehicles (SUMO tripinfo) |
| Average waiting time | mean per-vehicle waiting time over all vehicles (SUMO tripinfo) |
| Average queue | halting vehicles summed over all incoming lanes of the controlled intersections, averaged over every simulation step (a network total, not a per-lane average) |
| Throughput | vehicles that reached their destination within the first 3600 s |
| Spillback samples | number of 10-s samples in which an internal lane has occupancy ≥ 0.3 (lowered from 0.8, which was never reached on baseline data; maximum observed 0.42) |
| Teleports | vehicles SUMO had to remove from a jam (must be 0 in valid runs) |

A run lasts until the network is empty (cap 7200 s). Demand is inserted during the first 3600 s.

---

## 7. Technical specification

### 7.1 Network

- 2×2 grid, 200 m between intersections, 200 m external entry and exit roads, 2 lanes per road.
- Traffic signals exist only at the inner intersections (A0, A1, B0, B1). The network generator `simulation/make_network.py --grid N` produces the 2×2 and 3×3 networks and is verified by checking that `traci.trafficlight.getIDList()` returns only the inner intersections.
- Each signal has two green phases (North–South, East–West), each followed by a yellow phase. No separate left-turn phases.

### 7.2 Scenarios and seeds

`simulation/make_scenarios.py --scenario <name> --seed <int> --grid <2|3>` writes a route file. **Every seed produces its own route file**, so a different seed means different traffic, not only different driver randomness. The exact generation parameters of each scenario are recorded in `simulation/SCENARIOS.md`.

| Scenario | Demand (vehicles per hour over 3600 s) |
|---|---|
| `low` | constant 720 |
| `normal` | constant 1200 |
| `high` | constant 2400 |
| `peak` | constant 4800 (saturation test) |
| `morning_peak` | 600 (0–10 min), 1500 (10–20), 2400 (20–40), 1500 (40–50), 600 (50–60) |
| `sudden_surge` | 1200, with 4800 between minute 25 and minute 35 |
| `imbalance` | 1500, with 75 % of trips entering from the west boundary |

The time-varying scenarios are required: with constant demand there is no trend for a predictor to learn.

**Seed protocol**

| Purpose | Seeds |
|---|---|
| Training (GRU data, DQN training) | 1 – 20 |
| Validation (model selection, hyper-parameters, go/no-go gate) | 21 – 25 |
| Final test (never used for training or tuning) | 101 – 105 |

Every controller is evaluated on the same test seeds and scenarios.

### 7.3 Prediction module (GRU)

| Item | Specification |
|---|---|
| Sampling | every 10 s (Section 6.2) |
| Input | previous 12 samples (2 minutes), array shape `(12, 32, 4)` = time, lane, features (`vehicle_count`, `queue`, `avg_speed`, `waiting_time`) |
| Target | mean `vehicle_count` of each approach over the next 6 samples (60 s) |
| Training data | runs of **Fixed-Time and MaxPressure** over all scenarios, seeds 1–20 |
| Preprocessing | normalisation statistics computed on training seeds only; split by seed, never by time inside a run; no future values inside an input window |
| Baselines | Persistence (target = last observed value) and Historical Average |
| Metrics | MAE and RMSE per scenario, on validation and then test seeds |
| Interface | `predict(history) -> array of shape (32,)` in `prediction/predict.py` |

The prediction claim is supported only if the GRU beats Persistence. If it does not, that result is reported as measured.

### 7.4 Controllers and ablation

| ID | Controller | Inputs |
|---|---|---|
| `fixed_time` | Fixed-Time | none |
| `max_pressure` | MaxPressure | current traffic |
| `dqn_a` | DQN | current traffic |
| `dqn_b` | DQN + prediction | A + predicted demand |
| `dqn_c` | DQN + prediction + neighbours | B + neighbour queues |
| `dqn_d` | DQN + prediction + neighbours + spillback | C + downstream occupancy and spillback penalty in the reward |

**Decision rule shared by MaxPressure and all DQN controllers.** A decision is taken every 10 s: keep the current phase or switch. Minimum green 10 s, maximum green 60 s (forced switch), every switch passes through yellow. A safety layer, independent of the learning algorithm, enforces these rules. This keeps the comparison fair.

### 7.5 DQN specification

| Item | Specification |
|---|---|
| Agent | one shared-parameter DQN used by every intersection (each intersection feeds its own state) |
| Action | 0 = keep current phase, 1 = switch to the other green phase |
| State per intersection | per incoming lane: vehicle count and queue; current phase (one-hot); elapsed green time; **B:** predicted demand per lane; **C:** queues of the four neighbouring intersections in fixed order N, E, S, W; **D:** occupancy of the four outgoing roads |
| Missing neighbours | zero-padded so that the state size depends only on the variant, not on the grid size (needed for 3×3) |
| Reward | −(α · queue + β · waiting time) over the intersection's incoming lanes; **D:** additional −λ · spillback term |
| Initial values | α = 1.0, β = 0.05, λ = 1.0, γ = 0.95, learning rate 1e-3, batch 64, replay buffer 50 000, target network update every 500 steps, ε from 1.0 to 0.05 over the first 60 % of episodes |
| Tuning | initial values may be adjusted using validation seeds only |
| Training budget | at most 150 episodes per variant (one episode = one 3600-s run, scenario and seed sampled from the training set) |
| Checkpoint selection | best mean validation performance; the chosen model is frozen before any test run |

### 7.6 Explainable decisions

Every DQN decision is written to a decision log with the values it was based on. `analysis/explain.py` turns each row into a short sentence, for example: "East queue 14 vs North 6; predicted East demand rising; downstream road has capacity; phase East–West kept." The explanation is generated from the logged input values, not from a model-interpretation method.

Decision log columns: `time, intersection_id, phase_before, action, phase_after, queues, predicted_demand, neighbour_queues, downstream_occupancy`.

---

## 8. Evaluation protocol

1. All six controllers are run on all seven scenarios and all five test seeds (210 runs on the 2×2 network).
2. Results are reported as mean ± standard deviation over the test seeds, per scenario.
3. The ablation compares `dqn_a` → `dqn_b` → `dqn_c` → `dqn_d`, so the contribution of each addition is visible.
4. Primary metrics: average travel time, average waiting time, average queue. Secondary: throughput, spillback samples, teleports.
5. Prediction quality: MAE and RMSE of the GRU, Persistence and Historical Average.
6. Results on low-load scenarios (`low`, `normal`) are reported next to the congested scenarios. Conclusions are not drawn from `peak` alone.
7. Test seeds are used once per frozen model. No tuning on test seeds.
8. If the 3×3 experiment runs, it uses the same protocol with the baselines and the best DQN variants.

---

## 9. Interfaces between team members

| Interface | Provider → Consumer | Specification |
|---|---|---|
| Traffic CSV | Hammad → Hanzala, Nooreza | Section 6.2 |
| Scenario command | Hammad → all | `--scenario <name> --seed <int> --grid <2\|3>` in every script |
| Route generator | Hammad → all | `simulation/make_scenarios.py` (Section 7.2) |
| Batch runner | Hammad → all | `evaluation/run_batch.py` runs controllers over scenarios and seed ranges and stores per-run files under `results/runs/` |
| Forecast | Hanzala → Hammad | `predict(history) -> (32,)` (Section 7.3) |
| Environment | Hammad → Hanzala | `TrafficEnv(scenario, seed, grid, use_pred, use_neighbor, use_spill)` with `reset()` and `step(action)` returning state, reward, done and info; the state layout is documented in `control/env.py` |
| Decision log | Hammad, Hanzala → Nooreza | Section 7.6 |
| Results | all → Nooreza | `results/run_summary.csv` (Section 6.3) |

An interface changes only through a Pull Request approved by every affected member. Until a provider delivers, the consumer works against the format with a small sample file.

---

## 10. Day-by-day plan (13 – 25 December)

Each task lists its output file or command. A task is done when it is pushed to the owner's branch and its output can be reproduced with the stated command.

### Day 1 — Sunday 13 December: foundation

| Member | Tasks |
|---|---|
| **Hammad** | Commit `simulation/README.md` and the `.gitignore` clean-up. Write `simulation/make_network.py --grid 2` so that signals exist only at A0, A1, B0, B1, and verify with `getIDList()`. Re-run Fixed-Time on `normal` and confirm the result matches the previous 12-signal run (waiting time ≈ 22.5 s). Run MaxPressure on `low`, `normal`, `high`. Delete the empty tripinfo file. |
| **Hanzala** | Set up the environment (Python 3.11.9, SUMO 1.29.0, repository, branch `hanzala-prediction`). Run `evaluation/run_fixedtime.py --scenario normal` locally. Write `prediction/dataset.py` that turns a traffic CSV into windows of shape `(12, 32, 4)` with a 6-sample mean target; test it on the existing `traffic_data_fixed_time_normal.csv`. |
| **Nooreza** | Create `requirements.txt` and the root `README.md` (description, objectives, folder structure, setup, how to run). Create the Streamlit skeleton `dashboard/app.py` that plots queue over time from a traffic CSV. Start `docs/papers_comparison.md` (Section 14). Branch `nooreza-dashboard`. |
| **End of day** | All three can run the baseline locally; all branches pushed; the 4-signal network exists. |

### Day 2 — Monday 14 December: scenarios and preprocessing

| Member | Tasks |
|---|---|
| **Hammad** | `simulation/make_scenarios.py` for all seven scenarios with per-seed route files; `simulation/SCENARIOS.md` with exact parameters. Add the 10-s decision interval to MaxPressure (Section 7.4). |
| **Hanzala** | `prediction/preprocess.py`: normalisation from training seeds only, split by seed. Implement Persistence and Historical Average baselines and evaluate them on the existing CSVs. |
| **Nooreza** | Finish `docs/papers_comparison.md`. Dashboard: monitoring view (vehicle count and queue per intersection). |
| **End of day** | Scenario generator working for all seven scenarios; baselines for prediction defined. |

### Day 3 — Tuesday 15 December: data collection

| Member | Tasks |
|---|---|
| **Hammad** | `evaluation/run_batch.py` (morning, so others can start). Add `grid`, `spillback_samples` to `run_summary.csv`. Verify generated vehicles reach their destinations with 0 teleports in all scenarios. |
| **Hanzala** | Collect training data: Fixed-Time and MaxPressure, all scenarios, seeds 1–10. |
| **Nooreza** | Collect training data: Fixed-Time and MaxPressure, all scenarios, seeds 11–20. Start `analysis/compare_results.py` (mean ± std tables and bar charts from `run_summary.csv`). |
| **End of day** | Training data for seeds 1–20 stored on the team drive and listed in `docs/DATA.md`. |

### Day 4 — Wednesday 16 December: environment and GRU v1

| Member | Tasks |
|---|---|
| **Hammad** | `control/env.py` v1: `reset`, `step`, state, reward, 10-s decisions, safety layer. Sanity test: a "never switch early" policy reproduces Fixed-Time-like behaviour. |
| **Hanzala** | Train GRU v1 on seeds 1–20; compare with Persistence and Historical Average on validation seeds. |
| **Nooreza** | Collect validation data (seeds 21–25) in the morning, then run Fixed-Time and MaxPressure on test seeds 101–105 for all scenarios. Dashboard: comparison view from `run_summary.csv`. |
| **End of day** | Environment v1 runs; GRU v1 result table; baseline test-seed results available. |

### Day 5 — Thursday 17 December: prediction interface and neighbour features

| Member | Tasks |
|---|---|
| **Hammad** | Neighbour-queue features and downstream occupancy in `env.py`; spillback metric in the evaluation scripts; document the state layout. |
| **Hanzala** | Tune the GRU on validation seeds, then deliver `prediction/predict.py` with the fixed interface. Start `control/dqn_agent.py` (shared-parameter DQN, replay buffer, target network). |
| **Nooreza** | `analysis/explain.py` (decision row → sentence). Dashboard: prediction view (reads predictions from a CSV). |
| **End of day** | `predict()` works; environment has neighbour and occupancy features. |

### Day 6 — Friday 18 December: DQN-A training starts, 3×3 preparation

| Member | Tasks |
|---|---|
| **Hammad** | 3×3 network and scenario support; zero-padding in `env.py`; 3×3 baselines (Fixed-Time, MaxPressure) on test seeds; decision-log writer. |
| **Hanzala** | `control/train_dqn.py`; start DQN-A training on the 2×2 network. |
| **Nooreza** | `docs/METHODOLOGY.md` (draft: network, scenarios, controllers, metrics). Dashboard: decisions view using a sample decision log. |
| **End of day** | DQN-A training is running and logging learning curves. |

### Day 7 — Saturday 19 December: Checkpoint 1

| Member | Tasks |
|---|---|
| **Hammad** | `evaluation/run_experiments.py`: runs any controller (including a saved DQN model) over scenarios and seeds and appends to `run_summary.csv`. |
| **Hanzala** | Continue DQN-A training; evaluate intermediate checkpoints on validation seeds. |
| **Nooreza** | Dashboard: performance view. Prepare the checkpoint material (baseline table, GRU table, learning curve). |
| **Checkpoint 1** | Baselines on test seeds (2×2), GRU table against Persistence and Historical Average, DQN-A learning curve. Each member explains their part to the other two. |

### Day 8 — Sunday 20 December: go / no-go gate

| Member | Tasks |
|---|---|
| **Hammad** | Integrate `predict()` into the environment (`use_pred`) and verify that predictions use only past data. |
| **Hanzala** | Freeze the best DQN-A checkpoint and evaluate it on **validation** seeds. |
| **Nooreza** | Dashboard: decisions view with a real decision log. Create the `docs/RESULTS.md` skeleton. |
| **Gate** | DQN-A passes if its average waiting time is lower than Fixed-Time on validation seeds for both `peak` and `sudden_surge`. If it passes, the plan continues and the 3×3 experiment stays active. If it fails, Plan B starts (Section 13) and the 3×3 experiment becomes optional. |

### Day 9 — Monday 21 December: variants B and C

| Member | Tasks |
|---|---|
| **Hammad** | Complete and test the three flags (`use_pred`, `use_neighbor`, `use_spill`); check state sizes and zero-padding on both grid sizes. |
| **Hanzala** | Train DQN-B. |
| **Nooreza** | Train DQN-C using `train_dqn.py` on her laptop. Prepare ablation chart templates. |
| **End of day** | DQN-B and DQN-C training complete or running. |

### Day 10 — Tuesday 22 December: variant D

| Member | Tasks |
|---|---|
| **Hammad** | Spillback penalty in the reward; finalise the decision-log fields; dry-run `run_experiments.py` on one seed. |
| **Hanzala** | Evaluate DQN-B on validation seeds; train DQN-D. |
| **Nooreza** | Evaluate DQN-C on validation seeds; connect the decision log to the dashboard. |
| **End of day** | All four DQN models trained; model selection finished on validation seeds. |

### Day 11 — Wednesday 23 December: final experiments

| Member | Tasks |
|---|---|
| **Hammad** | Freeze all models. Launch the full test (6 controllers × 7 scenarios × 5 seeds). Runs are split across laptops by controller. |
| **Hanzala** | Evaluate DQN-D; final GRU MAE/RMSE table on test seeds; write `docs/PREDICTION.md`. |
| **Nooreza** | Monitor the runs; build the ablation tables and charts from `run_summary.csv`. |
| **End of day** | `run_summary.csv` contains all 210 test runs. |

### Day 12 — Thursday 24 December: 3×3 test and results

| Member | Tasks |
|---|---|
| **Hammad** | Run the 3×3 test (baselines and best DQN variants) if the gate was passed. Check results for invalid runs (teleports > 0). |
| **Hanzala** | Review the control results; add the DQN description to `docs/METHODOLOGY.md`. |
| **Nooreza** | Finish the dashboard; write `docs/RESULTS.md` (tables, charts, limitations); write the demo script. |
| **End of day** | Final numbers for 2×2 (and 3×3 if applicable) are in `docs/RESULTS.md`. |

### Day 13 — Friday 25 December: code freeze

| Member | Tasks |
|---|---|
| **Hammad** | Final check that every command in the READMEs reproduces its result; tag release `v1.0`. |
| **Hanzala** | Final check of the prediction and control code and documentation. |
| **Nooreza** | Full demo rehearsal (live SUMO simulation, dashboard, results). |
| **End of day** | Code freeze. The repository contains code, results and instructions; the demo has been rehearsed with all three members. |

**26 – 30 December:** reserve. Allowed work: re-runs of failed experiments, bug fixes, README corrections and demo rehearsal. New features are not allowed.

---

## 11. Dependencies and critical path

| Needed by | Needs | Provided by | Latest delivery |
|---|---|---|---|
| Data collection (Hanzala, Nooreza) | scenario generator and batch runner | Hammad | Day 2 evening / Day 3 morning |
| GRU training | training data (seeds 1–20) and validation data (21–25) | Hanzala, Nooreza | Day 3 / Day 4 morning |
| DQN training | environment v1 | Hammad | Day 4 |
| DQN-B | `predict()` and `use_pred` | Hanzala, Hammad | Day 5 / Day 8 |
| DQN-C, DQN-D | neighbour features, spillback reward | Hammad | Day 5 / Day 10 |
| Final test | all models frozen | all | Day 10 |
| 3×3 test | 3×3 network, gate passed | Hammad | Day 6 / Day 8 |

**Critical path:** scenario generator → data collection → GRU → `predict()` → DQN-B and later variants. In parallel: environment → DQN-A → gate. A delay on either path is raised in the daily check-in.

When a task is blocked, the consumer works on the agreed format with a sample file; the provider's delivery date above takes priority over other work.

---

## 12. Team workflow

- **Branches:** `hammad-sim` (Hammad), `hanzala-prediction` (Hanzala), `nooreza-dashboard` (Nooreza). Integration into `main` is through Pull Requests reviewed by at least one other member.
- **Commits:** frequent, with meaningful messages (for example `feat:`, `fix:`, `docs:`).
- **Daily routine:** a short check-in each day. Each member states what was completed, what is blocked, and what is planned next. Work is pushed by the end of the day.
- **Daily tracking:** one GitHub Issue per day with a checklist per member, closed at the end of the day. Unfinished items are carried over and flagged.
- **Understanding rule:** every member can explain, in two sentences, the purpose of the code they commit, whether written by hand or generated with a tool.
- **Test seeds** (101–105) are never used for training or tuning.
- **Every result** is stored with its controller, scenario, grid and seed in `run_summary.csv`.
- **Shared formats** (Section 9) and root files change only with the agreement of all three members.

---

## 13. Risks and fallback plan

| Risk | Effect | Mitigation |
|---|---|---|
| DQN does not learn or is unstable | Variants B–D cannot be compared | Gate on Day 8. Plan B below |
| GRU does not beat Persistence | Prediction claim is weak | Scenarios contain real trends (ramps, surge). If it still fails, report the result as measured |
| Prediction or neighbour information does not improve the DQN | Hypothesis not supported | A valid result: report when it helps and when it does not |
| Congested scenarios make all controllers similar | Differences not visible | Moderate-load scenarios are included and reported |
| Training takes too long | Delay of variants | Headless SUMO, 150-episode cap, training split across laptops, overnight runs |
| 3×3 does not fit in time | Second experiment incomplete | Day 8 gate; reported as a limitation |
| One member's day is overloaded or blocked | Delay for the others | Interfaces are fixed so work continues on sample files; Nooreza can run batch jobs and DQN variants |

**Plan B (if the gate fails):** the controller becomes *prediction-aware MaxPressure*, where the pressure of a phase uses predicted incoming counts in place of current counts. The ablation becomes MaxPressure → + prediction → + neighbour queues → + spillback term. Fixed-Time and MaxPressure results remain unchanged, and the reason for the DQN failure is analysed in `docs/RESULTS.md`.

---

## 14. Related work

| Paper | Topic | Relevance to this project |
|---|---|---|
| STGCN (Yu et al., 2018) | Spatio-temporal graph convolution for traffic forecasting | Concept of a separate forecasting module. STGCN is not implemented here |
| PressLight (Wei et al., 2019) | Reinforcement learning with state and reward based on Max Pressure | Pressure-based state and reward ideas; MaxPressure baseline |
| CoLight (Wei et al., 2019) | Graph attention between neighbouring intersections | Idea of using neighbour information; this project uses simple neighbour-queue features instead of attention |
| PRLight (2023) | Prediction-assisted reinforcement learning for signal control | Closest related work. Prediction-assisted control is therefore not claimed as new here |

The detailed comparison (problem, method, contribution and usefulness for this project) is maintained in `docs/papers_comparison.md`. Statements about the papers in the final results document are checked against the papers themselves.

---

## 15. Version log

| Version | Date | Change |
|---|---|---|
| 1.0 | 13 December 2026 | First agreed version |
| 1.1 | 20 December 2026 | sudden_surge peak demand 3600 → 4800 veh/h (1800 vehicles per run); spillback threshold 0.8 → 0.3 |