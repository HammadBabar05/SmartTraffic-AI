import argparse
import os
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
    parser = argparse.ArgumentParser(description="Evaluate SumoTrafficGRU v1 on held-out Test split (Seeds 101-105)")
    parser.add_argument("--data-dir", default="results/runs")
    parser.add_argument("--ckpt", default="prediction/gru_v1.pth")
    parser.add_argument("--norm", default="prediction/normalizer.npz")
    parser.add_argument("--hidden-size", type=int, default=128)
    parser.add_argument("--num-layers", type=int, default=2)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    splits = load_seed_splits(args.data_dir)
    X_test_raw, y_test = splits["test"]["X"], splits["test"]["y"]

    if len(X_test_raw) == 0:
        raise RuntimeError("No test windows found for seeds 101-105.")

    normalizer = SeedNormalizer().load(args.norm)
    X_test = normalizer.transform(X_test_raw).astype(np.float32)

    model = SumoTrafficGRU(
        num_lanes=X_test.shape[2],
        num_features=X_test.shape[3],
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
    ).to(device)
    model.load_state_dict(torch.load(args.ckpt, map_location=device))

    pred_p = persistence_predict(X_test_raw)
    pred_ha = historical_average_predict(X_test_raw)
    pred_gru = predict_in_batches(model, X_test, device)

    print(f"Loaded Test windows (Seeds 101-105): {len(X_test_raw)}")
    print("\n=== Test Overall (Seeds 101-105) ===")
    for name, pred in [
        ("Persistence", pred_p),
        ("Historical Avg", pred_ha),
        ("GRU v1 (ours)", pred_gru),
    ]:
        m = compute_metrics(y_test, pred)
        print(f"  {name:16s} -> MAE: {m['MAE']:.4f}, RMSE: {m['RMSE']:.4f}")

    print("\n=== Test Breakdown by Scenario ===")
    for sc in sorted(splits["test"]["by_scenario"]):
        sc_X_raw = splits["test"]["by_scenario"][sc]["X"]
        sc_y = splits["test"]["by_scenario"][sc]["y"]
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
