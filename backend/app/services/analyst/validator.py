import json
from typing import Any


class EvidenceValidationError(ValueError):
    pass


def validate_analyst_output(raw: str, valid_evidence_ids: set[str]) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise EvidenceValidationError(f"Output is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("hypotheses"), list):
        raise EvidenceValidationError("Missing hypotheses array")
    for index, hypothesis in enumerate(parsed["hypotheses"]):
        if not isinstance(hypothesis, dict):
            raise EvidenceValidationError(f"Hypothesis {index} is not an object")
        evidence_ids = hypothesis.get("evidence_ids")
        if not isinstance(evidence_ids, list) or not evidence_ids:
            raise EvidenceValidationError(f"Hypothesis {index} has no evidence_ids")
        unknown = set(evidence_ids) - valid_evidence_ids
        if unknown:
            raise EvidenceValidationError(f"Hypothesis {index} cites unknown evidence IDs: {sorted(unknown)}")
        confidence = hypothesis.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= float(confidence) <= 1:
            raise EvidenceValidationError(f"Hypothesis {index} has invalid confidence")
    return parsed
