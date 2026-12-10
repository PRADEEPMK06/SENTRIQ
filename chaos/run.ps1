param([ValidateSet("oomkilled","crashloop","imagepull","http500","http503","http504","networkdelay")][string]$Scenario)
$ErrorActionPreference="Stop"
$runId=(Get-Date -Format "yyyyMMdd-HHmmss")
$out=Join-Path $PSScriptRoot "results/$runId"
New-Item -ItemType Directory -Force $out | Out-Null
$injected=(Get-Date).ToUniversalTime().ToString("o")
$manifest=Join-Path $PSScriptRoot "scenarios/$Scenario.yaml"
if(-not (Test-Path $manifest)){ throw "Unknown or missing scenario manifest: $manifest" }
kubectl apply -f $manifest
@{scenario=$Scenario;runId=$runId;injectedAt=$injected;groundTruth=$Scenario}|ConvertTo-Json|Set-Content (Join-Path $out "run.json")
Write-Host "Injected $Scenario; run metadata at $out"
