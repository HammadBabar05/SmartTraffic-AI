import os
import argparse
import numpy as np
import pandas as pd
from prediction.dataset import load_traffic_csv, build_windows
from prediction.preprocess import load_seed_splits, SeedNormalizer
from prediction.models import (
    persistence_predict,
    historical_average_predict,
    compute_metrics,
)


def generate_dummy_csv(out_path: str, seed: int = 1, base_demand: float = 6.0):
    """
    Generates a synthetic 3600 s (360 steps x 10 s) CSV adhering strictly to Section 6.2
    so baseline evaluation can be verified before Hammad's batch runs arrive.
    """
    rng = np.random.default_rng(seed)
    intersections = ["A0", "A1", "B0", "B1"]
    lanes_per_int = 8
    rows = []

    for step in range(360):
        t = step * 10
        # Simulate morning-peak style wave + random arrivals
        wave = base_demand * (1.0 + 0.5 * np.sin(2 * np.pi * step / 180.0))
        for inter in intersections:
            for l_idx in range(lanes_per_int):
                approach = f"{inter}_in_{l_idx}"
                veh = max(0, int(rng.poisson(wave)))
                queue = min(veh, int(veh * rng.uniform(0.2, 0.7)))
                avg_speed = 13.89 if veh == 0 else float(np.clip(13.89 - 0.6 * queue + rng.normal(0, 0.5), 0.0, 13.89))
                waiting_time = float(queue * rng.uniform(5.0, 25.0))
                rows.append((t, inter, approach, veh, queue, round(avg_speed, 2), round(waiting_time, 2)))

    df = pd.DataFrame(
        rows,
        columns=["time", "intersection_id", "approach", "vehicle_count", "queue", "avg_speed", "waiting_time"],
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    df.to_csv(out_path, index=False)


def evaluate_array(X_raw: np.ndarray, y_true: np.ndarray, label: str):
    pers_pred = persistence_predict(X_raw)
    ha_pred = historical_average_predict(X_raw)

    pers_metrics = compute_metrics(y_true, pers_pred)
    ha_metrics = compute_metrics(y_true, ha_pred)

    print(
        f"[{label:<22}] "
        f"Persistence -> MAE: {pers_metrics['MAE']:.4f}, RMSE: {pers_metrics['RMSE']:.4f} | "
        f"HA -> MAE: {ha_metrics['MAE']:.4f}, RMSE: {ha_metrics['RMSE']:.4f}"
    )


def main():
    parser = argparse.ArgumentParser(description="Evaluate Persistence and HA baselines on SUMO traffic CSVs.")
    parser.add_argument("--data-dir", type=str, default="data", help="Directory containing traffic_data_*.csv files")
    parser.add_argument("--demo", action="store_true", help="Run verification on temporary synthetic seed CSVs")
    args = parser.parse_args()

    if args.demo:
        demo_dir = os.path.join("data", "_demo_seeds")
        generate_dummy_csv(os.path.join(demo_dir, "traffic_data_fixed_time_morning_peak_seed1.csv"), seed=1, base_demand=5.0)
        generate_dummy_csv(os.path.join(demo_dir, "traffic_data_fixed_time_morning_peak_seed21.csv"), seed=21, base_demand=5.5)
        generate_dummy_csv(os.path.join(demo_dir, "traffic_data_fixed_time_sudden_surge_seed22.csv"), seed=22, base_demand=7.0)
        target_dir = demo_dir
        print("Running in --demo mode using temporary synthetic SUMO CSVs...\n")
    else:
        target_dir = args.data_dir

    splits = load_seed_splits(target_dir)
    print(f"Loaded windows -> Train: {len(splits['train']['X'])}, Val: {len(splits['val']['X'])}, Test: {len(splits['test']['X'])}")

    if len(splits["train"]["X"]) > 0:
        norm = SeedNormalizer().fit(splits["train"]["X"])
        X_train_norm = norm.transform(splits["train"]["X"])
        print(f"SeedNormalizer fitted on train seeds -> mean shape: {norm.mean.shape}, normalized mean: {X_train_norm.mean():.4f}")
        evaluate_array(splits["train"]["X"], splits["train"]["y"], "Train (Seeds 1-20)")

    if len(splits["val"]["X"]) > 0:
        evaluate_array(splits["val"]["X"], splits["val"]["y"], "Val Overall (21-25)")
        for sc, sc_data in splits["val"]["by_scenario"].items():
            evaluate_array(sc_data["X"], sc_data["y"], f"Val [{sc}]")

    if len(splits["test"]["X"]) > 0:
        evaluate_array(splits["test"]["X"], splits["test"]["y"], "Test Overall (101-105)")
        for sc, sc_data in splits["test"]["by_scenario"].items():
            evaluate_array(sc_data["X"], sc_data["y"], f"Test [{sc}]")


if __name__ == "__main__":
    main()
