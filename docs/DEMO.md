# Demo script

About 10 minutes. Each member explains their own part (ROADMAP Section 12,
understanding rule).

## Before the demo

```bash
git checkout master
git pull origin master
python prediction/export_predictions.py
```

- `prediction/gru_v1.pth` and `control/checkpoints/dqn_a_best.pth` are on the
  demo laptop (they are not in Git).
- Start `streamlit run dashboard/app.py` in one terminal and keep a second one
  ready for the live simulation.
- Run the live demo once on the same laptop the day before.

## 1. Idea (1 min) - Hammad

- Fixed signal timings ignore the traffic on the road.
- We built a closed loop in SUMO: Predict -> Decide -> Act.
- Question: do traffic prediction and neighbour information make a DQN signal
  controller better?

## 2. Simulation and setup (1 min) - Hammad

- 2x2 grid, four signals, seven traffic scenarios.
- Seeds: training 1-20, validation 21-25, test 101-105. Test seeds were never
  used for training or tuning.
- A safety layer enforces 10-60 s green and a yellow on every switch.

## 3. Live simulation (2 min) - Hammad

```bash
python control/demo_gui.py --controller dqn_a --scenario sudden_surge
```

- Zoom out until all four intersections are visible; set Delay to 100-200 ms.
- Say what to watch: queues building up and the signal switching.
- The full run is long. Show one or two minutes, then continue with the next
  part and leave the window running.
- If SUMO does not start: show the Decisions page instead.

## 4. Prediction (2 min) - Hanzala

- Input: the last 2 minutes of 32 lanes. Output: vehicles per lane for the next
  60 s.
- Dashboard, Prediction page: predicted against actual.
- Validation MAE: GRU 0.476, Historical Average 0.675, Persistence 0.925.

## 5. Controller and dashboard (3 min) - Nooreza

- DQN decides every 10 s: keep the phase or switch.
- Variants: A current traffic, B adds prediction, C adds neighbour queues.
- Pages: Performance, Ablation, Decisions (each decision as a sentence).

Average waiting time on the test seeds, seven scenarios:

| Fixed-Time | MaxPressure | DQN-A | DQN-B | DQN-C |
|---:|---:|---:|---:|---:|
| 26.26 s | 9.91 s | 9.34 s | 9.52 s | 9.52 s |

- All DQN variants are far better than Fixed-Time.
- DQN-A has a lower waiting time than MaxPressure, but not a lower travel time
  (65.41 s against 65.04 s).
- Prediction and neighbour information did not improve on DQN-A.

## 6. Limitations (1 min) - Nooreza

- Simulation only, 2x2 grid; the 3x3 experiment was not carried out.
- 5 test seeds per scenario, and each DQN variant was trained once.
- DQN-D results are not included.

## Questions to prepare (everyone)

**Why DQN if MaxPressure is so close?**
MaxPressure is a strong rule-based method on a small grid. DQN-A lowers waiting
time against it, not travel time. Our contribution is the controlled comparison.

**Why did prediction not help, although the GRU is accurate?**
Our results do not show why. A possible reason is that the current queues
already carry most of what is needed on short roads, but we did not test this.
The GRU was also trained on Fixed-Time and MaxPressure traffic, and its
accuracy under DQN control was not measured.

**Why separate test seeds?**
So that the reported results come from traffic the models were not chosen on.

**What is the state, action and reward?**
State: vehicle count and queue per incoming lane, current phase, elapsed green
time, plus the variant's extra inputs. Action: keep or switch. Reward: minus the
queue and 0.05 x waiting time.