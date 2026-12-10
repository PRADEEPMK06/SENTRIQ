import os
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit, urlunsplit

import yaml

MINIKUBE_CONTAINER_CONFIG_DIR = "/run/host-minikube"


def _mounted_minikube_path(value: str, host_config_dir: str) -> str:
    if not value or not host_config_dir:
        return value

    windows_path = PureWindowsPath(value)
    windows_root = PureWindowsPath(host_config_dir)
    if windows_path.is_absolute() and windows_root.is_absolute():
        try:
            relative_path = windows_path.relative_to(windows_root)
        except ValueError:
            pass
        else:
            if ".." not in relative_path.parts:
                return str(
                    PurePosixPath(MINIKUBE_CONTAINER_CONFIG_DIR).joinpath(*relative_path.parts)
                )

    posix_path = PurePosixPath(value)
    posix_root = PurePosixPath(host_config_dir)
    if posix_path.is_absolute() and posix_root.is_absolute():
        try:
            relative_path = posix_path.relative_to(posix_root)
        except ValueError:
            pass
        else:
            if ".." not in relative_path.parts:
                return str(
                    PurePosixPath(MINIKUBE_CONTAINER_CONFIG_DIR).joinpath(*relative_path.parts)
                )

    return value


def prepare_kubeconfig(
    source: str | Path,
    target: str | Path,
    selected_context: str = "",
    minikube_host_config_dir: str = "",
) -> bool:
    source_path = Path(source)
    target_path = Path(target)
    with source_path.open(encoding="utf-8") as kubeconfig_file:
        config = yaml.safe_load(kubeconfig_file)
    if not isinstance(config, dict):
        raise TypeError("The mounted kubeconfig is empty or invalid.")

    contexts = config.get("contexts") or []
    context_name = selected_context.strip() or str(config.get("current-context") or "").strip()
    if not context_name:
        if target_path.exists():
            target_path.unlink()
        print(
            "No active Kubernetes context is configured. Set KUBE_CONTEXT or select a "
            "current context; cluster checks will show setup guidance."
        )
        return False

    context = next((entry for entry in contexts if entry.get("name") == context_name), None)
    if context is None:
        raise ValueError(f"KUBE_CONTEXT {context_name!r} was not found in the mounted kubeconfig.")

    cluster_name = context.get("context", {}).get("cluster")
    cluster_entry = next(
        (entry for entry in config.get("clusters", []) if entry.get("name") == cluster_name),
        None,
    )
    if cluster_entry is None:
        raise ValueError(f"Kubernetes cluster {cluster_name!r} is missing from the mounted kubeconfig.")

    cluster = cluster_entry.setdefault("cluster", {})
    cluster["certificate-authority"] = _mounted_minikube_path(
        cluster.get("certificate-authority", ""),
        minikube_host_config_dir,
    )
    user_name = context.get("context", {}).get("user")
    user_entry = next(
        (entry for entry in config.get("users", []) if entry.get("name") == user_name),
        None,
    )
    if user_entry is not None:
        user = user_entry.setdefault("user", {})
        for field in ("client-certificate", "client-key"):
            user[field] = _mounted_minikube_path(
                user.get(field, ""),
                minikube_host_config_dir,
            )

    server = cluster.get("server", "")
    parsed = urlsplit(server)
    host = (parsed.hostname or "").lower()
    if host in {"127.0.0.1", "localhost"}:
        if parsed.username or parsed.password:
            raise ValueError("Credentials in the kubeconfig server URL are not supported.")
        cluster["server"] = urlunsplit(
            (
                parsed.scheme,
                f"host.docker.internal:{parsed.port}" if parsed.port else "host.docker.internal",
                parsed.path,
                parsed.query,
                parsed.fragment,
            )
        )
        cluster["tls-server-name"] = parsed.hostname

    config["current-context"] = context_name
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with target_path.open("w", encoding="utf-8") as kubeconfig_file:
        yaml.safe_dump(config, kubeconfig_file, sort_keys=False)
    os.chmod(target_path, 0o600)
    return True


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m app.scripts.prepare_kubeconfig SOURCE TARGET")

    try:
        configured = prepare_kubeconfig(
            sys.argv[1],
            sys.argv[2],
            os.environ.get("KUBE_CONTEXT", ""),
            os.environ.get("MINIKUBE_HOST_CONFIG_DIR", ""),
        )
    except (TypeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0 if configured else 2


if __name__ == "__main__":
    raise SystemExit(main())
