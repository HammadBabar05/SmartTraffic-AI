
# SmartTraffic-AI

**Intelligent Traffic Congestion Prediction and Signal Optimization**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![SUMO](https://img.shields.io/badge/SUMO-Simulation-green)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Overview

Most traffic signals operate using fixed timings or react only to traffic currently present at an intersection. SmartTraffic-AI explores whether predicting upcoming traffic conditions can help traffic signal controllers make better decisions.

The project combines traffic forecasting, reinforcement learning, and SUMO traffic simulation.

Its three main objectives are:

1. **Predict:** Forecast short-term traffic conditions using a Spatio-Temporal Graph Convolutional Network (STGCN).
2. **Optimize:** Use a Deep Q-Network (DQN) agent with a Max-Pressure-style reward to select traffic signal phases.
3. **Evaluate:** Compare signal control performance with and without predicted traffic information.

The main hypothesis is that traffic prediction can improve intelligent traffic signal optimization.

## Project Approach

### Experiment 1: Traffic Prediction Benchmark

Evaluate the following prediction approaches using the public PeMSD7 traffic dataset:

- Historical Average (HA)
- Long Short-Term Memory (LSTM)
- Spatio-Temporal Graph Convolutional Network (STGCN)

### Experiment 2: SUMO-Based Traffic Signal Optimization

- Generate traffic data using a custom SUMO road network.
- Train the traffic prediction model on generated data.
- Integrate predicted traffic information into the RL agent's state.
- Compare conventional and learning-based signal control methods.

The two experiments are kept separate because public dataset sensors do not directly map to the custom SUMO network.

## Features and Implementation Status

| Feature | Status |
|---|---|
| Traffic prediction benchmark: HA, LSTM, STGCN | Planned |
| SUMO traffic simulation | In Development |
| FixedTime and MaxPressure baselines | Planned |
| DQN agent with pressure-based reward | Planned |
| Prediction-augmented DQN | Planned |
| Prediction ablation study | Planned |
| Streamlit traffic dashboard | Prototype Available |

## Technology Stack

- Python 3.10 or 3.11
- PyTorch
- SUMO and TraCI
- SUMO-RL
- Stable-Baselines3
- Pandas and NumPy
- Matplotlib
- Streamlit
- Plotly

Model training may be performed using Google Colab.

## Repository Structure

```text
SmartTraffic-AI/
│
├── dashboard/
│   ├── app.py
│   └── sample_traffic.csv
│
├── data/
│   └── datasets and generated traffic data
│
├── docs/
│   ├── ResearchPapers/
│   └── research_comparison.md
│
├── notebooks/
│   └── experiments and Colab notebooks
│
├── prediction/
│   └── traffic prediction models
│
├── results/
│   └── evaluation metrics and plots
│
├── rl/
│   └── reinforcement learning and signal control
│
├── requirements.txt
└── README.md
```

## Getting Started

### 1. Prerequisites

Install:

- Python 3.10 or 3.11
- Git
- SUMO (required for traffic simulation experiments)

SUMO installation guide: https://sumo.dlr.de/docs/Installing/index.html

### 2. Clone the Repository

```bash
git clone https://github.com/HammadBabar05/SmartTraffic-AI.git
cd SmartTraffic-AI
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the Dashboard

From the project root directory:

```bash
streamlit run dashboard/app.py
```

The dashboard will be available at:

```text
http://localhost:8501
```

The current dashboard prototype generates sample traffic data for demonstration when no sample CSV is present.

## Dashboard

The Streamlit dashboard provides:

- Vehicle count monitoring
- Queued vehicle metrics
- Average traffic speed
- Average waiting time
- Intersection selection
- Traffic volume trend visualization
- Traffic data table

The dashboard currently uses demonstration data. Integration with actual SUMO simulation output is part of the project development.

## Evaluation

| Experiment | Compared Methods | Metrics |
|---|---|---|
| Traffic Prediction | HA, LSTM, STGCN | MAE, RMSE, MAPE |
| Signal Optimization | FixedTime, MaxPressure, DQN, DQN + Prediction | Average Travel Time, Queue Length, Throughput |

## Research Foundation

The project draws on research in traffic forecasting and intelligent signal control:

1. STGCN (2018) – Spatio-temporal traffic forecasting.
2. PressLight (2019) – Max-Pressure-based reinforcement learning.
3. CoLight (2019) – Network-level cooperation for traffic signal control.
4. PRLight (2023) – Predictive reinforcement learning for traffic signal control.

A detailed research comparison is available in `docs/research_comparison.md`.

## Limitations

- Traffic simulation is performed using SUMO rather than live city traffic feeds.
- The current dashboard uses sample data for demonstration.
- Prediction and reinforcement learning integration is still under development.
- Final performance conclusions will be reported after experiments are completed.

## Team Responsibilities

| Team Member | Responsibilities |
|---|---|
| Hammad | SUMO simulation, network setup, evaluation and baselines |
| Hanzala | Traffic prediction models and notebooks |
| Noreeza | Dashboard, documentation and project configuration |

## Results

Experimental results will be added after model training, simulation and evaluation are completed.

## Project Status

**Currently in development.**

SmartTraffic-AI aims to investigate how predicted traffic conditions can improve reinforcement learning-based traffic signal optimization.
