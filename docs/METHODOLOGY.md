# Methodology

Project: Intelligent Traffic Congestion Prediction and Signal Optimization.
This document describes the network, scenarios, controllers and metrics. The
agreed plan is in docs/ROADMAP.md; exact scenario parameters are in
simulation/SCENARIOS.md. Results are reported only in docs/RESULTS.md.

## 1. Research question

Does adding short-term traffic prediction and neighbouring-intersection
information to a DQN signal controller reduce average travel time, waiting time
and queue length compared with Fixed-Time, MaxPressure and a DQN that uses
current traffic only?

The project does not claim a new algorithm. Prediction-assisted signal control
has been studied before (for example PRLight, 2023). The contribution is a
controlled comparison with an ablation study. Any result, positive or negative,
is reported as measured.

## 2. Simulation and network

- Simulator: SUMO 1.29.0, controlled through TraCI.
- Network: 2x2 grid, 200 m between intersections, 200 m external entry and exit
  roads, 2 lanes per road.
- Traffic signals only at the four inner intersections (A0, A1, B0, B1).
- Each signal has two green phases (North-South, East-West), each followed by a
  yellow phase. There are no separate left-turn phases.
- The conditional 3x3 experiment (ROADMAP Section 2) was not carried out.

Fixed-Time signal program (identical at all intersections):

| Phase | Meaning | Duration |
|---|---|---|
| 0 | North-South green | 42 s |
| 1 | North-South yellow | 3 s |
| 2 | East-West green | 42 s |
| 3 | East-West yellow | 3 s |

## 3. Scenarios and seeds

Seven scenarios, each generated per seed by
`simulation/make_scenarios.py --scenario <name> --seed <int> --grid <2|3>`.
A different seed produces different traffic, not only different driver
randomness.

| Scenario | Description | Total vehicles (2x2) |
|---|---|---:|
| low | constant 720 vehicles per hour | 720 |
| normal | constant 1200 vehicles per hour | 1200 |
| high | constant 2400 vehicles per hour | 2400 |
| peak | constant 4800 vehicles per hour (saturation test) | 4800 |
| morning_peak | demand rises to 2400 per hour in the middle of the hour | 1500 |
| sudden_surge | 1200 per hour, rising to 4800 per hour between minute 25 and minute 35 | 1800 |
| imbalance | 1500 per hour, 75 % of trips enter from the west | 1500 |

The time-varying scenarios are required: with constant demand there is no trend
for a predictor to learn. Low-load scenarios are reported next to the congested
ones, and conclusions are not drawn from `peak` alone.

Seed protocol:

| Purpose | Seeds |
|---|---|
| Training (GRU data, DQN training) | 1-20 |
| Validation (model selection, hyper-parameters, go/no-go gate) | 21-25 |
| Final test (never used for training or tuning) | 101-105 |

## 4. Prediction module (GRU)

- Sampling every 10 s at the 32 incoming lanes of the 2x2 network.
- Input: previous 12 samples (2 minutes), shape (12, 32, 4) with the features
  vehicle_count, queue, avg_speed and waiting_time.
- Target: mean vehicle_count of each approach over the next 6 samples (60 s).
- Training data: Fixed-Time and MaxPressure runs over all scenarios, seeds 1-20.
- Normalisation statistics come from training seeds only. Data are split by
  seed, never by time inside a run, and no future value enters an input window.
- Baselines: Persistence (last observed value) and Historical Average.
- Metrics: MAE and RMSE per scenario on validation and then test seeds.
- Interface: `predict(history) -> array of shape (32,)`.

The prediction claim is supported only if the GRU beats Persistence.

## 5. Controllers and ablation

| ID | Controller | Inputs |
|---|---|---|
| fixed_time | Fixed-Time | none |
| max_pressure | MaxPressure | current traffic |
| dqn_a | DQN | current traffic |
| dqn_b | DQN + prediction | A + predicted demand |
| dqn_c | DQN + prediction + neighbours | B + neighbour queues |
| dqn_d | DQN + prediction + neighbours + spillback | C + downstream occupancy and a spillback penalty in the reward |

MaxPressure: the pressure of a phase is the sum over its movements of
(vehicles on the incoming lane - vehicles on the outgoing lane); an outgoing
lane that leaves the network counts as 0. The phase with the higher pressure
receives green.

Decision rule shared by MaxPressure and all DQN controllers: a decision is taken
every 10 s (keep the current phase or switch). Minimum green is 10 s, maximum
green is 60 s (forced switch), and every switch passes through yellow. A safety
layer that does not depend on the learning algorithm enforces these rules, so
the comparison is fair.

DQN: one shared-parameter agent used by every intersection. Action 0 keeps the
current phase and action 1 switches. The state holds vehicle count and queue per
incoming lane, the current phase and the elapsed green time, plus the extra
inputs of the variant. Missing neighbours are zero-padded so the state size
depends only on the variant. The reward is -(alpha * queue + beta * waiting
time) over the incoming lanes, and variant D adds -lambda * a spillback term.
Values used: alpha 1.0, beta 0.05, gamma 0.95, learning rate 0.001, batch 64,
replay buffer 50 000, target update every 500 steps, hidden layers of 128 units.
Epsilon starts at 1.0, is multiplied by 0.95 after every episode and stops at
0.05. Each variant is trained once for 70 episodes, cycling through the seven
scenarios and training seeds 1-20.

For variant D, lambda is 5.0 (the roadmap's initial value was 1.0): for every
second and every outgoing internal lane with occupancy of 0.3 or more, 5.0 is
added to the term inside the brackets.

Model selection: every 10 episodes the model is scored by its mean reward on
`peak` and `sudden_surge`, validation seeds 21-25, and the best one is kept.
The chosen model is frozen before any test run.

## 6. Metrics

Identical for every controller; one row per run in `results/run_summary.csv`.

| Metric | Definition |
|---|---|
| Average travel time | mean trip duration over all vehicles (SUMO tripinfo) |
| Average waiting time | mean per-vehicle waiting time over all vehicles (SUMO tripinfo) |
| Average queue | halting vehicles summed over all incoming lanes of the controlled intersections, averaged over every simulation step (a network total, not a per-lane average) |
| Throughput | vehicles that reached their destination within the first 3600 s |
| Spillback samples | 10-s samples in which an internal lane has occupancy of 0.3 or more |
| Teleports | vehicles SUMO had to remove from a jam; must be 0 in a valid run |

A run lasts until the network is empty (cap 7200 s). Demand is inserted during
the first 3600 s.

## 7. Evaluation protocol

1. The plan is to run all six controllers on all seven scenarios and all five
   test seeds (210 runs on the 2x2 network).
2. Results are reported as mean and standard deviation over the test seeds, per
   scenario.
3. The ablation compares dqn_a, dqn_b, dqn_c and dqn_d in this order.
4. Primary metrics: average travel time, waiting time and queue. Secondary:
   throughput, spillback samples and teleports.
5. Test seeds are used once per frozen model and never for tuning.

## 8. Explainable decisions

Every DQN decision is written to a decision log with the values it was based on
(time, intersection, phase before and after, action, queues, predicted demand,
neighbour queues, downstream occupancy). `analysis/explain.py` turns each row
into a sentence using only the logged values. No model-interpretation method is
used.

## 9. Status

- Test runs on seeds 101-105 are complete for all six controllers (210 runs).
- A 10 s fixed-cycle check without AI was added afterwards
  (`evaluation/run_fixed_cycle.py`).
- Results and the conclusion are in `docs/RESULTS.md`; the predictor is
  described in `docs/PREDICTION.md`.