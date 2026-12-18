from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_FILE = ROOT / "results" / "run_summary.csv"
OUTPUT_DIR = ROOT / "analysis" / "outputs"

METRICS = [
    "throughput_3600s",
    "avg_travel_time_s",
    "avg_waiting_time_s",
    "avg_queue_per_step",
    "teleports",
]


def main():
    if not SUMMARY_FILE.exists():
        raise FileNotFoundError(f"Summary file not found: {SUMMARY_FILE}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(SUMMARY_FILE)

    required = ["controller", "scenario", "seed", "grid"] + METRICS
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df = df.dropna(subset=["controller", "scenario", "seed", "grid"])
    df["seed"] = pd.to_numeric(df["seed"], errors="coerce")
    df["grid"] = pd.to_numeric(df["grid"], errors="coerce")

    # Day 3 experimental dataset only; exclude the two seed-42 records.
    df = df[df["seed"].between(1, 20) & (df["grid"] == 2)].copy()

    if len(df) != 280:
        raise ValueError(
            f"Expected 280 Day 3 records, found {len(df)}. "
            "Check the summary before generating comparisons."
        )

    counts = df.groupby("seed").size()
    if not (counts == 14).all() or len(counts) != 20:
        raise ValueError("Each seed must have exactly 14 experiment records.")

    summary = (
        df.groupby(["scenario", "controller"])[METRICS]
        .agg(["mean", "std"])
        .round(2)
    )

    print("\nDAY 3 MEAN +/- STANDARD DEVIATION")
    print(summary)

    summary.to_csv(OUTPUT_DIR / "comparison_summary.csv")

    for metric in METRICS:
        chart_data = (
            df.groupby(["scenario", "controller"])[metric]
            .mean()
            .unstack()
        )

        ax = chart_data.plot(
            kind="bar",
            figsize=(10, 6),
            title=f"{metric} Comparison (Seeds 1-20, Grid 2)",
        )
        ax.set_xlabel("Traffic Scenario")
        ax.set_ylabel(metric)
        ax.legend(title="Controller")
        plt.xticks(rotation=0)
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / f"{metric}_comparison.png")
        plt.close()

    print("\nComparison completed!")
    print(f"Records used: {len(df)}")
    print(f"Output saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
