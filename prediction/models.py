import numpy as np
import torch
import torch.nn as nn


def historical_average_predict(X: np.ndarray) -> np.ndarray:
    """
    Historical Average (HA) baseline.
    Predicts t+1 as the mean across the previous `window_size` steps.
    X shape: (samples, window_size, num_nodes)
    Returns: (samples, num_nodes)
    """
    return np.mean(X, axis=1)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """
    Computes MAE and RMSE in original physical units (mph for PeMSD7(M)).
    """
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    return {"MAE": mae, "RMSE": rmse}


class TrafficGRU(nn.Module):
    """
    Lightweight multi-node GRU forecaster.
    Maps (batch, seq_len, num_nodes) -> (batch, num_nodes) for t+1 prediction.
    """

    def __init__(self, num_nodes: int, hidden_size: int = 64, num_layers: int = 1):
        super().__init__()
        self.gru = nn.GRU(
            input_size=num_nodes,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
        )
        self.fc = nn.Linear(hidden_size, num_nodes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.gru(x)
        last_step = out[:, -1, :]
        return self.fc(last_step)
