import os
import matplotlib.pyplot as plt
import numpy as np
import torch

from prediction.models import (
    SumoTrafficGRU,
    compute_metrics,
    historical_average_predict,
    persistence_predict,
)
from prediction.preprocess import SeedNormalizer, load_seed_splits


def predict_in_batches(model, X_norm: np.ndarray, device: torch.device, batch_size: int = 256) -> np.ndarray:
    model.eval()
    preds = []
    with torch.no_grad():
        for i in range(0, len(X_norm), batch_size):
            xb = torch.from_numpy(X_norm[i : i + batch_size]).float().to(device)
            preds.append(model(xb).cpu().numpy())
    return np.concatenate(preds, axis=0)


def main():
    out_dir = "analysis/outputs"
    os.makedirs(out_dir, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    splits = load_seed_splits("results/runs")
    X_test_raw, y_test = splits["test"]["X"], splits["test"]["y"]

    normalizer = SeedNormalizer().load("prediction/normalizer.npz")
    model = SumoTrafficGRU(
        num_lanes=X_test_raw.shape[2],
        num_features=X_test_raw.shape[3],
        hidden_size=128,
        num_layers=2,
    ).to(device)
    model.load_state_dict(torch.load("prediction/gru_v1.pth", map_location=device))

    scenarios = sorted(splits["test"]["by_scenario"].keys())
    p_mae, ha_mae, gru_mae = [], [], []
    p_rmse, ha_rmse, gru_rmse = [], [], []

    for sc in scenarios:
        sc_X_raw = splits["test"]["by_scenario"][sc]["X"]
        sc_y = splits["test"]["by_scenario"][sc]["y"]
        sc_X_norm = normalizer.transform(sc_X_raw).astype(np.float32)

        mp = compute_metrics(sc_y, persistence_predict(sc_X_raw))
        mha = compute_metrics(sc_y, historical_average_predict(sc_X_raw))
        mg = compute_metrics(sc_y, predict_in_batches(model, sc_X_norm, device))

        p_mae.append(mp["MAE"]); p_rmse.append(mp["RMSE"])
        ha_mae.append(mha["MAE"]); ha_rmse.append(mha["RMSE"])
        gru_mae.append(mg["MAE"]); gru_rmse.append(mg["RMSE"])

    x = np.arange(len(scenarios))
    w = 0.25

    # Plot 1: Test MAE by Scenario
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - w, p_mae, w, label="Persistence", color="#94a3b8")
    ax.bar(x, ha_mae, w, label="Moving Average", color="#38bdf8")
    ax.bar(x + w, gru_mae, w, label="GRU v1 (ours)", color="#10b981")
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, rotation=20, ha="right")
    ax.set_ylabel("MAE")
    ax.set_title("Held-Out Test MAE by Scenario (Seeds 101-105)")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    mae_path = os.path.join(out_dir, "test_mae_by_scenario.png")
    fig.savefig(mae_path, dpi=200)
    plt.close(fig)

    # Plot 2: Test RMSE by Scenario
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(x - w, p_rmse, w, label="Persistence", color="#94a3b8")
    ax.bar(x, ha_rmse, w, label="Moving Average", color="#38bdf8")
    ax.bar(x + w, gru_rmse, w, label="GRU v1 (ours)", color="#10b981")
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, rotation=20, ha="right")
    ax.set_ylabel("RMSE")
    ax.set_title("Held-Out Test RMSE by Scenario (Seeds 101-105)")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    rmse_path = os.path.join(out_dir, "test_rmse_by_scenario.png")
    fig.savefig(rmse_path, dpi=200)
    plt.close(fig)

    print(f"Saved: {mae_path}")
    print(f"Saved: {rmse_path}")


if __name__ == "__main__":
    main()
