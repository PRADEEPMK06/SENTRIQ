import csv
from pathlib import Path

from app.services.detector.model import WorkloadAnomalyModel


def train_from_csv(path: Path, workload: str = "demo-api") -> None:
    rows: list[list[float]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            rows.append([float(row[name]) for name in ("cpu", "memory", "restarts", "latency", "error_rate")])
    WorkloadAnomalyModel(Path(__file__).parent / "models").train(workload, rows)


if __name__ == "__main__":
    train_from_csv(Path(__file__).with_name("baseline.csv"))
