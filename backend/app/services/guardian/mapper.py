def map_suggested_action(suggested_action: str) -> tuple[str | None, dict[str, str], str]:
    text = suggested_action.lower()
    namespace = "default"
    workload = "demo-api"
    if "rollback" in text:
        return "rollback_deployment", {"namespace": namespace, "deployment": workload}, "Rollback the deployment"
    if "scale" in text:
        return "scale_deployment", {"namespace": namespace, "deployment": workload, "replicas": "2"}, "Scale deployment"
    if "restart" in text:
        return "rollout_restart", {"namespace": namespace, "deployment": workload}, "Restart rollout"
    return None, {}, "Manual action required"
