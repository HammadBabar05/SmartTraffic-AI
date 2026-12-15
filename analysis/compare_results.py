
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


# Project paths
ROOT = Path(__file__).resolve().parent.parent
SUMMARY_FILE = ROOT / "results" / "run_summary.csv"
OUTPUT_DIR = ROOT / "analysis" / "outputs"

# Metrics to compare
METRICS = [
    "throughput_3600s",
    "avg_travel_time_s",
    "avg_waiting_time_s",
    "avg_queue_per_step",
    "teleports",
]

def main():
    if not SUMMARY_FILE.exists():
        raise FileNotFoundError(
            f"Summary file not found: {SUMMARY_FILE}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(SUMMARY_FILE)

    required = ["controller", "scenario", "seed"] + METRICS
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df = df.dropna(subset=["controller", "scenario", "seed"])

    # Calculate mean and standard deviation
    summary = (
        df.groupby(["scenario", "controller"])[METRICS]
        .agg(["mean", "std"])
        .round(2)
    )

    print("\nMEAN ± STANDARD DEVIATION")
    print(summary)

    # Save comparison table
    summary.to_csv(OUTPUT_DIR / "comparison_summary.csv")

    # Generate one chart per metric
    for metric in METRICS:
        chart_data = (
            df.groupby(["scenario", "controller"])[metric]
            .mean()
            .unstack()
        )

        ax = chart_data.plot(
            kind="bar",
            figsize=(10, 6),
            title=f"{metric} Comparison",
        )

        ax.set_xlabel("Traffic Scenario")
        ax.set_ylabel(metric)
        ax.legend(title="Controller")
        plt.xticks(rotation=0)
        plt.tight_layout()

        plt.savefig(OUTPUT_DIR / f"{metric}_comparison.png")
        plt.close()

    print("\nComparison completed!")
    print(f"Output saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
