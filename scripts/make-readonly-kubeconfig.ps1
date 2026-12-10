param(
    [string]$Context = "",
    [string]$OutputPath = (Join-Path $HOME ".kube\sentriq-readonly.kubeconfig")
)

$ErrorActionPreference = "Stop"
$kubectlContext = @()
if ($Context) {
    $kubectlContext = @("--context", $Context)
}

$namespaceManifest = @"
apiVersion: v1
kind: Namespace
metadata:
  name: sentriq-system
"@
$rbacManifest = @"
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
"@

$temporaryFiles = @()
try {
    foreach ($manifest in @($namespaceManifest, $rbacManifest)) {
        $file = [System.IO.Path]::GetTempFileName()
        $temporaryFiles += $file
        [System.IO.File]::WriteAllText($file, $manifest, [System.Text.UTF8Encoding]::new($false))
        kubectl @kubectlContext apply -f $file
        if ($LASTEXITCODE -ne 0) { throw "Unable to apply the read-only service account configuration." }
    }

    $sourceJson = kubectl @kubectlContext config view --raw --minify --flatten -o json
    if ($LASTEXITCODE -ne 0) { throw "Unable to read the selected kubeconfig context." }
    $source = $sourceJson | ConvertFrom-Json
    if (-not $source.clusters -or -not $source.contexts) { throw "The selected kubeconfig context is incomplete." }

    $token = kubectl @kubectlContext create token sentriq-readonly --namespace sentriq-system
    if ($LASTEXITCODE -ne 0 -or -not $token) { throw "Unable to create a token for the read-only service account." }
    $contextName = "sentriq-readonly"
    $cluster = $source.clusters[0].cluster
    $clusterName = $source.clusters[0].name
    $config = @{
        apiVersion = "v1"
        kind = "Config"
        clusters = @(@{ name = $clusterName; cluster = $cluster })
        users = @(@{ name = $contextName; user = @{ token = $token.Trim() } })
        contexts = @(@{ name = $contextName; context = @{ cluster = $clusterName; user = $contextName; namespace = "default" } })
        "current-context" = $contextName
    }
    $resolvedOutput = [System.IO.Path]::GetFullPath($OutputPath)
    $outputDirectory = Split-Path -Parent $resolvedOutput
    if ($outputDirectory) { New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null }
    $json = $config | ConvertTo-Json -Depth 20
    [System.IO.File]::WriteAllText($resolvedOutput, $json, [System.Text.UTF8Encoding]::new($false))
    Write-Host "Read-only kubeconfig written to $resolvedOutput"
    Write-Host "Set KUBECONFIG_HOST_PATH to this file before starting SENTRIQ."
}
finally {
    foreach ($file in $temporaryFiles) {
        Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
    }
}
