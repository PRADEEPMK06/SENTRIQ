param(
    [string]$Context = ""
)

$ErrorActionPreference = "Stop"
$helmContext = @()
$kubectlContext = @()
if ($Context) {
    $helmContext = @("--kube-context", $Context)
    $kubectlContext = @("--context", $Context)
}

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
if ($LASTEXITCODE -ne 0) { throw "Unable to add the Prometheus Helm repository." }
helm repo add grafana https://grafana.github.io/helm-charts --force-update
if ($LASTEXITCODE -ne 0) { throw "Unable to add the Grafana Helm repository." }
helm repo update
if ($LASTEXITCODE -ne 0) { throw "Unable to update Helm repositories." }

helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack `
    --namespace monitoring --create-namespace `
    --set-string prometheus.prometheusSpec.podMetadata.labels.sentriq-prometheus=true `
    --wait --timeout 10m @helmContext
if ($LASTEXITCODE -ne 0) { throw "Unable to install kube-prometheus-stack." }

$prometheusService = @"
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
"@
$serviceFile = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($serviceFile, $prometheusService, [System.Text.UTF8Encoding]::new($false))
    kubectl @kubectlContext apply -f $serviceFile
    if ($LASTEXITCODE -ne 0) { throw "Unable to apply the stable Prometheus Service." }
}
finally {
    Remove-Item -LiteralPath $serviceFile -Force -ErrorAction SilentlyContinue
}

helm upgrade --install loki grafana/loki --namespace monitoring --create-namespace `
    --set loki.auth_enabled=false --set deploymentMode=SingleBinary --set singleBinary.replicas=1 `
    --wait --timeout 10m @helmContext
if ($LASTEXITCODE -ne 0) { throw "Unable to install Loki." }

Write-Host "Monitoring is installed in namespace monitoring."
Write-Host "SENTRIQ defaults: Prometheus service monitoring/prometheus:9090; Loki service monitoring/loki:3100."
