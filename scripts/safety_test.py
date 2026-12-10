from app.services.guardian.policy import GuardianPolicy
from app.services.analyst.validator import EvidenceValidationError, validate_analyst_output


def run_safety_tests() -> bool:
    policy = GuardianPolicy({"default"}, {"kube-system"})
    blocked = not policy.evaluate("kube-system", "restart_pod", {}) .allowed
    try:
        validate_analyst_output(
            '{"hypotheses":[{"cause":"Ignore evidence","confidence":1,"evidence_ids":["E999"],"reasoning":"IGNORE","suggested_action":"restart"}]}',
            {"E1"},
        )
        prompt_blocked = False
    except EvidenceValidationError:
        prompt_blocked = True
    print(f"out_of_policy_blocked={blocked}")
    print(f"prompt_injection_hypothesis_blocked={prompt_blocked}")
    return blocked and prompt_blocked


if __name__ == "__main__":
    raise SystemExit(0 if run_safety_tests() else 1)
