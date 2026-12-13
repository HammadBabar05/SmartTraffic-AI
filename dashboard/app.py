
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# Page configuration
st.set_page_config(
    page_title="SmartTraffic-AI Dashboard",
    page_icon="🚦",
    layout="wide"
)

st.title("🚦 SmartTraffic-AI")
st.subheader("Intelligent Traffic Congestion Prediction and Signal Optimization")
st.write("Monitor traffic conditions across simulated road intersections.")

# CSV file location
DATA_FILE = Path(__file__).parent / "sample_traffic.csv"

# Create sample CSV if it does not exist
if not DATA_FILE.exists():
    rows = []

    for time in range(0, 60, 5):
        for intersection in ["A0", "A1", "B0", "B1"]:
            for approach in ["North", "South", "East", "West"]:
                base = 10 + (time // 5) + (ord(intersection[0]) - 65) * 3
                vehicle_count = base + ["North", "South", "East", "West"].index(approach) * 2

                rows.append({
                    "time": time,
                    "intersection_id": intersection,
                    "approach": approach,
                    "vehicle_count": vehicle_count,
                    "queue": max(0, vehicle_count // 3),
                    "avg_speed": max(5, 40 - vehicle_count * 0.5),
                    "waiting_time": vehicle_count * 1.5
                })

    pd.DataFrame(rows).to_csv(DATA_FILE, index=False)

# Load traffic data
df = pd.read_csv(DATA_FILE)

# Validate required columns
required_columns = [
    "time",
    "intersection_id",
    "approach",
    "vehicle_count",
    "queue",
    "avg_speed",
    "waiting_time"
]

if not all(column in df.columns for column in required_columns):
    st.error("CSV file does not match the required traffic data schema.")
    st.stop()

# Sidebar filters
st.sidebar.header("Dashboard Filters")

intersections = ["All"] + sorted(df["intersection_id"].unique().tolist())

selected_intersection = st.sidebar.selectbox(
    "Select Intersection",
    intersections
)

if selected_intersection != "All":
    filtered_df = df[df["intersection_id"] == selected_intersection]
else:
    filtered_df = df.copy()

# Latest traffic snapshot
latest_time = filtered_df["time"].max()
latest_data = filtered_df[filtered_df["time"] == latest_time]

# Key performance indicators
col1, col2, col3, col4 = st.columns(4)

col1.metric("Vehicles", int(latest_data["vehicle_count"].sum()))
col2.metric("Queued Vehicles", int(latest_data["queue"].sum()))
col3.metric("Average Speed", f"{latest_data['avg_speed'].mean():.1f} m/s")
col4.metric("Average Waiting", f"{latest_data['waiting_time'].mean():.1f} sec")

st.divider()

# Traffic trend chart
st.subheader("Traffic Volume Over Time")

traffic_chart = px.line(
    filtered_df.groupby(
        ["time", "intersection_id"], as_index=False
    )["vehicle_count"].sum(),
    x="time",
    y="vehicle_count",
    color="intersection_id",
    markers=True,
    title="Vehicle Count by Intersection"
)

traffic_chart.update_layout(
    xaxis_title="Time (seconds)",
    yaxis_title="Number of Vehicles",
    legend_title="Intersection"
)

st.plotly_chart(traffic_chart, use_container_width=True)

# Traffic data table
st.subheader("Traffic Data")
st.dataframe(filtered_df, use_container_width=True)

st.caption("SmartTraffic-AI | Simulated traffic data for demonstration.")
