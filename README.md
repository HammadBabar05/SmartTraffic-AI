# SmartTraffic-AI

**Traffic prediction with STGCN and RL-based signal optimization using SUMO**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![SUMO](https://img.shields.io/badge/SUMO-Simulation-green)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Overview

Most traffic signals run on fixed timings or react only to traffic that is already at the intersection. SmartTraffic-AI tests whether a signal controller makes better decisions when it also knows what traffic is about to arrive.

The project has three parts:

1. **Predict** short-term traffic with a Spatio-Temporal Graph Convolutional Network (STGCN).
2. **Decide** signal phases with a DQN agent that uses a Max-Pressure-style reward (PressLight).
3. **Compare** the agent with and without the prediction (ablation study).

The hypothesis that prediction improves signal control is what this project tests. Results will be reported as they are.

## Approach

- **Experiment 1:** benchmark HA, LSTM and STGCN on a public traffic dataset (PeMSD7).
- **Experiment 2:** generate traffic data from our own SUMO network, train the predictor on it, and feed its output into the RL agent's state.

The two experiments are kept separate because sensors from a public dataset do not map onto a SUMO network.

## Features

| Feature | Status |
|---|---|
| Prediction benchmark: HA, LSTM, STGCN | Planned |
| SUMO baselines: FixedTime, MaxPressure | Planned |
| DQN agent with pressure reward | Planned |
| Prediction-augmented DQN and ablation study | Planned |
| Streamlit dashboard | Planned |

## Tech Stack

Python, PyTorch, SUMO and TraCI, SUMO-RL, Stable-Baselines3, Pandas, NumPy, OSMnx, Streamlit, Plotly. Model training runs on Google Colab.

## Repository Structure

```
SmartTraffic-AI/
├── data/            datasets and generated SUMO data
├── prediction/      prediction models and training
├── rl/              SUMO environment, baselines, DQN agent
├── dashboard/       Streamlit app
├── notebooks/       Colab notebooks and experiments
├── results/         metrics, plots, ablation tables
└── docs/            paper notes, report, presentation
```

## Getting Started

Setup instructions will be added as the project develops. Requirements so far: Python 3.10 or 3.11 and [SUMO](https://sumo.dlr.de).

## Evaluation

| Experiment | Compared | Metrics |
|---|---|---|
| Prediction benchmark | HA, LSTM, STGCN | MAE, RMSE, MAPE |
| Signal control | FixedTime, MaxPressure, DQN, DQN + prediction | Average travel time, queue length, throughput |

## Results

To be added after experiments are complete.

## Limitations

Traffic in this project is simulated in SUMO. It is not live traffic data.

## Team

| Member | Focus |
|---|---|
| Member A | Prediction models |
| Member B | SUMO simulation and RL |
| Member C | Data pipeline and dashboard |

## References

- Yu, B., Yin, H., Zhu, Z. *Spatio-Temporal Graph Convolutional Networks: A Deep Learning Framework for Traffic Forecasting.* IJCAI 2018.
- Wei, H., et al. *PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network.* KDD 2019.
