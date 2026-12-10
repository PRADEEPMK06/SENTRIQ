#!/usr/bin/env bash
set -euo pipefail

output_path="${1:-$HOME/.kube/sentriq-readonly.kubeconfig}"
context_args=()
if [[ -n "${KUBE_CONTEXT:-}" ]]; then
  context_args+=(--context "$KUBE_CONTEXT")
fi

kubectl "${context_args[@]}" apply -f - <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: sentriq-system
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sentriq-readonly
  namespace: sentriq-system
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: sentriq-readonly
rules:
  - apiGroups: [""]
    resources: ["nodes", "pods", "pods/log", "events", "namespaces"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["metrics.k8s.io"]
    resources: ["nodes", "pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: sentriq-readonly
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: sentriq-readonly
subjects:
  - kind: ServiceAccount
    name: sentriq-readonly
    namespace: sentriq-system
YAML

token="$(kubectl "${context_args[@]}" create token sentriq-readonly --namespace sentriq-system)"
source_config="$(kubectl "${context_args[@]}" config view --raw --minify --flatten -o json)"
mkdir -p "$(dirname "$output_path")"
printf '%s' "$source_config" | python3 -c '
import json, sys
source = json.load(sys.stdin)
if not source.get("clusters") or not source.get("contexts"):
    raise SystemExit("The selected kubeconfig context is incomplete.")
cluster_entry = source["clusters"][0]
context_name = "sentriq-readonly"
result = {
    "apiVersion": "v1",
    "kind": "Config",
    "clusters": [cluster_entry],
    "users": [{"name": context_name, "user": {"token": sys.argv[1]}}],
    "contexts": [{
        "name": context_name,
        "context": {
            "cluster": cluster_entry["name"],
            "user": context_name,
            "namespace": "default",
        },
    }],
    "current-context": context_name,
}
json.dump(result, sys.stdout, indent=2)
' "$token" > "$output_path"
chmod 600 "$output_path"
printf 'Read-only kubeconfig written to %s\nSet KUBECONFIG_HOST_PATH to this file before starting SENTRIQ.\n' "$output_path"
