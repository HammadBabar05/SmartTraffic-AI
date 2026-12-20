import numpy as np
from prediction.inference import TrafficPredictor

_predictor = None


def predict(history: np.ndarray) -> np.ndarray:
    """
    Roadmap interface: takes history of shape (12, 32, 4)
    and returns predicted vehicle counts of shape (32,).
    """
    global _predictor
    if _predictor is None:
        _predictor = TrafficPredictor()
    return np.asarray(_predictor.predict(history), dtype=np.float32).reshape(32,)
