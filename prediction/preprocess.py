import os
import re
import glob
import numpy as np
from typing import Dict, List, Tuple
from prediction.dataset import load_traffic_csv, build_windows

TRAIN_SEEDS = set(range(1, 21))     # Seeds 1-20
VAL_SEEDS = set(range(21, 26))      # Seeds 21-25
TEST_SEEDS = set(range(101, 106))   # Seeds 101-105


class SeedNormalizer:
    """
    Computes per-feature mean and std strictly across training-seed runs (seeds 1-20),
    preventing any leakage from validation (21-25) or test (101-105) seeds (Section 7.3).
    """

    def __init__(self):
        self.mean: np.ndarray = None  # shape (1, 1, 1, 4)
        self.std: np.ndarray = None   # shape (1, 1, 1, 4)

    def fit(self, X_train: np.ndarray) -> "SeedNormalizer":
        self.mean = X_train.mean(axis=(0, 1, 2), keepdims=True)
        self.std = X_train.std(axis=(0, 1, 2), keepdims=True) + 1e-8
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.mean is None or self.std is None:
            raise RuntimeError("SeedNormalizer must be fitted before calling transform().")
        return (X - self.mean) / self.std

    def save(self, path: str):
        np.savez(path, mean=self.mean, std=self.std)

    def load(self, path: str) -> "SeedNormalizer":
        data = np.load(path)
        self.mean = data["mean"]
        self.std = data["std"]
        return self


def parse_filename_metadata(filepath: str) -> Tuple[str, str, int]:
    """
    Parses filenames matching:
    traffic_data_<controller>_<scenario>_seed<int>.csv
    or fallback traffic_data_<controller>_<scenario>.csv (defaults seed=1).
    """
    name = os.path.basename(filepath)
    match = re.match(
        r"traffic_data_(fixed_time|max_pressure)_([a-z_]+?)(?:_seed(\d+))?\.csv$",
        name,
    )
    if not match:
        raise ValueError(f"Filename does not match expected SUMO CSV convention: {name}")
    controller = match.group(1)
    scenario = match.group(2)
    seed = int(match.group(3)) if match.group(3) is not None else 1
    return controller, scenario, seed


def load_seed_splits(
    data_dir: str,
    history_steps: int = 12,
    horizon_steps: int = 6,
) -> Dict[str, dict]:
    """
    Scans `data_dir` for traffic_data_*.csv files, groups windows strictly by seed
    (never splitting inside a run), and returns train/val/test dictionaries
    plus per-scenario validation/test breakdown.
    """
    csv_files = sorted(glob.glob(os.path.join(data_dir, "**", "traffic_data_*.csv"), recursive=True))
    if not csv_files:
        raise FileNotFoundError(f"No traffic_data_*.csv files found in {data_dir}")

    splits = {
        "train": {"X": [], "y": []},
        "val": {"X": [], "y": [], "by_scenario": {}},
        "test": {"X": [], "y": [], "by_scenario": {}},
    }
    lane_order = None

    for path in csv_files:
        _, scenario, seed = parse_filename_metadata(path)
        tensor, lane_order = load_traffic_csv(path, lane_order=lane_order)
        X_run, y_run = build_windows(tensor, history_steps=history_steps, horizon_steps=horizon_steps)

        if len(X_run) == 0:
            continue

        if seed in TRAIN_SEEDS:
            splits["train"]["X"].append(X_run)
            splits["train"]["y"].append(y_run)
        elif seed in VAL_SEEDS:
            splits["val"]["X"].append(X_run)
            splits["val"]["y"].append(y_run)
            splits["val"]["by_scenario"].setdefault(scenario, {"X": [], "y": []})
            splits["val"]["by_scenario"][scenario]["X"].append(X_run)
            splits["val"]["by_scenario"][scenario]["y"].append(y_run)
        elif seed in TEST_SEEDS:
            splits["test"]["X"].append(X_run)
            splits["test"]["y"].append(y_run)
            splits["test"]["by_scenario"].setdefault(scenario, {"X": [], "y": []})
            splits["test"]["by_scenario"][scenario]["X"].append(X_run)
            splits["test"]["by_scenario"][scenario]["y"].append(y_run)

    for split_name in ["train", "val", "test"]:
        if splits[split_name]["X"]:
            splits[split_name]["X"] = np.concatenate(splits[split_name]["X"], axis=0)
            splits[split_name]["y"] = np.concatenate(splits[split_name]["y"], axis=0)
        else:
            splits[split_name]["X"] = np.empty((0, history_steps, 32, 4), dtype=np.float32)
            splits[split_name]["y"] = np.empty((0, 32), dtype=np.float32)

    for split_name in ["val", "test"]:
        for sc, sc_data in splits[split_name]["by_scenario"].items():
            sc_data["X"] = np.concatenate(sc_data["X"], axis=0)
            sc_data["y"] = np.concatenate(sc_data["y"], axis=0)

    splits["lane_order"] = lane_order
    return splits
