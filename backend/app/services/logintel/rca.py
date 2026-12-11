"""Deterministic root-cause analysis for one workload snapshot.

Combines Kubernetes signals (pod state, events) with log signatures and error templates,
builds time-ordered evidence with stable IDs (E1, E2 ...) and ranks hypotheses. The output is
shaped like the Analyst schema so the LLM stage can refine it but is never required.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.services.correlator.bundle import EvidenceItem
from app.services.logintel.k8s_signals import pod_signals
from app.services.logintel.parser import LogLine, summarise_templates
from app.services.logintel.redact import redact
from app.services.logintel.signatures import SignatureMatch, match_signatures

_SYMPTOMS = {"crashloop", "exit_error", "restarts", "probe_failing"}
_CANONICAL = {"oom_runtime": "oom_killed", "oom_killed": "oom_killed", "probe_failed": "probe_failing"}
_SEVERITY_RANK = {"low": 0, "medium": 1, "critical": 2}
_ERROR_LEVELS = {"ERROR", "FATAL"}
MIN_ERROR_RECORDS = 3


@dataclass
class Hypothesis:
    key: str
    cause: str
    confidence: float
    evidence_ids: list[str]
    reasoning: str
    suggested_action: str
    runbook: str = ""
    severity: str = "medium"


@dataclass
class Diagnosis:
    namespace: str
    workload: str
    pod: str
    title: str
    severity: str
    summary: str
    fingerprint: str
    evidence: list[EvidenceItem]
    hypotheses: list[Hypothesis]
    top_templates: list[dict[str, Any]] = field(default_factory=list)

    @property
    def score(self) -> float:
        return self.hypotheses[0].confidence if self.hypotheses else 0.0


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _event_time(events: list[dict[str, Any]], reasons: set[str], default: datetime) -> datetime:
    times = [e["timestamp"] for e in events if e.get("reason") in reasons and isinstance(e.get("timestamp"), datetime)]
    return max(times) if times else default


def diagnose(snapshot: dict[str, Any], now: datetime | None = None) -> Diagnosis | None:
    """Return a Diagnosis for the pod snapshot, or None when it looks healthy."""
    now = now or datetime.now(UTC)
    events: list[dict[str, Any]] = snapshot.get("events", [])
    logs: list[LogLine] = snapshot.get("logs", [])
    namespace = snapshot.get("namespace", "default")
    workload = snapshot.get("workload") or snapshot.get("pod", "")

    signals = pod_signals(snapshot, events)
    error_lines = [line for line in logs if line.level in _ERROR_LEVELS]
    matches = match_signatures([line.message for line in logs if line.level != "DEBUG"])
    templates = summarise_templates(error_lines)

    # Raw evidence entries: (timestamp, source, summary, excerpt, key)
    raw: list[tuple[datetime, str, str, str, str]] = []
    signal_key: dict[str, str] = {}
    for signal in signals:
        when = _event_time(events, {"BackOff", "Failed", "Unhealthy", "FailedScheduling", "FailedMount",
                                    "Evicted", "OOMKilling", "FailedCreate"}, now)
        label = f"{signal.title}" + (f" (container {signal.container})" if signal.container else "")
        raw.append((when, "event", label, redact(signal.detail or signal.cause), f"k8s:{signal.id}:{signal.container}"))
        signal_key[f"k8s:{signal.id}:{signal.container}"] = signal.id

    sig_lookup: dict[str, SignatureMatch] = {}
    for match in matches:
        line = next((ln for ln in logs if match.signature.pattern.search(ln.message)), None)
        stamp = line.timestamp if line else now
        where = " (previous container run)" if line and line.previous else ""
        summary = f"{match.signature.title}: {match.count} matching log record(s){where}"
        raw.append((stamp, "log", summary, redact(match.first_line)[:600], f"sig:{match.signature.id}"))
        sig_lookup[f"sig:{match.signature.id}"] = match

    shown_templates = [t for t in templates if t.level in _ERROR_LEVELS][:3]
    for template in shown_templates:
        summary = f"Recurring {template.level} pattern x{template.count}: {template.template[:120]}"
        raw.append((template.first_seen, "log", summary, redact(template.sample)[:600], f"tpl:{template.template_id}"))

    if not signals and not matches and len(error_lines) < MIN_ERROR_RECORDS:
        return None

    raw.sort(key=lambda item: item[0])
    evidence: list[EvidenceItem] = []
    id_by_key: dict[str, str] = {}
    for index, (stamp, source, summary, excerpt, key) in enumerate(raw, start=1):
        evidence_id = f"E{index}"
        id_by_key[key] = evidence_id
        evidence.append(EvidenceItem(evidence_id, source, stamp, summary, excerpt, _hash(excerpt)))  # type: ignore[arg-type]

    symptom_ids = [id_by_key[k] for k, sid in signal_key.items() if sid in _SYMPTOMS]
    candidates: dict[str, Hypothesis] = {}

    def add(key: str, cause: str, weight: float, ids: list[str], reasoning: str, action: str,
            runbook: str, severity: str) -> None:
        existing = candidates.get(key)
        if existing is None:
            candidates[key] = Hypothesis(key, cause, min(weight, 0.98), list(dict.fromkeys(ids)),
                                         reasoning, action, runbook, severity)
            return
        existing.evidence_ids = list(dict.fromkeys(existing.evidence_ids + ids))
        existing.confidence = min(0.98, max(existing.confidence, weight) + 0.08)
        if _SEVERITY_RANK[severity] > _SEVERITY_RANK[existing.severity]:
            existing.severity = severity

    for signal in signals:
        if signal.id in _SYMPTOMS:
            continue
        key = _CANONICAL.get(signal.id, signal.id)
        add(key, signal.title, signal.weight, [id_by_key[f"k8s:{signal.id}:{signal.container}"]],
            f"Kubernetes reports: {signal.cause}", signal.action, signal.runbook, signal.severity)
    for key_full, match in sig_lookup.items():
        sig = match.signature
        key = _CANONICAL.get(sig.id, sig.id)
        weight = sig.weight + (0.05 if match.count >= 3 else 0.0) + (0.1 if symptom_ids else 0.0)
        reasoning = (f"{match.count} log record(s) match '{sig.title}'. {sig.cause}"
                     + (" The pod is also crash-looping/restarting, which is consistent with this." if symptom_ids else ""))
        add(key, sig.title, weight, [id_by_key[key_full]] + symptom_ids, reasoning, sig.action,
            sig.runbook, sig.severity)

    if not candidates and signals:
        top = max(signals, key=lambda s: s.weight)
        ids = symptom_ids + [id_by_key[f"tpl:{t.template_id}"] for t in shown_templates]
        add(top.id, top.title, top.weight, ids,
            f"{top.cause} No known failure signature was found in the logs, so the first error below is the best lead.",
            top.action, top.runbook, top.severity)
    if not candidates and len(error_lines) >= MIN_ERROR_RECORDS and shown_templates:
        template = shown_templates[0]
        add(f"errors:{template.template_id}", f"Repeated application errors: {template.template[:90]}",
            0.4, [id_by_key[f"tpl:{template.template_id}"]],
            f"{template.count} ERROR/FATAL records share this pattern and no known signature matched.",
            "Inspect the error and the recent deployment; check dependencies it mentions.", "", "medium")
    if not candidates:
        return None

    # Supporting error templates strengthen the leading hypothesis.
    ranked = sorted(candidates.values(), key=lambda h: (-h.confidence, h.key))
    for hypothesis in ranked:
        hypothesis.confidence = round(hypothesis.confidence, 2)
    top = ranked[0]
    severity = max((h.severity for h in ranked[:3]), key=lambda s: _SEVERITY_RANK[s])
    fingerprint = _hash(f"{namespace}/{workload}/{top.key}")[:32]
    summary = (f"{workload} in {namespace}: most likely cause is '{top.cause}' "
               f"(confidence {top.confidence:.0%}). {top.reasoning} Suggested next step: {top.suggested_action}")
    return Diagnosis(
        namespace=namespace,
        workload=workload,
        pod=snapshot.get("pod", ""),
        title=f"{workload}: {top.cause}",
        severity=severity,
        summary=summary,
        fingerprint=fingerprint,
        evidence=evidence,
        hypotheses=ranked[:3],
        top_templates=[{"template": t.template, "count": t.count, "level": t.level} for t in templates[:5]],
    )
