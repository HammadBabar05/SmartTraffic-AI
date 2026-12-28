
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

# Dashboard heading
st.title("🚦 SmartTraffic-AI")
st.subheader(
    "Intelligent Traffic Congestion Prediction and Signal Optimization"
)
st.write("Monitor traffic conditions across simulated road intersections.")

# Actual SUMO traffic CSV
DATA_FILE = (
    Path(__file__).parent.parent
    / "results"
    / "traffic_data_fixed_time_normal.csv"
)

# Check CSV availability
if not DATA_FILE.exists():
    st.error(f"Traffic data file not found: {DATA_FILE}")
    st.stop()

# Load CSV
df = pd.read_csv(DATA_FILE)

# Required columns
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

# Prepare numeric data
numeric_columns = [
    "time",
    "vehicle_count",
    "queue",
    "avg_speed",
    "waiting_time"
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

df = df.dropna(subset=required_columns).copy()

if df.empty:
    st.error("No valid traffic records found in the CSV.")
    st.stop()

df["intersection_id"] = df["intersection_id"].astype(str)
df["approach"] = df["approach"].astype(str)

# Sidebar filters
st.sidebar.header("Dashboard Filters")

intersections = ["All"] + sorted(
    df["intersection_id"].unique().tolist()
)

selected_intersection = st.sidebar.selectbox(
    "Select Intersection",
    intersections
)

if selected_intersection == "All":
    filtered_df = df.copy()
else:
    filtered_df = df[
        df["intersection_id"] == selected_intersection
    ].copy()

# Calculate latest simulation snapshot
latest_time = filtered_df["time"].max()

latest_data = filtered_df[
    filtered_df["time"] == latest_time
]

# Find latest active vehicle snapshot
vehicle_by_time = (
    filtered_df.groupby("time")["vehicle_count"].sum()
)

active_vehicle_times = vehicle_by_time[
    vehicle_by_time > 0
]

if not active_vehicle_times.empty:
    latest_vehicle_time = active_vehicle_times.index.max()
    latest_vehicle_data = filtered_df[
        filtered_df["time"] == latest_vehicle_time
    ]
else:
    latest_vehicle_time = latest_time
    latest_vehicle_data = latest_data

# Find latest active queue snapshot
queue_by_time = filtered_df.groupby("time")["queue"].sum()

active_queue_times = queue_by_time[
    queue_by_time > 0
]

if not active_queue_times.empty:
    latest_queue_time = active_queue_times.index.max()
    latest_queue_data = filtered_df[
        filtered_df["time"] == latest_queue_time
    ]
else:
    latest_queue_time = latest_time
    latest_queue_data = latest_data

# Latest simulation overview
st.divider()
st.header("Latest Simulation Overview")

st.caption(
    f"Latest snapshot with traffic present: {latest_vehicle_time:.0f} seconds "
    f"(the run ends at {latest_time:.0f} seconds, when the network is empty)"
)

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Vehicle Count",
    int(latest_vehicle_data["vehicle_count"].sum())
)

col2.metric(
    "Queued Vehicles",
    int(latest_vehicle_data["queue"].sum())
)

col3.metric(
    "Average Speed",
    f"{latest_vehicle_data['avg_speed'].mean():.2f} m/s"
)

col4.metric(
    "Average Waiting Time",
    f"{latest_vehicle_data['waiting_time'].mean():.2f} sec"
)

st.divider()

# Latest vehicle count by intersection
st.header("Latest Vehicle Count by Intersection")

st.caption(
    f"Latest snapshot with vehicles: {latest_vehicle_time:.0f} seconds"
)

vehicle_summary = (
    latest_vehicle_data.groupby("intersection_id", as_index=False)
    ["vehicle_count"].sum()
)

vehicle_chart = px.bar(
    vehicle_summary,
    x="intersection_id",
    y="vehicle_count",
    color="intersection_id",
    text="vehicle_count",
    title="Vehicle Count at Each Intersection",
    category_orders={
        "intersection_id": sorted(df["intersection_id"].unique())
    },
    labels={
        "intersection_id": "Intersection",
        "vehicle_count": "Number of Vehicles"
    }
)

vehicle_chart.update_traces(textposition="outside")
vehicle_chart.update_layout(
    yaxis_range=[
        0,
        max(1, vehicle_summary["vehicle_count"].max() + 2)
    ],
    showlegend=False
)

st.plotly_chart(vehicle_chart, use_container_width=True)

# Latest queue by intersection
st.header("Latest Queue Monitoring")

queue_summary = (
    latest_queue_data.groupby("intersection_id", as_index=False)
    ["queue"].sum()
)

