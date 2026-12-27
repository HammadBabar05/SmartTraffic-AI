"""Ablation view (ROADMAP Day 9): dqn_a -> dqn_b -> dqn_c -> dqn_d.

Reads results/run_summary.csv. Shows each variant per scenario next to the
Fixed-Time and MaxPressure baselines, and how much each addition changed the
result compared with the previous variant. Variants without runs are listed
as "not run yet", so the page can be used before all models exist.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

SUMMARY_FILE = Path(__file__).resolve().parent.parent.parent / "results" / "run_summary.csv"
SCENARIOS = ["low", "normal", "high", "peak", "morning_peak", "sudden_surge", "imbalance"]
BASELINES = ["fixed_time", "max_pressure"]
CHAIN = ["dqn_a", "dqn_b", "dqn_c", "dqn_d"]
ADDS = {
    "dqn_a": "DQN, current traffic only",
    "dqn_b": "adds predicted demand",
    "dqn_c": "adds neighbour queues",
    "dqn_d": "adds downstream occupancy and spillback penalty",
}
SPLITS = {
    "Validation seeds 21-25": range(21, 26),
    "Test seeds 101-105 (final reporting only)": range(101, 106),
}
METRICS = {
    "avg_waiting_time_s": ("Average waiting time (s)", True),
    "avg_travel_time_s": ("Average travel time (s)", True),
    "avg_queue_per_step": ("Average queue (vehicles)", True),
    "throughput_3600s": ("Throughput (vehicles in 3600 s)", False),
    "spillback_samples": ("Spillback samples", True),
}

st.set_page_config(page_title="Ablation view", layout="wide")
st.title("Ablation View")
st.caption("DQN-A to DQN-D: what each addition changes, next to the baselines.")

if not SUMMARY_FILE.exists():
    st.error("results/run_summary.csv not found.")
    st.stop()

df = pd.read_csv(SUMMARY_FILE, encoding="utf-8-sig")
df = df[df["grid"] == 2]

split_name = st.selectbox("Seed split", list(SPLITS))
seeds = list(SPLITS[split_name])
if split_name.startswith("Test"):
    st.info(
        "Test seeds are for final reporting only. "
        "Never use them to tune or select a model."
    )
metric = st.radio("Metric", list(METRICS), format_func=lambda m: METRICS[m][0], horizontal=True)
label, lower_better = METRICS[metric]

view = df[df["seed"].isin(seeds)]
present = [c for c in BASELINES + CHAIN if c in set(view["controller"])]
missing = [c for c in CHAIN if c not in present]

st.subheader("Variants")
for c in CHAIN:
    status = "results available" if c in present else "not run yet"
    st.write(f"**{c}**: {ADDS[c]} ({status})")

if not any(c in present for c in CHAIN):
    st.info(
        "No DQN results in results/run_summary.csv for this split yet. "
        "The ablation appears here as soon as dqn_a to dqn_d rows are added."
    )
if not present:
    st.stop()

scenarios = [s for s in SCENARIOS if s in set(view["scenario"])]
counts = view.groupby(["scenario", "controller"]).size().unstack().reindex(scenarios)[present]
if counts.ne(len(seeds)).any().any() or counts.isna().any().any():
    st.warning(f"Some cells have fewer than {len(seeds)} runs (one per seed). Averages use fewer seeds there.")
if "teleports" in view.columns and (view["teleports"] > 0).any():
    st.error(f"{int((view['teleports'] > 0).sum())} run(s) have teleports > 0 and are not valid.")

mean = view.groupby(["scenario", "controller"])[metric].mean().unstack().reindex(scenarios)[present]

st.subheader(f"{label}: mean per scenario")
st.dataframe(mean.round(2))
st.bar_chart(mean)

steps = [(a, b) for a, b in zip(CHAIN, CHAIN[1:]) if a in present and b in present]
if steps:
    st.subheader("Change from the previous variant (%)")
    st.caption(
        "Positive means the added input helped "
        f"({'lower' if lower_better else 'higher'} {label.split(' (')[0].lower()})."
    )
    change = pd.DataFrame(index=mean.index)
    for a, b in steps:
        diff = (mean[a] - mean[b]) if lower_better else (mean[b] - mean[a])
        change[f"{a} -> {b}"] = (diff / mean[a] * 100).round(1)
    st.dataframe(change)
    st.caption("A negative or zero change is a valid result and is reported as measured.")
