from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ActionName(StrEnum):
    RESTART_POD = "restart_pod"
    ROLLOUT_RESTART = "rollout_restart"
    SCALE_DEPLOYMENT = "scale_deployment"
    ROLLBACK_DEPLOYMENT = "rollback_deployment"
    PATCH_RESOURCE_LIMITS = "patch_resource_limits"


class RestartPod(BaseModel):
    namespace: str
    pod: str


class RolloutRestart(BaseModel):
    namespace: str
    deployment: str


class ScaleDeployment(BaseModel):
    namespace: str
    deployment: str
    replicas: int = Field(ge=0, le=20)


class RollbackDeployment(BaseModel):
    namespace: str
    deployment: str
    revision: int | None = None


class PatchResourceLimits(BaseModel):
    namespace: str
    workload: str
    cpu: str
    memory: str


CATALOGUE: dict[ActionName, dict[str, object]] = {
    ActionName.RESTART_POD: {"model": RestartPod, "risk": "medium"},
    ActionName.ROLLOUT_RESTART: {"model": RolloutRestart, "risk": "medium"},
    ActionName.SCALE_DEPLOYMENT: {"model": ScaleDeployment, "risk": "medium"},
    ActionName.ROLLBACK_DEPLOYMENT: {"model": RollbackDeployment, "risk": "high"},
    ActionName.PATCH_RESOURCE_LIMITS: {"model": PatchResourceLimits, "risk": "high"},
}
