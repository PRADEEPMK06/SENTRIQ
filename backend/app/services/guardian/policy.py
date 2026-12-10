from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyResult:
    allowed: bool
    reasons: list[str]


class GuardianPolicy:
    def __init__(self, allowed_namespaces: set[str], blocked_namespaces: set[str] | None = None, max_replicas_change: int = 5) -> None:
        self.allowed_namespaces = allowed_namespaces
        self.blocked_namespaces = blocked_namespaces or {"kube-system", "kube-public"}
        self.max_replicas_change = max_replicas_change

    def evaluate(self, namespace: str, action: str, parameters: dict[str, object]) -> PolicyResult:
        reasons: list[str] = []
        if namespace in self.blocked_namespaces:
            reasons.append("Namespace is blocked")
        if namespace not in self.allowed_namespaces:
            reasons.append("Namespace is not allow-listed")
        if action == "scale_deployment":
            replicas = int(parameters.get("replicas", 0))
            if replicas > self.max_replicas_change:
                reasons.append("Replica change exceeds policy maximum")
        return PolicyResult(not reasons, reasons)
