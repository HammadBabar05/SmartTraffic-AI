# Traffic prediction (GRU)

The predictor tells the controller how many vehicles to expect on each incoming
lane during the next 60 s. Code is in `prediction/`.

## Data

- Source: Fixed-Time and MaxPressure runs in SUMO on the 2x2 network, all seven
  scenarios (see `docs/DATA.md`).
- One sample every 10 s for each of the 32 incoming lanes, with four features:
  vehicle count, queue, average speed and waiting time.
- Lanes are ordered alphabetically by lane id.
- Split by seed: training 1-20, validation 21-25, test 101-105. A window never
  crosses two runs.
- Each feature is normalised with the mean and standard deviation of the
  training seeds only (`prediction/normalizer.npz`).

## Input and target

- Input: the last 12 samples (2 minutes), shape (12, 32, 4).
- Target: for each lane, the mean vehicle count over the next 6 samples (60 s).

## Model

A 2-layer GRU with hidden size 128 and dropout 0.1, followed by a linear layer
of 64 units, ReLU, and an output of 32 values.

Training: MSE loss, Adam, learning rate 0.001, batch size 128, 20 epochs,
gradient clipping at 1.0, random seed 42. The epoch with the lowest validation
MAE is kept (`prediction/gru_v1.pth`).

## Baselines

- Persistence: the last observed vehicle count.
- Historical Average: the mean of the 12 input samples (a moving average).

## Results

Validation seeds 21-25, data from the Fixed-Time runs:

| Model | MAE | RMSE |
|---|---:|---:|
| Persistence | 0.9249 | 1.3787 |
| Historical Average | 0.6749 | 1.0183 |
| GRU v1 | 0.4758 | 0.7227 |

Test seeds 101-105, data from both controllers (24,770 windows):

| Model | MAE | RMSE |
|---|---:|---:|
| Persistence | 0.7817 | 1.1763 |
| Historical Average | 0.5750 | 0.8832 |
| GRU v1 | 0.4284 | 0.6522 |

The two tables use different data, so compare models within one table only.
Per-scenario values are in `docs/DATA.md`. Errors are in vehicles per lane.

## Use in the controller

`predict(history)` takes an array of shape (12, 32, 4) and returns 32 values.
With `use_pred=True` the environment keeps this history while the simulation
runs, and every intersection receives the predictions for its own 8 lanes.
During the first 120 s the oldest sample is repeated.

```bash
python prediction/export_predictions.py
```

writes `results/predictions.csv` for the dashboard.

## Limitations

- Simulated traffic from one 2x2 network only.
- The normaliser means were computed in 32-bit precision and some are
  inaccurate (see `docs/RESULTS.md`, Section 6).
- The model was trained on Fixed-Time and MaxPressure traffic. Its accuracy
  under DQN control was not measured.
- A better forecast did not improve signal control in this project
  (`docs/RESULTS.md`, Section 5).