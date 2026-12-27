"""Write results/predictions.csv for the dashboard's Prediction page.

    python prediction/export_predictions.py                      # peak, seed 101
    python prediction/export_predictions.py --scenario sudden_surge

Runs one MaxPressure simulation, then predicts every window of it with the
trained GRU and the two baselines, next to what really happened.
"""
import argparse
import glob
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prediction.dataset import build_windows, load_traffic_csv  # noqa: E402
from prediction.inference import TrafficPredictor  # noqa: E402


def intersection_of(lane):
    """Lane 'A1A0_0' goes from A1 into A0 (ids look like <from><to>_<index>)."""
    edge = lane.rsplit("_", 1)[0]
    for tls in ("A0", "A1", "B0", "B1"):
        if edge.endswith(tls):
            return tls
    raise ValueError(f"Unknown lane id: {lane}")


def run(script, *args):
    subprocess.run([sys.executable, os.path.join(ROOT, *script.split("/")), *args], check=True)


def main():
    p = argparse.ArgumentParser(description="Export GRU predictions for the dashboard")
    p.add_argument("--scenario", default="peak")
    p.add_argument("--seed", type=int, default=101)
    p.add_argument("--out", default=os.path.join(ROOT, "results", "predictions.csv"))
    args = p.parse_args()

    predictor = TrafficPredictor(
        ckpt_path=os.path.join(ROOT, "prediction", "gru_v1.pth"),
        norm_path=os.path.join(ROOT, "prediction", "normalizer.npz"), device="cpu")

    route = os.path.join(ROOT, "simulation", "routes", f"{args.scenario}_seed{args.seed}.rou.xml")
    if not os.path.exists(route):
        run("simulation/make_scenarios.py", "--scenario", args.scenario, "--seed", str(args.seed))

    with tempfile.TemporaryDirectory() as tmp:
        run("evaluation/run_maxpressure.py", "--scenario", args.scenario,
            "--seed", str(args.seed), "--results-dir", tmp)
        traffic = glob.glob(os.path.join(tmp, "**", "traffic_data_*.csv"), recursive=True)[0]
        tensor, lanes = load_traffic_csv(traffic)
        times = np.sort(pd.read_csv(traffic, encoding="utf-8-sig")["time"].unique())

    x, actual = build_windows(tensor)
    predictions = {
        "gru": np.maximum(predictor.predict(x), 0.0),
        "persistence": x[:, -1, :, 0],
        "historical_average": x[..., 0].mean(axis=1),
    }
    rows = []
    for model, values in predictions.items():
        for i in range(len(x)):
            t = times[i + x.shape[1] - 1]           # time of the last input sample
            for j, lane in enumerate(lanes):
                rows.append((t, intersection_of(lane), lane, round(float(values[i, j]), 3),
                             round(float(actual[i, j]), 3), model))
    out = pd.DataFrame(rows, columns=["time", "intersection_id", "approach",
                                      "predicted_count", "actual_count", "model"])
    out.to_csv(args.out, index=False)
    for model, g in out.groupby("model"):
        print(f"{model:20s} MAE {(g.predicted_count - g.actual_count).abs().mean():.3f}")
    print(f"Wrote {len(out)} rows to {args.out}")


if __name__ == "__main__":
    main()
