[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('oomkilled', 'crashloop', 'imagepull', 'http500', 'readiness-fail', 'scale-zero')]
    [string]$Scenario
)

$ErrorActionPreference = 'Stop'

function Invoke-Kubectl {
    param([Parameter(Mandatory)][string[]]$KubectlArgs)

    & kubectl @KubectlArgs
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl $($KubectlArgs -join ' ') failed with exit code $LASTEXITCODE."
    }
}

$CurrentContext = (& kubectl config current-context 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $CurrentContext -ne 'minikube') {
    throw "Refusing chaos injection outside the local minikube context. Current context: '$CurrentContext'."
}

Invoke-Kubectl -KubectlArgs @('get', 'namespace', 'watchshop', '-o', 'name')
Invoke-Kubectl -KubectlArgs @('get', 'deployment', 'watchshop-web', '-n', 'watchshop', '-o', 'name')

$GroundTruthCause = @{
    'oomkilled' = 'Memory limit reduced to 8Mi'
    'crashloop' = 'Container command exits with code 1'
    'imagepull' = 'Configured image tag does not exist'
    'http500' = 'Nginx root route returns HTTP 500'
    'readiness-fail' = 'Readiness probe uses nonexistent path'
    'scale-zero' = 'Deployment replica count set to zero'
}[$Scenario]
$Timestamp = Get-Date -Format o
Write-Host "[$Timestamp] Applying '$Scenario': $GroundTruthCause"

switch ($Scenario) {
    'oomkilled' {
        $Patch = '{"spec":{"template":{"spec":{"containers":[{"name":"watchshop-web","resources":{"requests":{"memory":"4Mi"},"limits":{"memory":"8Mi"}}}]}}}}'
        Invoke-Kubectl -KubectlArgs @('patch', 'deployment', 'watchshop-web', '-n', 'watchshop', '--type=strategic', '-p', $Patch)
    }
    'crashloop' {
        $Patch = '[{"op":"add","path":"/spec/template/spec/containers/0/command","value":["sh","-c","echo fatal config error; exit 1"]}]'
        Invoke-Kubectl -KubectlArgs @('patch', 'deployment', 'watchshop-web', '-n', 'watchshop', '--type=json', '-p', $Patch)
    }
    'imagepull' {
        Invoke-Kubectl -KubectlArgs @('set', 'image', 'deployment/watchshop-web', 'watchshop-web=nginx:1.27-doesnotexist', '-n', 'watchshop')
    }
    'http500' {
        $NginxConfigMap = @'
apiVersion: v1
kind: ConfigMap
metadata:
  name: watchshop-nginx
  namespace: watchshop
data:
  default.conf: |
    server {
      listen 8080;
      server_name _;
      root /usr/share/nginx/html;
      location = /healthz { return 200 "ok\n"; }
      location = /api/health {
        return 200 '{"status":"ok"}';
        add_header Content-Type application/json;
      }
      location / { return 500; }
    }
'@
        $NginxConfigMap | & kubectl apply -f -
        if ($LASTEXITCODE -ne 0) {
            throw 'Could not apply the HTTP 500 nginx ConfigMap.'
        }
        Invoke-Kubectl -KubectlArgs @('rollout', 'restart', 'deployment/watchshop-web', '-n', 'watchshop')
    }
    'readiness-fail' {
        $Patch = '[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-ready"}]'
        Invoke-Kubectl -KubectlArgs @('patch', 'deployment', 'watchshop-web', '-n', 'watchshop', '--type=json', '-p', $Patch)
    }
    'scale-zero' {
        Invoke-Kubectl -KubectlArgs @('scale', 'deployment/watchshop-web', '--replicas=0', '-n', 'watchshop')
    }
}

$WatchshopRoot = Split-Path -Parent $PSScriptRoot
$ResultsDirectory = Join-Path (Split-Path -Parent $WatchshopRoot) 'results'
$ResultsPath = Join-Path $ResultsDirectory 'watchshop-injections.csv'
if (-not (Test-Path -LiteralPath $ResultsDirectory -PathType Container)) {
    New-Item -ItemType Directory -Path $ResultsDirectory -Force | Out-Null
}
if (-not (Test-Path -LiteralPath $ResultsPath -PathType Leaf)) {
    'timestamp,scenario,ground_truth_cause' | Set-Content -LiteralPath $ResultsPath -Encoding utf8
}
$CsvCause = $GroundTruthCause.Replace('"', '""')
('"'+$Timestamp+'","'+$Scenario+'","'+$CsvCause+'"') | Add-Content -LiteralPath $ResultsPath -Encoding utf8
Write-Host "Recorded injection in $ResultsPath"
