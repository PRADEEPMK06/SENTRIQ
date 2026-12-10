def kubernetes_dry_run(action: str, parameters: dict[str, object]) -> str:
    """Deterministic server-dry-run summary; Kubernetes API submission is layered by the executor."""
    if action == "rollout_restart":
        return f"Deployment/{parameters['deployment']} metadata annotations would be patched"
    if action == "scale_deployment":
        return f"Deployment/{parameters['deployment']} spec.replicas -> {parameters['replicas']}"
    if action == "patch_resource_limits":
        return f"Workload/{parameters['workload']} limits cpu={parameters['cpu']} memory={parameters['memory']}"
    if action == "rollback_deployment":
        return f"Deployment/{parameters['deployment']} would roll back"
    if action == "restart_pod":
        return f"Pod/{parameters['pod']} would be deleted for recreation"
    return "manual action required"
