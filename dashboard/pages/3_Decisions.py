"""Decisions view (ROADMAP Day 6): shows the DQN decision log with explanations.

Reads results/decision_log.csv (columns in ROADMAP Section 7.6):
    time, intersection_id, phase_before, action, phase_after,
    queues, predicted_demand, neighbour_queues, downstream_occupancy
Until a real log exists, the page shows clearly labelled demo rows.
Sentences come from analysis/explain.py (built from the logged values only).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from explain import explain_log  # noqa: E402

DEFAULT_FILE = ROOT / "results" / "decision_log.csv"
REQUIRED = ["time", "intersection_id", "phase_before", "action", "phase_after"]

st.set_page_config(page_title="Decisions view", layout="wide")
st.title("Signal Decisions View")
st.caption("Each row is one 10-second decision, explained from the logged values.")


def fmt(values):
    return ";".join(f"{d}:{v:g}" for d, v in zip("NESW", values))


def demo_log():
    rng = np.random.default_rng(1)
    rows = []
    for inter in ["A0", "A1", "B0", "B1"]:
        phase = 0
        for t in range(120, 400, 10):
            q = rng.integers(0, 16, 4)
            pred = np.clip(q + rng.integers(-3, 4, 4), 0, None)
            nb = rng.integers(0, 10, 4)
            occ = np.round(rng.uniform(0, 1, 4), 2)
            green_q = q[[0, 2]].sum() if phase == 0 else q[[1, 3]].sum()
            other_q = q[[1, 3]].sum() if phase == 0 else q[[0, 2]].sum()
            action = int(other_q > green_q + 4 and rng.random() < 0.8)
            after = (phase + 1) if action else phase
            rows.append({
                "time": t, "intersection_id": inter, "phase_before": phase,
                "action": action, "phase_after": after, "queues": fmt(q),
                "predicted_demand": fmt(pred), "neighbour_queues": fmt(nb),
                "downstream_occupancy": fmt(occ),
            })
            if action:
                phase = 2 if phase == 0 else 0
    return pd.DataFrame(rows)


uploaded = st.sidebar.file_uploader("Decision log CSV", type="csv")
if uploaded is not None:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
    source = "uploaded file"
elif DEFAULT_FILE.exists():
    df = pd.read_csv(DEFAULT_FILE, encoding="utf-8-sig")
    source = DEFAULT_FILE.name
else:
    df = demo_log()
    source = "DEMO DATA (results/decision_log.csv not found)"
    st.warning(
        "No decision log yet. Showing demo rows only. "
        "Put the real log in results/decision_log.csv or upload it in the sidebar."
    )

missing = [c for c in REQUIRED if c not in df.columns]
if missing:
    st.error(f"Missing columns in decision log: {missing}")
    st.stop()

st.caption(f"Source: {source} | {len(df)} decisions")

inter = st.sidebar.multiselect(
    "Intersection", sorted(df["intersection_id"].unique()),
    default=sorted(df["intersection_id"].unique()),
)
which = st.sidebar.radio("Decisions", ["All", "Switches only", "Keeps only"])
t_min, t_max = int(df["time"].min()), int(df["time"].max())
if t_min < t_max:
    t_from, t_to = st.sidebar.slider("Time (s)", t_min, t_max, (t_min, t_max))
else:
    t_from, t_to = t_min, t_max

view = df[df["intersection_id"].isin(inter) & df["time"].between(t_from, t_to)]
if which == "Switches only":
    view = view[view["action"] == 1]
elif which == "Keeps only":
    view = view[view["action"] == 0]

if view.empty:
    st.info("No decisions match these filters.")
    st.stop()

view = explain_log(view)

c1, c2, c3 = st.columns(3)
c1.metric("Decisions shown", len(view))
c2.metric("Switches", int((view["action"] == 1).sum()))
c3.metric("Switch rate", f"{(view['action'] == 1).mean() * 100:.0f}%")

st.subheader("Switches per intersection")
st.bar_chart(view[view["action"] == 1].groupby("intersection_id").size())

st.subheader("Decision explanations")
st.dataframe(
    view[["time", "intersection_id", "action", "explanation"]],
    hide_index=True,
)
