<div align="center">

# 🚦 SmartTraffic-AI

### Prediction-Augmented Reinforcement Learning for Traffic Signal Control

*Forecast congestion with STGCN. Optimize signals with a DQN agent. Simulated and evaluated in SUMO.*

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-Deep%20Learning-EE4C2C?logo=pytorch&logoColor=white)
![SUMO](https://img.shields.io/badge/SUMO-Traffic%20Simulation-green)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

</div>

---

## 📌 Overview

Most traffic signals run on fixed timings or react only to the traffic that is *already* at the intersection. **SmartTraffic-AI** asks a different question: *can a signal controller make better decisions if it also knows what traffic is about to arrive?*

The project combines two ideas into one closed loop:

1. **Predict** short-term traffic with a Spatio-Temporal Graph Convolutional Network (STGCN).
2. **Decide** signal phases with a Deep Q-Network (DQN) agent that uses a Max-Pressure-style reward (PressLight).
3. **Compare** the agent with and without the prediction (ablation study) to measure whether prediction actually helps.

> **Note:** The hypothesis "prediction improves signal control" is what this project *tests*. Results are reported honestly, whatever they turn out to be.

## 🧠 How It Works

```
 ┌──────────────────────────── Experiment 1 ────────────────────────────┐
 │  Public data (PeMSD7)  ──►  HA / LSTM / STGCN / ASTGCN  ──►  MAE, RMSE, MAPE │
 └───────────────────────────────────────────────────────────────────────┘

 ┌──────────────────────────── Experiment 2 ────────────────────────────┐
 │                                                                       │
 │   SUMO network ──► Lane counts (5-min bins) ──► Predictor (LSTM/STGCN)│
 │        ▲                    │                           │             │
 │        │                    ▼                           ▼             │
 │   Phase action  ◄──  DQN agent  ◄──  RL state: current + predicted    │
 └───────────────────────────────────────────────────────────────────────┘
```

- **Experiment 1** benchmarks prediction models on a public dataset.
- **Experiment 2** generates traffic data from our own SUMO network, trains the predictor on it, and feeds its output into the RL agent's state.

The two experiments are kept separate on purpose: sensors from a public dataset (California) do not map onto a SUMO network, so they cannot be connected directly.

## ✨ Features

| Priority | Feature | Status |
|---|---|---|
| Core | Prediction benchmark: HA, LSTM, STGCN | ⬜ Planned |
| Core | SUMO baselines: FixedTime, MaxPressure | ⬜ Planned |
| Core | DQN agent with pressure reward | ⬜ Planned |
| Core | Prediction-augmented DQN + ablation | ⬜ Planned |
| Core | Streamlit dashboard | ⬜ Planned |
| Extended | ASTGCN (attention) variant | ⬜ Planned |
| Extended | Lahore road network + mixed vehicle types | ⬜ Planned |
| Extended | MC Dropout uncertainty estimates | ⬜ Planned |
| Stretch | Multi-agent coordination (2 intersections) | ⬜ Planned |
| Stretch | Emergency vehicle priority demo | ⬜ Planned |
| Stretch | Rain / normal scenarios | ⬜ Planned |
| Stretch | Simple explainability plots | ⬜ Planned |

## 🛠️ Tech Stack

| Area | Tools |
|---|---|
| Language | Python |
| Deep learning | PyTorch |
| Simulation | SUMO, TraCI |
| Reinforcement learning | SUMO-RL, Stable-Baselines3 (DQN) |
| Data | Pandas, NumPy, scikit-learn |
| Road networks | OSMnx, SUMO netconvert |
| Dashboard | Streamlit, Plotly, Folium |
| Training | Google Colab (GPU), local CPU |
| Collaboration | Git, GitHub |

## 📁 Repository Structure

```
SmartTraffic-AI/
├── data/            # datasets and generated SUMO data (large files are git-ignored)
├── prediction/      # HA, LSTM, STGCN, ASTGCN models and training
├── rl/              # SUMO environment, baselines, DQN agent
├── dashboard/       # Streamlit app
├── notebooks/       # Colab notebooks and experiments
├── results/         # metrics, plots, ablation tables
├── docs/            # paper notes, report, presentation
└── README.md
```

## 🚀 Getting Started

> Setup instructions will be finalized as the project develops.

**Requirements**

- Python 3.10 or 3.11
- [SUMO](https://sumo.dlr.de) installed, with the `SUMO_HOME` environment variable set
- (Recommended) a Google account for Colab GPU training

```bash
# clone
git clone https://github.com/<your-username>/SmartTraffic-AI.git
cd SmartTraffic-AI

# create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows

# install dependencies (file will be added)
pip install -r requirements.txt
```

## 📊 Evaluation Plan

| Experiment | What is compared | Metrics |
|---|---|---|
| Prediction benchmark | HA, LSTM, STGCN, ASTGCN on public data | MAE, RMSE, MAPE at 15 / 30 / 45 min |
| Prediction on SUMO data | HA, LSTM, STGCN on our own simulated data | MAE, RMSE, MAPE at 5 / 10 / 15 min |
| Signal control | FixedTime, MaxPressure, DQN, DQN + prediction | Average travel time, queue length, throughput |

Each scenario (light, heavy, peak) is run with multiple random seeds, and test seeds differ from training seeds.

## 📈 Results

*Results will be added here once experiments are complete.*

## ⚠️ Scope and Limitations

- Traffic shown in the dashboard is **simulated** (SUMO), not live traffic.
- Road networks (including any Lahore network) come from OpenStreetMap; traffic demand is synthetic.
- Uncertainty estimates are not calibrated probabilities unless explicitly validated.

## 👥 Team

| Member | Focus |
|---|---|
| _Member A_ | Prediction models |
| _Member B_ | SUMO simulation and RL |
| _Member C_ | Data pipeline and dashboard |

## 📚 References

- Yu, B., Yin, H., Zhu, Z. *Spatio-Temporal Graph Convolutional Networks: A Deep Learning Framework for Traffic Forecasting.* IJCAI 2018.
- Wei, H., Chen, C., Zheng, G., Wu, K., Gayah, V., Xu, K., Li, Z. *PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network.* KDD 2019.
- Varaiya, P. *Max pressure control of a network of signalized intersections.* Transportation Research Part C, 2013.

---

<div align="center">
<sub>Semester project · Built with Python, PyTorch and SUMO</sub>
</div>
