import numpy as np
import pandas as pd
from typing import Tuple, List

FEATURE_COLS = ["vehicle_count", "queue", "avg_speed", "waiting_time"]


def load_traffic_csv(csv_path: str, lane_order: List[str] = None) -> Tuple[np.ndarray, List[str]]:
    """
    Loads a SUMO traffic_data_<controller>_<scenario>.csv file (Section 6.2)
    and pivots it into shape (T, 32, 4) = (time_steps, incoming_lanes, features).
    """
    df = pd.read_csv(csv_path)

    if df["approach"].nunique() == 32:
        df["lane_key"] = df["approach"]
    else:
        df["lane_key"] = df["intersection_id"].astype(str) + "_" + df["approach"].astype(str)

    if lane_order is None:
        lane_order = sorted(df["lane_key"].unique().tolist())

    times = sorted(df["time"].unique())
    feature_grids = []
    for col in FEATURE_COLS:
        pivoted = (
            df.pivot(index="time", columns="lane_key", values=col)
            .reindex(index=times, columns=lane_order)
            .ffill()
            .bfill()
            .fillna(0.0)
        )
        feature_grids.append(pivoted.values)

    tensor = np.stack(feature_grids, axis=-1).astype(np.float32)  # (T, 32, 4)
    return tensor, lane_order


def build_windows(
    tensor: np.ndarray,
    history_steps: int = 12,
    horizon_steps: int = 6,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Builds supervised sequences from a single run tensor of shape (T, 32, 4).
    - Input X:  (num_samples, 12, 32, 4) -> previous 120 s (12 x 10 s)
    - Target y: (num_samples, 32)        -> mean vehicle_count (feature 0) over next 60 s (6 x 10 s)
    """
    T = tensor.shape[0]
    X_list, y_list = [], []

    max_start = T - history_steps - horizon_steps + 1
    for t in range(max_start):
        x_win = tensor[t : t + history_steps]
        y_target = tensor[t + history_steps : t + history_steps + horizon_steps, :, 0].mean(axis=0)
        X_list.append(x_win)
        y_list.append(y_target)

    if not X_list:
        num_lanes = tensor.shape[1]
        return (
            np.empty((0, history_steps, num_lanes, 4), dtype=np.float32),
            np.empty((0, num_lanes), dtype=np.float32),
        )

    return np.array(X_list, dtype=np.float32), np.array(y_list, dtype=np.float32)
