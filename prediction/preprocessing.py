import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler


def load_and_clean_pemsd7(csv_path: str) -> pd.DataFrame:
    """
    Loads PeMSD7(M) speed matrix (T x N) and handles missing/zero sensor readings.
    PeMSD7(M) typically has no NaNs, but dead loop detectors occasionally report 0.0 mph.
    """
    df = pd.read_csv(csv_path, header=None)
    df = df.replace(0.0, np.nan)
    df = df.interpolate(method="linear", axis=0).bfill().ffill()
    return df


def chronological_split(
    data: np.ndarray, train_ratio: float = 0.7, val_ratio: float = 0.1
):
    """
    Splits time-series array (T, N) chronologically to prevent temporal data leakage.
    """
    total_steps = len(data)
    train_end = int(total_steps * train_ratio)
    val_end = int(total_steps * (train_ratio + val_ratio))

    train = data[:train_end]
    val = data[train_end:val_end]
    test = data[val_end:]
    return train, val, test


def fit_transform_no_leakage(
    train: np.ndarray, val: np.ndarray, test: np.ndarray
):
    """
    Fits StandardScaler ONLY on the training split, then transforms val and test.
    """
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(train)
    val_scaled = scaler.transform(val)
    test_scaled = scaler.transform(test)
    return train_scaled, val_scaled, test_scaled, scaler


def create_sliding_windows(
    data: np.ndarray, window_size: int = 10, horizon: int = 1
):
    """
    Converts (T, N) matrix into supervised (samples, window_size, N) inputs
    and (samples, N) targets for `horizon` steps ahead.

    For PeMSD7(M) at 5-min intervals:
    - window_size = 10 -> past 50 minutes
    - horizon = 1      -> next 5 minutes (t + 1)
    """
    X, y = [], []
    max_idx = len(data) - window_size - horizon + 1
    for i in range(max_idx):
        X.append(data[i : i + window_size])
        y.append(data[i + window_size + horizon - 1])
    return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)
