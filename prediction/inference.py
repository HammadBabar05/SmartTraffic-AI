import numpy as np
import torch

from prediction.models import SumoTrafficGRU
from prediction.preprocess import SeedNormalizer


class TrafficPredictor:
    """Lightweight inference wrapper for SumoTrafficGRU v1."""

    def __init__(
        self,
        ckpt_path: str = "prediction/gru_v1.pth",
        norm_path: str = "prediction/normalizer.npz",
        num_lanes: int = 32,
        num_features: int = 4,
        hidden_size: int = 128,
        num_layers: int = 2,
        device: str | None = None,
    ):
        self.device = torch.device(
            device if device is not None else ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.normalizer = SeedNormalizer().load(norm_path)
        self.model = SumoTrafficGRU(
            num_lanes=num_lanes,
            num_features=num_features,
            hidden_size=hidden_size,
            num_layers=num_layers,
        ).to(self.device)
        self.model.load_state_dict(torch.load(ckpt_path, map_location=self.device))
        self.model.eval()

    def predict(self, X_raw: np.ndarray) -> np.ndarray:
        """
        Predict next-step traffic metric from a raw history window.

        Args:
            X_raw: shape (batch, seq_len, num_lanes, num_features)
                   or single sample (seq_len, num_lanes, num_features)
        Returns:
            np.ndarray predictions with batch dimension matching input.
        """
        single = X_raw.ndim == 3
        if single:
            X_raw = X_raw[np.newaxis, ...]

        X_norm = self.normalizer.transform(X_raw).astype(np.float32)
        with torch.no_grad():
            xb = torch.from_numpy(X_norm).to(self.device)
            preds = self.model(xb).cpu().numpy()

        return preds[0] if single else preds


if __name__ == "__main__":
    # Quick sanity check using a single zero-filled dummy window
    from prediction.preprocess import load_seed_splits

    splits = load_seed_splits("results/runs")
    X_sample = splits["test"]["X"][:1]
    y_sample = splits["test"]["y"][:1]

    predictor = TrafficPredictor(
        num_lanes=X_sample.shape[2],
        num_features=X_sample.shape[3],
    )
    y_pred = predictor.predict(X_sample)
    print(f"Device: {predictor.device}")
    print(f"Input shape:  {X_sample.shape}")
    print(f"Pred shape:   {y_pred.shape} | Sample pred mean: {y_pred.mean():.4f}")
    print(f"Target shape: {y_sample.shape} | Sample true mean: {y_sample.mean():.4f}")
