from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import settings
from app.models.tables import Approval, Incident, Remediation, User
from app.services.analyst.validator import EvidenceValidationError, validate_analyst_output
from app.services.detector.features import metric_features
from app.services.detector.rules import hard_rule_alerts
from app.services.executor.k8s_actions import ExecutionRefused, execute_remediation
from app.services.guardian.policy import GuardianPolicy


def test_validator_accepts_real_ids():
    output = '{"hypotheses":[{"cause":"OOM","confidence":0.9,"evidence_ids":["E1"],"reasoning":"memory spike","suggested_action":"restart"}]}'
    assert validate_analyst_output(output, {"E1"})["hypotheses"][0]["evidence_ids"] == ["E1"]


def test_validator_rejects_hallucination():
    output = '{"hypotheses":[{"cause":"OOM","confidence":0.9,"evidence_ids":["E99"],"reasoning":"memory spike","suggested_action":"restart"}]}'
    with pytest.raises(EvidenceValidationError):
        validate_analyst_output(output, {"E1"})


def test_hard_rules_and_features():
    features = metric_features({"cpu": [1, 1, 5], "memory": [2, 2, 9]})
    assert features["cpu"]["zscore"] > 0
    alerts = hard_rule_alerts({"container_statuses": [{"state": {"waiting": {"reason": "OOMKilled"}}}]})
    assert "OOMKilled" in alerts


def test_guardian_blocks_kube_system():
    policy = GuardianPolicy({"default"})
    result = policy.evaluate("kube-system", "restart_pod", {})
    assert not result.allowed


@pytest.mark.asyncio
async def test_unapproved_executor_refused(test_db):
    async with test_db() as db:
        incident = Incident(title="Test", severity="medium")
        db.add(incident)
        await db.flush()
        remediation = Remediation(
            incident_id=incident.id,
            action_name="rollout_restart",
            parameters={"namespace": "default", "deployment": "demo"},
            status="pending_approval",
        )
        db.add(remediation)
        await db.commit()
        with pytest.raises(ExecutionRefused, match="not approved"):
            await execute_remediation(db, remediation.id)


@pytest.mark.asyncio
async def test_approved_executor_is_refused_in_observe_mode(test_db, monkeypatch):
    monkeypatch.setattr(settings, "execution_enabled", False)
    async with test_db() as db:
        user = User(username="approver", password_hash="hash", role="approver")
        incident = Incident(title="Approved but disabled", severity="medium")
        db.add_all([user, incident])
        await db.flush()
        remediation = Remediation(
            incident_id=incident.id,
            action_name="rollout_restart",
            parameters={"namespace": "default", "deployment": "demo"},
            status="approved",
        )
        db.add(remediation)
        await db.flush()
        db.add(
            Approval(
                remediation_id=remediation.id,
                approver_id=user.id,
                approved=True,
                expires_at=datetime.now(UTC) + timedelta(minutes=5),
            )
        )
        await db.commit()
        with pytest.raises(ExecutionRefused, match="observe mode"):
            await execute_remediation(db, remediation.id)
