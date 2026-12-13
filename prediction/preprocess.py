import numpy as np


class SeedNormalizer:
    """
    Computes per-feature mean and std strictly across training-seed runs (seeds 1-20),
    preventing leakage from validation (21-25) or test (101-105) seeds (Section 7.3).
    """

    def __init__(self):
        self.mean: np.ndarray = None  # shape (1, 1, 1, 4)
        self.std: np.ndarray = None   # shape (1, 1, 1, 4)

    def fit(self, X_train: np.ndarray) -> "SeedNormalizer":
        self.mean = X_train.mean(axis=(0, 1, 2), keepdims=True)
        self.std = X_train.std(axis=(0, 1, 2), keepdims=True) + 1e-8
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean) / self.std

    def save(self, path: str):
        np.savez(path, mean=self.mean, std=self.std)

    def load(self, path: str) -> "SeedNormalizer":
        data = np.load(path)
        self.mean = data["mean"]
        self.std = data["std"]
        return self
