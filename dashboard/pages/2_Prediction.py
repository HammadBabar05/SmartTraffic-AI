"""Prediction view (ROADMAP Day 5): reads GRU predictions from a CSV.

Expected CSV columns (one row per approach per prediction time):
    time             simulation time of the prediction (s)
    intersection_id  A0, A1, B0, B1
    approach         incoming lane id, for example A1A0_0
    predicted_count  predicted mean vehicle_count for the next 60 s
    actual_count     (optional) observed mean vehicle_count over those 60 s
    model            (optional) gru / persistence / historical_average

Until the real predictions exist, the page shows clearly labelled demo data.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

DEFAULT_FILE = Path(__file__).resolve().parent.parent.parent / "results" / "predictions.csv"
REQUIRED = ["time", "intersection_id", "approach", "predicted_count"]

st.set_page_config(page_title="Prediction view", layout="wide")
st.title("Traffic Prediction View")
st.caption("Predicted vs observed vehicle count per approach (next 60 s).")


def demo_data():
    rng = np.random.default_rng(0)
    times = np.arange(120, 3600, 10)
    rows = []
    for inter in ["A0", "A1"]:
        for lane in ["N_0", "E_0"]:
            base = 5 + 4 * np.sin(times / 600 + (lane == "E_0"))
            actual = np.clip(base + rng.normal(0, 0.6, len(times)), 0, None)
            predicted = np.clip(actual + rng.normal(0, 0.8, len(times)), 0, None)
            for t, a, p in zip(times, actual, predicted):
                rows.append((t, inter, f"{inter}{lane}", p, a, "demo"))
    return pd.DataFrame(
        rows,
        columns=REQUIRED + ["actual_count", "model"],
    )


uploaded = st.sidebar.file_uploader("Predictions CSV", type="csv")
if uploaded is not None:
    df = pd.read_csv(uploaded, encoding="utf-8-sig")
    source = "uploaded file"
elif DEFAULT_FILE.exists():
    df = pd.read_csv(DEFAULT_FILE, encoding="utf-8-sig")
    source = str(DEFAULT_FILE.name)
else:
    df = demo_data()
    source = "DEMO DATA (results/predictions.csv not found)"
    st.warning(
        "No predictions file yet. Showing demo data only. "
        "Put the GRU output in results/predictions.csv or upload it in the sidebar."
    )

missing = [c for c in REQUIRED if c not in df.columns]
if missing:
    st.error(f"Missing columns in predictions CSV: {missing}")
    st.stop()

has_actual = "actual_count" in df.columns
has_model = "model" in df.columns
st.caption(f"Source: {source} | {len(df)} rows")

col1, col2, col3 = st.columns(3)
inter = col1.selectbox("Intersection", sorted(df["intersection_id"].unique()))
sub = df[df["intersection_id"] == inter]
lane = col2.selectbox("Approach", sorted(sub["approach"].unique()))
sub = sub[sub["approach"] == lane]
if has_model:
    model = col3.selectbox("Model", sorted(sub["model"].dropna().unique()))
    sub = sub[sub["model"] == model]

sub = sub.sort_values("time").set_index("time")
columns = ["predicted_count"] + (["actual_count"] if has_actual else [])
st.subheader(f"{lane} at {inter}")
st.line_chart(sub[columns])

if has_actual and sub["actual_count"].notna().any():
    err = (sub["predicted_count"] - sub["actual_count"]).dropna()
    m1, m2 = st.columns(2)
    m1.metric("MAE (this approach)", f"{err.abs().mean():.2f}")
    m2.metric("RMSE (this approach)", f"{np.sqrt((err ** 2).mean()):.2f}")
else:
    st.info("No actual_count column, so error metrics are not shown.")

with st.expander("Show data"):
    st.dataframe(sub.reset_index())
