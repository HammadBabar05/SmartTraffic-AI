import argparse
import os
import time
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from prediction.models import (
    SumoTrafficGRU,
    compute_metrics,
    historical_average_predict,
    persistence_predict,
)
from prediction.preprocess import SeedNormalizer, load_seed_splits


def set_seed(seed: int = 42):
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def predict_in_batches(model, X_norm: np.ndarray, device: torch.device, batch_size: int = 256) -> np.ndarray:
    model.eval()
    preds = []
    with torch.no_grad():
        for i in range(0, len(X_norm), batch_size):
            xb = torch.from_numpy(X_norm[i : i + batch_size]).float().to(device)
            preds.append(model(xb).cpu().numpy())
    return np.concatenate(preds, axis=0)


def main():
    parser = argparse.ArgumentParser(description="Train SumoTrafficGRU v1 (Day 4)")
    parser.add_argument("--data-dir", default="results/runs", help="Directory containing traffic_data_*.csv")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--hidden-size", type=int, default=128)
    parser.add_argument("--num-layers", type=int, default=2)
    parser.add_argument("--save-dir", default="prediction", help="Where to save checkpoint and normalizer")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")

    splits = load_seed_splits(args.data_dir)
    X_train_raw, y_train = splits["train"]["X"], splits["train"]["y"]
    X_val_raw, y_val = splits["val"]["X"], splits["val"]["y"]

    if len(X_train_raw) == 0 or len(X_val_raw) == 0:
        raise RuntimeError(
            f"Need both train and val windows. Got train={len(X_train_raw)}, val={len(X_val_raw)}."
        )

    print(f"Loaded windows -> Train: {len(X_train_raw)} | Val: {len(X_val_raw)}")

    # Fit normalizer strictly on training seeds (no leakage)
    normalizer = SeedNormalizer().fit(X_train_raw)
    X_train = normalizer.transform(X_train_raw).astype(np.float32)
    X_val = normalizer.transform(X_val_raw).astype(np.float32)
    y_train = y_train.astype(np.float32)
    y_val = y_val.astype(np.float32)

    os.makedirs(args.save_dir, exist_ok=True)
    norm_path = os.path.join(args.save_dir, "normalizer.npz")
    ckpt_path = os.path.join(args.save_dir, "gru_v1.pth")
    normalizer.save(norm_path)

    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(X_train), torch.from_numpy(y_train)),
        batch_size=args.batch_size,
        shuffle=True,
    )

    num_lanes = X_train.shape[2]
    num_features = X_train.shape[3]
    model = SumoTrafficGRU(
        num_lanes=num_lanes,
        num_features=num_features,
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
    ).to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    criterion = nn.MSELoss()

    best_val_mae = float("inf")
    best_epoch = -1

    print("\nStarting training...")
    for epoch in range(1, args.epochs + 1):
        t0 = time.time()
        model.train()
        running_loss = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad()
            loss = criterion(model(xb), yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            running_loss += loss.item() * len(xb)

        train_mse = running_loss / len(X_train)
        val_pred = predict_in_batches(model, X_val, device)
        val_metrics = compute_metrics(y_val, val_pred)
        dt = time.time() - t0

        marker = ""
        if val_metrics["MAE"] < best_val_mae:
            best_val_mae = val_metrics["MAE"]
            best_epoch = epoch
            torch.save(model.state_dict(), ckpt_path)
            marker = "  <-- saved best"

        print(
            f"Epoch {epoch:02d}/{args.epochs:02d} ({dt:4.1f}s) | "
            f"Train MSE: {train_mse:.4f} | "
            f"Val MAE: {val_metrics['MAE']:.4f} | Val RMSE: {val_metrics['RMSE']:.4f}{marker}",
            flush=True,
        )

    print(f"\nBest checkpoint saved to {ckpt_path} (epoch {best_epoch}, Val MAE: {best_val_mae:.4f})")
    print(f"Normalizer saved to {norm_path}")

    # Load best model and compare against baselines
    model.load_state_dict(torch.load(ckpt_path, map_location=device))
    val_pred_gru = predict_in_batches(model, X_val, device)
    val_pred_p = persistence_predict(X_val_raw)
    val_pred_ha = historical_average_predict(X_val_raw)

    print("\n=== Val Overall (Seeds 21-25) ===")
    for name, pred in [
        ("Persistence", val_pred_p),
        ("Historical Avg", val_pred_ha),
        ("GRU v1 (ours)", val_pred_gru),
    ]:
        m = compute_metrics(y_val, pred)
        print(f"  {name:16s} -> MAE: {m['MAE']:.4f}, RMSE: {m['RMSE']:.4f}")

    print("\n=== Val Breakdown by Scenario ===")
    for sc in sorted(splits["val"]["by_scenario"]):
        sc_X_raw = splits["val"]["by_scenario"][sc]["X"]
        sc_y = splits["val"]["by_scenario"][sc]["y"]
        sc_X_norm = normalizer.transform(sc_X_raw).astype(np.float32)

        mp = compute_metrics(sc_y, persistence_predict(sc_X_raw))
        mha = compute_metrics(sc_y, historical_average_predict(sc_X_raw))
        mg = compute_metrics(sc_y, predict_in_batches(model, sc_X_norm, device))
        print(
            f"  [{sc:12s}] "
            f"P: {mp['MAE']:.4f}/{mp['RMSE']:.4f} | "
            f"HA: {mha['MAE']:.4f}/{mha['RMSE']:.4f} | "
            f"GRU: {mg['MAE']:.4f}/{mg['RMSE']:.4f}"
        )


if __name__ == "__main__":
    main()
