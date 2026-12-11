#!/usr/bin/env bash
# Creates three demo workloads in namespace "sentriq-demo" so SENTRIQ has something to diagnose:
#   orders  - crash-loops: its logs say a database connection was refused
#   web     - ErrImagePull / ImagePullBackOff: the image tag does not exist
#   healthy - runs fine (must NOT produce an incident)
# Usage: scripts/demo-failures.sh apply | delete   (honours KUBE_CONTEXT)
set -euo pipefail
ctx=()
[[ -n "${KUBE_CONTEXT:-}" ]] && ctx+=(--context "$KUBE_CONTEXT")
action="${1:-apply}"

if [[ "$action" == "delete" ]]; then
  kubectl "${ctx[@]}" delete namespace sentriq-demo --ignore-not-found
  exit 0
fi

kubectl "${ctx[@]}" apply -f - <<'YAML'
apiVersion: v1
kind: Namespace
metadata: {name: sentriq-demo}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: orders, namespace: sentriq-demo}
spec:
  replicas: 1
  selector: {matchLabels: {app: orders}}
  template:
    metadata: {labels: {app: orders}}
    spec:
      containers:
      - name: app
        image: busybox:1.36
        command: ["/bin/sh","-c","echo 'INFO starting orders'; echo 'FATAL dial tcp 10.96.4.2:5432: connect: connection refused'; exit 1"]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: web, namespace: sentriq-demo}
spec:
  replicas: 1
  selector: {matchLabels: {app: web}}
  template:
    metadata: {labels: {app: web}}
    spec:
      containers:
      - name: app
        image: nginx:does-not-exist-999
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: healthy, namespace: sentriq-demo}
spec:
  replicas: 1
  selector: {matchLabels: {app: healthy}}
  template:
    metadata: {labels: {app: healthy}}
    spec:
      containers:
      - name: app
        image: busybox:1.36
        command: ["/bin/sh","-c","while true; do echo INFO ok; sleep 5; done"]
YAML
echo "Created. Wait ~1 minute, then click 'Scan now' in SENTRIQ (or wait for the automatic scan)."
