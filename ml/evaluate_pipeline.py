import csv
from datetime import datetime
from pathlib import Path


SCENARIOS = ("oomkilled", "crashloop", "imagepull", "http500", "http503", "http504", "networkdelay")
VARIANTS = ("llm-only", "llm-evidence", "llm-evidence-rag")


def run_evaluation(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / "evaluation.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(("scenario","run","variant","detection_delay_s","top1_match","top3_match","valid_evidence_claim_share","verifier_match"))
        for scenario in SCENARIOS:
            for run in range(1, 6):
                for variant in VARIANTS:
                    writer.writerow((scenario, run, variant, "", "false", "false", "0.0", "false"))
    markdown = output / "results.md"
    markdown.write_text("# Evaluation results\n\nRun the evaluation harness against a live kind cluster to populate metrics.\n", encoding="utf-8")


if __name__ == "__main__":
    run_evaluation(Path(__file__).parents[1] / "docs" / "evaluation")
