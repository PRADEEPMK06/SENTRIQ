from dataclasses import dataclass
from enum import StrEnum


class Verdict(StrEnum):
    RECOVERED = "recovered"
    NOT_RECOVERED = "not_recovered"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True)
class VerificationResult:
    verdict: Verdict
    anomaly_score: float
    readiness: float
    error_rate: float


def verify_recovery(anomaly_score: float, readiness: float, error_rate: float) -> VerificationResult:
    if readiness >= 0.95 and anomaly_score < 0.5 and error_rate < 0.01:
        verdict = Verdict.RECOVERED
    elif readiness < 0.5 or error_rate >= 0.1:
        verdict = Verdict.NOT_RECOVERED
    else:
        verdict = Verdict.INCONCLUSIVE
    return VerificationResult(verdict, anomaly_score, readiness, error_rate)
