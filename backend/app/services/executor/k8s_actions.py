import asyncio
from datetime import UTC, datetime
from typing import NoReturn

from kubernetes.client.exceptions import ApiException
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from urllib3.exceptions import HTTPError as Urllib3HTTPError

from app.core.audit import write_audit
from app.core.config import settings
from app.models.tables import Approval, Remediation
from app.services.cluster import perform_kubernetes_action
from app.services.guardian.catalogue import CATALOGUE, ActionName


class ExecutionRefused(Exception):
    pass


async def _refuse(
    db: AsyncSession,
    reason: str,
    incident_id: int | None,
) -> NoReturn:
    await write_audit(db, "executor", "remediation.execution_refused", incident_id, [], reason)
    await db.commit()
    raise ExecutionRefused(reason)


async def execute_remediation(db: AsyncSession, remediation_id: int) -> dict[str, str]:
    remediation = await db.get(Remediation, remediation_id)
    if remediation is None:
        await _refuse(db, "Remediation not found", None)
    if remediation.status != "approved":
        await _refuse(db, "Remediation is not approved", remediation.incident_id)

    approval = (
        await db.execute(
            select(Approval)
            .where(Approval.remediation_id == remediation_id)
            .order_by(Approval.id.desc())
        )
    ).scalar_one_or_none()
    if approval is None or not approval.approved:
        await _refuse(db, "Remediation has no approval", remediation.incident_id)
    expires = approval.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        await _refuse(db, "Approval has expired", remediation.incident_id)

    try:
        action = ActionName(remediation.action_name)
    except ValueError:
        await _refuse(db, "Action is not allow-listed", remediation.incident_id)
    if action not in CATALOGUE:
        await _refuse(db, "Action is not allow-listed", remediation.incident_id)
    parameter_model = CATALOGUE[action].get("model")
    if not isinstance(parameter_model, type) or not issubclass(parameter_model, BaseModel):
        await _refuse(
            db,
            "Action parameters are not typed in the remediation catalogue",
            remediation.incident_id,
        )
    try:
        parameters = parameter_model.model_validate(remediation.parameters).model_dump()
    except ValidationError:
        await _refuse(
            db,
            "Remediation parameters do not match the action schema",
            remediation.incident_id,
        )

    if not settings.execution_enabled:
        await _refuse(
            db,
            "Execution is disabled; SENTRIQ is in observe mode",
            remediation.incident_id,
        )
    namespace = str(parameters.get("namespace", "")).strip()
    if not namespace or namespace not in settings.execution_namespaces:
        await _refuse(
            db,
            "Remediation namespace is not in EXECUTION_NAMESPACE_ALLOWLIST",
            remediation.incident_id,
        )

    remediation.status = "executing"
    await db.commit()
    try:
        result = await asyncio.to_thread(
            perform_kubernetes_action,
            action.value,
            parameters,
        )
    except (ApiException, Urllib3HTTPError, OSError, PermissionError, ValueError) as exc:
        remediation.status = "failed"
        await write_audit(
            db,
            "executor",
            "remediation.execution_failed",
            remediation.incident_id,
            [],
            str(exc),
        )
        await db.commit()
        raise ExecutionRefused(f"Kubernetes action failed: {exc}") from exc

    await write_audit(
        db,
        "executor",
        "remediation.execution_started",
        remediation.incident_id,
        [],
        result,
    )
    await db.commit()
    return {"status": "executing", "action": action.value, "result": result}
