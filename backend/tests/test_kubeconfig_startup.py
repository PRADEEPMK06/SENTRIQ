import pytest
import yaml

from app.scripts.prepare_kubeconfig import prepare_kubeconfig


def write_kubeconfig(path, current_context=""):
    config = {
        "apiVersion": "v1",
        "kind": "Config",
        "clusters": [{"name": "local", "cluster": {"server": "https://127.0.0.1:6443"}}],
        "contexts": [{"name": "desktop", "context": {"cluster": "local", "user": "local"}}],
        "users": [{"name": "local", "user": {}}],
    }
    if current_context:
        config["current-context"] = current_context
    path.write_text(yaml.safe_dump(config), encoding="utf-8")


def test_missing_current_context_skips_cluster_configuration(tmp_path, capsys):
    source = tmp_path / "source"
    target = tmp_path / "target"
    write_kubeconfig(source)
    target.write_text("stale config", encoding="utf-8")

    assert prepare_kubeconfig(source, target) is False
    assert not target.exists()
    assert "No active Kubernetes context" in capsys.readouterr().out


def test_explicit_context_is_selected_and_local_server_is_rewritten(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    write_kubeconfig(source)

    assert prepare_kubeconfig(source, target, selected_context="desktop") is True

    config = yaml.safe_load(target.read_text(encoding="utf-8"))
    assert config["current-context"] == "desktop"
    cluster = config["clusters"][0]["cluster"]
    assert cluster["server"] == "https://host.docker.internal:6443"
    assert cluster["tls-server-name"] == "127.0.0.1"


@pytest.mark.parametrize(
    ("host_config_dir", "certificate_paths", "expected_paths"),
    [
        (
            r"C:\Users\friend\.minikube",
            (
                r"C:\Users\friend\.minikube\ca.crt",
                r"C:\Users\friend\.minikube\profiles\minikube\client.crt",
                r"C:\Users\friend\.minikube\profiles\minikube\client.key",
            ),
            (
                "/run/host-minikube/ca.crt",
                "/run/host-minikube/profiles/minikube/client.crt",
                "/run/host-minikube/profiles/minikube/client.key",
            ),
        ),
        (
            "/home/friend/.minikube",
            (
                "/home/friend/.minikube/ca.crt",
                "/home/friend/.minikube/profiles/minikube/client.crt",
                "/home/friend/.minikube/profiles/minikube/client.key",
            ),
            (
                "/run/host-minikube/ca.crt",
                "/run/host-minikube/profiles/minikube/client.crt",
                "/run/host-minikube/profiles/minikube/client.key",
            ),
        ),
    ],
)
def test_minikube_certificate_paths_use_host_read_only_mount(
    tmp_path,
    host_config_dir,
    certificate_paths,
    expected_paths,
):
    source = tmp_path / "source"
    target = tmp_path / "target"
    write_kubeconfig(source, current_context="desktop")
    config = yaml.safe_load(source.read_text(encoding="utf-8"))
    config["clusters"][0]["cluster"]["certificate-authority"] = certificate_paths[0]
    config["users"][0]["user"].update(
        {
            "client-certificate": certificate_paths[1],
            "client-key": certificate_paths[2],
        }
    )
    source.write_text(yaml.safe_dump(config), encoding="utf-8")

    assert prepare_kubeconfig(
        source,
        target,
        selected_context="desktop",
        minikube_host_config_dir=host_config_dir,
    )

    prepared = yaml.safe_load(target.read_text(encoding="utf-8"))
    cluster = prepared["clusters"][0]["cluster"]
    user = prepared["users"][0]["user"]
    assert cluster["certificate-authority"] == expected_paths[0]
    assert user["client-certificate"] == expected_paths[1]
    assert user["client-key"] == expected_paths[2]


def test_unknown_explicit_context_is_rejected(tmp_path):
    source = tmp_path / "source"
    target = tmp_path / "target"
    write_kubeconfig(source, current_context="desktop")

    with pytest.raises(ValueError, match="KUBE_CONTEXT 'missing' was not found"):
        prepare_kubeconfig(source, target, selected_context="missing")