queue_chart = px.bar(
    queue_summary,
    x="intersection_id",
    y="queue",
    color="intersection_id",
    text="queue",
    title="Queue Length at Each Intersection",
    category_orders={
        "intersection_id": sorted(df["intersection_id"].unique())
    },
    labels={
        "intersection_id": "Intersection",
        "queue": "Queued Vehicles"
    }
)

queue_chart.update_traces(textposition="outside")
queue_chart.update_layout(
    yaxis_range=[
        0,
        max(1, queue_summary["queue"].max() + 2)
    ],
    showlegend=False
)

st.plotly_chart(queue_chart, use_container_width=True)

st.divider()

# Latest active vehicle snapshot
st.header("Latest Active Traffic Snapshot")

st.caption(
    f"Most recent timestamp with vehicles present: "
    f"{latest_vehicle_time:.0f} seconds"
)

active_vehicle_summary = (
    latest_vehicle_data.groupby("intersection_id", as_index=False)
    ["vehicle_count"].sum()
)

active_vehicle_chart = px.bar(
    active_vehicle_summary,
    x="intersection_id",
    y="vehicle_count",
    color="intersection_id",
    text="vehicle_count",
    title="Vehicle Count During Latest Active Traffic",
    labels={
        "intersection_id": "Intersection",
        "vehicle_count": "Number of Vehicles"
    }
)

active_vehicle_chart.update_traces(textposition="outside")
active_vehicle_chart.update_layout(showlegend=False)

st.plotly_chart(
    active_vehicle_chart,
    use_container_width=True
)

# Latest active queue snapshot
st.subheader("Latest Active Queue Snapshot")

st.caption(
    f"Most recent timestamp with a non-zero queue: "
    f"{latest_queue_time:.0f} seconds"
)

active_queue_summary = (
    latest_queue_data.groupby("intersection_id", as_index=False)
    ["queue"].sum()
)

active_queue_chart = px.bar(
    active_queue_summary,
    x="intersection_id",
    y="queue",
    color="intersection_id",
    text="queue",
    title="Queue Length During Latest Active Queue",
    labels={
        "intersection_id": "Intersection",
        "queue": "Queued Vehicles"
    }
)

active_queue_chart.update_traces(textposition="outside")
active_queue_chart.update_layout(showlegend=False)

st.plotly_chart(
    active_queue_chart,
    use_container_width=True
)

st.divider()

# Vehicle count over time
st.header("Traffic Volume Over Time")

traffic_trend = (
    filtered_df.groupby(
        ["time", "intersection_id"],
        as_index=False
    )["vehicle_count"].sum()
)

traffic_chart = px.line(
    traffic_trend,
    x="time",
    y="vehicle_count",
    color="intersection_id",
    markers=True,
    title="Vehicle Count by Intersection Over Time"
)

traffic_chart.update_layout(
    xaxis_title="Time (seconds)",
    yaxis_title="Number of Vehicles",
    legend_title="Intersection"
)

st.plotly_chart(
    traffic_chart,
    use_container_width=True
)

# Queue over time
st.header("Queue Length Over Time")

queue_trend = (
    filtered_df.groupby(
        ["time", "intersection_id"],
        as_index=False
    )["queue"].sum()
)

queue_time_chart = px.line(
    queue_trend,
    x="time",
    y="queue",
    color="intersection_id",
    markers=True,
    title="Queue Length by Intersection Over Time"
)

queue_time_chart.update_layout(
    xaxis_title="Time (seconds)",
    yaxis_title="Queued Vehicles",
    legend_title="Intersection"
)

st.plotly_chart(
    queue_time_chart,
    use_container_width=True
)

# Detailed traffic records
st.header("Traffic Data")

st.dataframe(
    filtered_df.sort_values(
        ["time", "intersection_id", "approach"]
    ),
    use_container_width=True
)

st.caption(
    "SmartTraffic-AI | Actual SUMO simulation traffic data."
)

# ============================================================
# CONTROLLER COMPARISON VIEW
# ============================================================

st.divider()
st.title("Controller Performance Comparison")
st.write(
    "Compare Fixed-Time, MaxPressure and the DQN controllers "
    "across different traffic scenarios."
)

COMPARISON_FILE = (
    Path(__file__).parent.parent
    / "results"
    / "run_summary.csv"
)

# Seed protocol (ROADMAP Section 7.2)
COMPARISON_SPLITS = {
    "Training seeds 1-20": range(1, 21),
    "Validation seeds 21-25": range(21, 26),
    "Test seeds 101-105 (final reporting only)": range(101, 106),
}
COMPARISON_METRICS = [
    "throughput_3600s",
    "avg_travel_time_s",
    "avg_waiting_time_s",
    "avg_queue_per_step",
    "teleports",
]

if not COMPARISON_FILE.exists():
    st.warning("results/run_summary.csv not found.")
