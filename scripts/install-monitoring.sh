#!/usr/bin/env bash
set -euo pipefail

helm_context_args=()
kubectl_context_args=()
if [[ -n "${KUBE_CONTEXT:-}" ]]; then
  helm_context_args+=(--kube-context "$KUBE_CONTEXT")
  kubectl_context_args+=(--context "$KUBE_CONTEXT")
fi

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
helm repo add grafana https://grafana.github.io/helm-charts --force-update
helm repo update

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  --set-string prometheus.prometheusSpec.podMetadata.labels.sentriq-prometheus=true \
  --wait --timeout 10m "${helm_context_args[@]}"

service_manifest="$(mktemp)"
trap 'rm -f "$service_manifest"' EXIT
cat > "$service_manifest" <<'YAML'
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  namespace: monitoring
  labels:
    app.kubernetes.io/managed-by: sentriq
spec:
  type: ClusterIP
  selector:
    sentriq-prometheus: "true"
  ports:
    - name: http
      port: 9090
      targetPort: 9090
YAML
kubectl "${kubectl_context_args[@]}" apply -f "$service_manifest"

helm upgrade --install loki grafana/loki --namespace monitoring --create-namespace \
  --set loki.auth_enabled=false --set deploymentMode=SingleBinary --set singleBinary.replicas=1 \
  --wait --timeout 10m "${helm_context_args[@]}"

printf '%s\n' "Monitoring is installed in namespace monitoring." \
  "SENTRIQ defaults: Prometheus service monitoring/prometheus:9090; Loki service monitoring/loki:3100."
