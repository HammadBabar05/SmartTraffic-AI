"""Performance view (ROADMAP Day 7): controllers compared from results/run_summary.csv.

Works for any controller present in the file (fixed_time, max_pressure and later
dqn_a ... dqn_d). Shows mean +/- standard deviation per scenario, the change
relative to Fixed-Time, run-count completeness and invalid runs (teleports > 0).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

SUMMARY_FILE = Path(__file__).resolve().parent.parent.parent / "results" / "run_summary.csv"
SCENARIOS = ["low", "normal", "high", "peak", "morning_peak", "sudden_surge", "imbalance"]
SPLITS = {
    "Validation seeds 21-25": range(21, 26),
    "Test seeds 101-105 (final reporting only)": range(101, 106),
    "Training seeds 1-20": range(1, 21),
}
# metric column -> (label, lower is better)
METRICS = {
    "avg_waiting_time_s": ("Average waiting time (s)", True),
    "avg_travel_time_s": ("Average travel time (s)", True),
    "avg_queue_per_step": ("Average queue (vehicles)", True),
    "throughput_3600s": ("Throughput (vehicles in 3600 s)", False),
    "spillback_samples": ("Spillback samples", True),
}
BASELINE = "fixed_time"

st.set_page_config(page_title="Performance view", layout="wide")
st.title("Controller Performance View")
st.caption("Mean and standard deviation over seeds, from results/run_summary.csv.")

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
if view.empty:
    st.info("No runs for this seed split yet.")
    st.stop()

controllers = sorted(view["controller"].unique(), key=lambda c: (c != BASELINE, c))
chosen = st.multiselect("Controllers", controllers, default=controllers)
view = view[view["controller"].isin(chosen)]
if view.empty:
    st.info("Choose at least one controller.")
    st.stop()

scenarios = [s for s in SCENARIOS if s in set(view["scenario"])]
st.caption(f"{len(view)} runs, {view['seed'].nunique()} seeds, 2x2 grid")

# Completeness: every scenario x controller should have one run per seed.
counts = view.groupby(["scenario", "controller"]).size().unstack().reindex(scenarios)
incomplete = counts.ne(len(seeds)).any().any() or counts.isna().any().any()
if incomplete:
    st.warning(
        f"Some scenario/controller cells do not have {len(seeds)} runs yet. "
        "Averages for those cells use fewer seeds."
    )
    with st.expander("Runs per scenario and controller"):
        st.dataframe(counts.fillna(0).astype(int))

if "teleports" in view.columns and (view["teleports"] > 0).any():
    n_bad = int((view["teleports"] > 0).sum())
    st.error(f"{n_bad} run(s) have teleports > 0 and are not valid.")

stats = view.groupby(["scenario", "controller"])[metric].agg(["mean", "std"])
mean = stats["mean"].unstack().reindex(scenarios)[chosen]
std = stats["std"].unstack().reindex(scenarios)[chosen]

st.subheader(f"{label}: mean ± std")
text = mean.copy().astype(object)
for s in mean.index:
    for c in mean.columns:
        m, d = mean.loc[s, c], std.loc[s, c]
        text.loc[s, c] = "-" if pd.isna(m) else f"{m:.2f} ± {0 if pd.isna(d) else d:.2f}"
st.dataframe(text)

st.subheader("Mean per scenario")
st.bar_chart(mean)

if BASELINE in mean.columns and len(mean.columns) > 1:
    st.subheader("Change versus Fixed-Time (%)")
    st.caption(
        "Positive means better than Fixed-Time "
        f"({'lower' if lower_better else 'higher'} {label.split(' (')[0].lower()})."
    )
    base = mean[BASELINE]
    change = pd.DataFrame(index=mean.index)
    for c in mean.columns:
        if c == BASELINE:
            continue
        diff = (base - mean[c]) if lower_better else (mean[c] - base)
        change[c] = (diff / base * 100).round(1)
    st.dataframe(change)

with st.expander("Markdown table (for checkpoint notes)"):
    header = "| Scenario | " + " | ".join(chosen) + " |"
    rule = "|---|" + "---:|" * len(chosen)
    rows = ["| " + s + " | " + " | ".join(text.loc[s, c] for c in chosen) + " |" for s in scenarios]
    st.code("\n".join([f"{label}, {split_name}", "", header, rule] + rows), language="markdown")