else:
    try:
        selected_split = st.selectbox(
            "Seed split",
            list(COMPARISON_SPLITS),
            index=2,
            key="comparison_split"
        )

        if selected_split.startswith("Test"):
            st.info(
                "Test seeds are for final reporting only. "
                "Never use them to tune or select a model."
            )

        summary_df = pd.read_csv(COMPARISON_FILE)
        summary_df = summary_df[
            summary_df["seed"].isin(list(COMPARISON_SPLITS[selected_split]))
            & (summary_df["grid"] == 2)
        ]

        if summary_df.empty:
            st.info("No runs for this seed split in results/run_summary.csv yet.")
            st.stop()

        st.caption(
            f"{len(summary_df)} runs over {summary_df['seed'].nunique()} seeds "
            "(2x2 grid), from results/run_summary.csv"
        )

        comparison_df = (
            summary_df
            .groupby(["scenario", "controller"])[COMPARISON_METRICS]
            .agg(["mean", "std"])
        )

        # Flatten multi-level column names
        comparison_df.columns = [
            f"{metric}_{statistic}"
            for metric, statistic in comparison_df.columns
        ]

        comparison_df = comparison_df.reset_index()

        # Scenario filter
        available_scenarios = sorted(
            comparison_df["scenario"].dropna().unique().tolist()
        )

        selected_scenarios = st.multiselect(
            "Select Traffic Scenarios",
            available_scenarios,
            default=available_scenarios,
            key="comparison_scenarios"
        )

        comparison_filtered = comparison_df[
            comparison_df["scenario"].isin(selected_scenarios)
        ].copy()

        if comparison_filtered.empty:
            st.info("Select at least one traffic scenario.")
        else:
            # Mean performance overview
            st.subheader("Mean Performance Overview")

            metric1, metric2, metric3, metric4 = st.columns(4)

            fixed_data = comparison_filtered[
                comparison_filtered["controller"] == "fixed_time"
            ]

            max_data = comparison_filtered[
                comparison_filtered["controller"] == "max_pressure"
            ]

            if not fixed_data.empty and not max_data.empty:
                metric1.metric(
                    "Fixed-Time Avg Travel Time",
                    f"{fixed_data['avg_travel_time_s_mean'].mean():.2f} s"
                )

                metric2.metric(
                    "MaxPressure Avg Travel Time",
                    f"{max_data['avg_travel_time_s_mean'].mean():.2f} s"
                )

                metric3.metric(
                    "Fixed-Time Avg Waiting",
                    f"{fixed_data['avg_waiting_time_s_mean'].mean():.2f} s"
                )

                metric4.metric(
                    "MaxPressure Avg Waiting",
                    f"{max_data['avg_waiting_time_s_mean'].mean():.2f} s"
                )

            st.divider()

            # Metric selector
            st.subheader("Performance Comparison")

            metric_options = {
                "Throughput": "throughput_3600s",
                "Average Travel Time": "avg_travel_time_s",
                "Average Waiting Time": "avg_waiting_time_s",
                "Average Queue": "avg_queue_per_step",
                "Teleports": "teleports"
            }

            selected_metric_label = st.selectbox(
                "Select Metric",
                list(metric_options.keys()),
                key="comparison_metric"
            )

            selected_metric = metric_options[selected_metric_label]

            # Mean comparison chart with standard deviation
            chart = px.bar(
                comparison_filtered,
                x="scenario",
                y=f"{selected_metric}_mean",
                color="controller",
                barmode="group",
                error_y=f"{selected_metric}_std",
                text=f"{selected_metric}_mean",
                title=f"{selected_metric_label} by controller",
                labels={
                    "scenario": "Traffic Scenario",
                    f"{selected_metric}_mean": selected_metric_label,
                    "controller": "Controller"
                },
                category_orders={
                    "controller": ["fixed_time", "max_pressure", "dqn_a", "dqn_b", "dqn_c", "dqn_d"]
                }
            )

            chart.update_traces(
                texttemplate="%{text:.2f}",
                textposition="outside"
            )

            chart.update_layout(
                legend_title="Controller",
                xaxis_title="Traffic Scenario",
                yaxis_title=selected_metric_label
            )

            st.plotly_chart(chart, use_container_width=True)

            st.divider()

            # Detailed comparison table
            st.subheader("Mean ± Standard Deviation")

            display_columns = [
                "scenario",
                "controller",
                "throughput_3600s_mean",
                "throughput_3600s_std",
                "avg_travel_time_s_mean",
                "avg_travel_time_s_std",
                "avg_waiting_time_s_mean",
                "avg_waiting_time_s_std",
                "avg_queue_per_step_mean",
                "avg_queue_per_step_std",
                "teleports_mean",
                "teleports_std"
            ]

            st.dataframe(
                comparison_filtered[display_columns].round(2),
                use_container_width=True,
                hide_index=True
            )

    except Exception as error:
        st.error(f"Could not load comparison data: {error}")
