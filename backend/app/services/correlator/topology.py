from typing import Any


def resolve_owner_chain(pod: Any, owner_lookup: callable) -> list[str]:
    """Resolve pod -> ReplicaSet -> Deployment -> node using ownerReferences."""
    chain = [pod.metadata.name]
    owners = pod.metadata.owner_references or []
    while owners:
        owner = owners[0]
        chain.append(owner.name)
        if owner.kind in ("ReplicaSet", "Deployment"):
            next_object = owner_lookup(owner.kind, owner.name)
            owners = next_object.metadata.owner_references or [] if next_object else []
        else:
            owners = []
    return chain
