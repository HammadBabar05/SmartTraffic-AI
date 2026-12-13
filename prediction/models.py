import numpy as np

try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False


def persistence_predict(X_raw: np.ndarray) -> np.ndarray:
    """
    Persistence baseline (Section 7.3):
    Predicts future 60 s mean vehicle_count as the last observed vehicle_count (t = -1, feature 0).
    X_raw shape: (samples, 12, 32, 4) -> returns (samples, 32)
    """
    return X_raw[:, -1, :, 0]


def historical_average_predict(X_raw: np.ndarray) -> np.ndarray:
    """
    Historical Average (HA) baseline (Section 7.3):
    Predicts future 60 s mean vehicle_count as the mean of the 12 input steps (feature 0).
    X_raw shape: (samples, 12, 32, 4) -> returns (samples, 32)
    """
    return X_raw[:, :, :, 0].mean(axis=1)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """
    Computes MAE and RMSE in vehicle count units (Section 7.3).
    """
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    return {"MAE": mae, "RMSE": rmse}


if HAS_TORCH:
    class SumoTrafficGRU(nn.Module):
        """
        GRU predictor for SmartTraffic-AI (Section 7.3).
        Maps (batch, 12, 32, 4) -> (batch, 32) predicted mean vehicle_count over next 60 s.
        """

        def __init__(self, num_lanes: int = 32, num_features: int = 4, hidden_size: int = 128, num_layers: int = 2):
            super().__init__()
            self.gru = nn.GRU(
                input_size=num_lanes * num_features,
                hidden_size=hidden_size,
                num_layers=num_layers,
                batch_first=True,
                dropout=0.1 if num_layers > 1 else 0.0,
            )
            self.head = nn.Sequential(
                nn.Linear(hidden_size, 64),
                nn.ReLU(),
                nn.Linear(64, num_lanes),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            b, t, l, f = x.shape
            x_flat = x.reshape(b, t, l * f)
            out, _ = self.gru(x_flat)
            return self.head(out[:, -1, :])
