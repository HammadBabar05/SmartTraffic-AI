import argparse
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

# Seed protocol (ROADMAP Section 7.2). The default split is "train", so
# running the script without arguments gives the same output as before.
SPLITS = {
    "train": {"seeds": range(1, 21), "label": "Seeds 1-20", "suffix": ""},
    "val": {"seeds": range(21, 26), "label": "Seeds 21-25 validation", "suffix": "_val"},
    "test": {"seeds": range(101, 106), "label": "Seeds 101-105 test", "suffix": "_test"},
}
ORDER = ["fixed_time", "max_pressure", "dqn_a", "dqn_b", "dqn_c", "dqn_d"]
SCENARIOS = 7


def main():
    parser = argparse.ArgumentParser(description="Compare controllers from run_summary.csv.")
    parser.add_argument("--split", choices=list(SPLITS), default="train",
                        help="seed split to summarise (default: train)")
    args = parser.parse_args()
    split = SPLITS[args.split]
    seeds = list(split["seeds"])
    suffix = split["suffix"]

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

    # Only the chosen split on the 2x2 grid; the seed-42 records are excluded.
    df = df[df["seed"].isin(seeds) & (df["grid"] == 2)].copy()

    # A controller is compared only when it has every scenario x seed run of the
    # split; incomplete ones are named and left out.
    expected = len(seeds) * SCENARIOS
    runs = df.drop_duplicates(["controller", "scenario", "seed"]).groupby("controller").size()
    if len(df) != runs.sum():
        raise ValueError("run_summary.csv has duplicate runs for this split.")
    complete = [c for c in ORDER if runs.get(c, 0) == expected]
    for name in runs.index:
        if name not in complete:
            print(f"Skipped {name}: {runs[name]} of {expected} runs")
    if not complete:
        raise ValueError(f"No controller has all {expected} runs for {split['label']}.")
    df = df[df["controller"].isin(complete)].copy()
    df["controller"] = pd.Categorical(df["controller"], categories=complete, ordered=True)

    summary = (
        df.groupby(["scenario", "controller"], observed=True)[METRICS]
        .agg(["mean", "std"])
        .round(2)
    )

    print(f"\nMEAN +/- STANDARD DEVIATION ({split['label']})")
    print(summary)

    summary.to_csv(OUTPUT_DIR / f"comparison_summary{suffix}.csv")

    for metric in METRICS:
        chart_data = (
            df.groupby(["scenario", "controller"], observed=True)[metric]
            .mean()
            .unstack()
        )

        ax = chart_data.plot(
            kind="bar",
            figsize=(10, 6),
            title=f"{metric} Comparison ({split['label']}, Grid 2)",
        )
        ax.set_xlabel("Traffic Scenario")
        ax.set_ylabel(metric)
        ax.legend(title="Controller")
        plt.xticks(rotation=0)
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / f"{metric}_comparison{suffix}.png")
        plt.close()

    print("\nComparison completed!")
    print(f"Split: {args.split} | Records used: {len(df)}")
    print(f"Output saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()