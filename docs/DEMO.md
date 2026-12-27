# Demo script (draft)

About 10 minutes. Each member explains their own part (ROADMAP Section 12,
understanding rule). Numbers are read from docs/RESULTS.md, not from memory.

## 1. Idea (1 min)
- Fixed-time signals ignore the traffic. MaxPressure and DQN react to current queues only.
- The project builds a closed loop Predict -> Decide -> Act in SUMO: a GRU predicts the
  next 60 s, a DQN signal controller uses current traffic, predicted traffic and
  neighbouring intersections.
- Question: does prediction and neighbour information reduce waiting time, travel time and
  queue compared with Fixed-Time, MaxPressure and a DQN with current traffic only?

## 2. Setup (1 min)
- 2x2 SUMO grid, signals at the four inner intersections, 7 scenarios.
- Seeds: training 1-20, validation 21-25, test 101-105 (test is never used for tuning).
- Controllers: fixed_time, max_pressure, dqn_a, dqn_b, dqn_c, dqn_d.

## 3. Live simulation (3 min)
- [Command to run one scenario live: confirm with Hammad.]
- Show one scenario, for example sudden_surge, and say what to watch: queues at the four
  intersections and when the signal switches.
- Backup if SUMO does not start: show a saved decision log in the Decisions page.

## 4. Dashboard (3 min)
- Comparison: seed split dropdown (training, validation, test), mean +/- std.
- Performance: metric choice, change versus Fixed-Time in percent.
- Decisions: each 10-second decision with a sentence built only from logged values.
- Prediction: predicted vs actual vehicle count with MAE and RMSE [real file: confirm with Hanzala].
- Ablation: dqn_a -> dqn_d, with the change from the previous variant.

## 5. Results (2 min)
- Read the tables in docs/RESULTS.md: baselines, the DQN-A gate, GRU table, ablation.
- Say results as measured, including where a variant gives no improvement.
- Test seeds are shown as final reporting only.

## 6. Limitations (1 min)
- Simulation only, 2x2 grid, 5 seeds per scenario, so spreads rest on few runs.
- 3x3 experiment: [state as done or not done, after confirming with Hammad].

## Before the demo
- git pull on the branch, venv active, SUMO works, streamlit run dashboard/app.py opens.
- prediction/gru_v1.pth and the dqn_*_best.pth files are on the laptop (not in Git).
- results/run_summary.csv contains the rows shown in RESULTS.md.
