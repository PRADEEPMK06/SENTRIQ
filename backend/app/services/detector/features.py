from collections.abc import Sequence

import numpy as np


def rolling_features(values: Sequence[float], window: int = 10) -> dict[str, float]:
    array = np.asarray(values, dtype=float)
    if array.size == 0:
        return {name: 0.0 for name in ("mean", "std", "change", "zscore")}
    tail = array[-window:]
    mean = float(np.mean(tail))
    std = float(np.std(tail))
    change = float(tail[-1] - tail[-2]) if len(tail) > 1 else 0.0
    zscore = float((tail[-1] - mean) / std) if std > 0 else 0.0
    return {"mean": mean, "std": std, "change": change, "zscore": zscore}


def metric_features(series: dict[str, Sequence[float]]) -> dict[str, dict[str, float]]:
    return {name: rolling_features(values) for name, values in series.items()}
