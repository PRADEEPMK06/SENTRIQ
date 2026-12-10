$ErrorActionPreference = 'Stop'

$WatchshopRoot = Split-Path -Parent $PSScriptRoot
$K8sPath = Join-Path $WatchshopRoot 'k8s'
$NamespacePath = Join-Path $K8sPath 'namespace.yaml'
$SitePath = Join-Path $WatchshopRoot 'site\index.html'

function Invoke-Kubectl {
    param([Parameter(Mandatory)][string[]]$KubectlArgs)

    & kubectl @KubectlArgs
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl $($KubectlArgs -join ' ') failed with exit code $LASTEXITCODE."
    }
}

$MinikubeStatus = & minikube status 2>&1 | Out-String
if ($LASTEXITCODE -ne 0 -or $MinikubeStatus -notmatch '(?m)^host:\s+Running\s*$') {
    throw "Minikube is not running. Start the existing cluster with: minikube start --driver=docker"
}

$CurrentContext = (& kubectl config current-context 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $CurrentContext -ne 'minikube') {
    throw "Refusing to deploy outside the local minikube context. Select it with: kubectl config use-context minikube"
}

if (-not (Test-Path -LiteralPath $SitePath -PathType Leaf)) {
    throw "The supplied site page was not found at $SitePath"
}

Invoke-Kubectl -KubectlArgs @('apply', '-f', $NamespacePath)

$CreateConfigMapArgs = @(
    'create', 'configmap', 'watchshop-site',
    '--namespace', 'watchshop',
    ("--from-file=index.html={0}" -f $SitePath),
    '--dry-run=client', '-o', 'yaml'
)
$SiteConfigMap = & kubectl @CreateConfigMapArgs
if ($LASTEXITCODE -ne 0) {
    throw 'Could not generate the watchshop-site ConfigMap.'
}
$SiteConfigMap | & kubectl apply -f -
if ($LASTEXITCODE -ne 0) {
    throw 'Could not apply the watchshop-site ConfigMap.'
}

Invoke-Kubectl -KubectlArgs @('apply', '-f', $K8sPath)
Invoke-Kubectl -KubectlArgs @('rollout', 'restart', 'deployment/watchshop-web', '-n', 'watchshop')
Invoke-Kubectl -KubectlArgs @('rollout', 'status', 'deployment/watchshop-web', '-n', 'watchshop', '--timeout=180s')

Write-Host ''
Write-Host 'Watchshop is deployed in namespace watchshop.'
Write-Host 'In another PowerShell window, access it with:'
Write-Host 'kubectl port-forward -n watchshop svc/watchshop-web 8081:80'
Write-Host 'Then open http://127.0.0.1:8081'
