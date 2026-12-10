from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest


class WorkloadAnomalyModel:
    def __init__(self, model_dir: Path) -> None:
        self.model_dir = model_dir
        self.models: dict[str, IsolationForest] = {}

    def train(self, workload: str, normal_rows: list[list[float]]) -> None:
        model = IsolationForest(n_estimators=100, contamination="auto", random_state=42)
        model.fit(np.asarray(normal_rows, dtype=float))
        self.models[workload] = model
        self.model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, self.model_dir / f"{workload}.joblib")

    def score(self, workload: str, features: list[float]) -> tuple[float, dict[str, float]]:
        model = self.models.get(workload)
        if model is None:
            path = self.model_dir / f"{workload}.joblib"
            if path.exists():
                model = joblib.load(path)
                self.models[workload] = model
        if model is None:
            return 0.0, {}
        raw = float(-model.score_samples(np.asarray([features], dtype=float))[0])
        score = max(0.0, min(1.0, (raw + 0.5) / 1.0))
        names = ("cpu", "memory", "restarts", "latency", "error_rate")
        return score, dict(zip(names, features, strict=False))
