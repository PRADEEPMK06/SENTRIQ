$ErrorActionPreference = 'Stop'

function Write-KubectlResult {
    param([Parameter(Mandatory)][string[]]$KubectlArgs)

    $Output = & kubectl @KubectlArgs 2>&1
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -ne 0) {
        Write-Host "kubectl $($KubectlArgs -join ' ') failed (exit $ExitCode)."
    }
    if ($Output) {
        $Output | ForEach-Object { Write-Host $_ }
    }
}

Write-Host '=== Watchshop status ==='
$MinikubeStatus = & minikube status 2>&1
$MinikubeExitCode = $LASTEXITCODE
$MinikubeStatus | ForEach-Object { Write-Host $_ }
if ($MinikubeExitCode -ne 0) {
    Write-Host 'Minikube is not running; start it with: minikube start --driver=docker'
    return
}

$CurrentContext = (& kubectl config current-context 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $CurrentContext -ne 'minikube') {
    Write-Host "Current context is '$CurrentContext'; select local context with: kubectl config use-context minikube"
    return
}

Write-Host ''
Write-Host '--- Pods: readiness, restarts, node ---'
Write-KubectlResult -KubectlArgs @(
    'get', 'pods', '-n', 'watchshop',
    '-o', 'custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[*].ready,RESTARTS:.status.containerStatuses[*].restartCount,NODE:.spec.nodeName'
)

Write-Host ''
Write-Host '--- Deployment ---'
Write-KubectlResult -KubectlArgs @('get', 'deployment', 'watchshop-web', '-n', 'watchshop', '-o', 'wide')

Write-Host ''
Write-Host '--- Recent warning events ---'
$WarningsJson = & kubectl get events -n watchshop --field-selector=type=Warning --sort-by=.lastTimestamp -o json
$WarningsExitCode = $LASTEXITCODE
if ($WarningsExitCode -ne 0) {
    Write-Host 'Could not retrieve warning events.'
} else {
    $WarningItems = @((($WarningsJson | Out-String) | ConvertFrom-Json).items)
    if ($WarningItems.Count -eq 0) {
        Write-Host 'No warning events.'
    } else {
        $WarningItems | Select-Object -Last 8 | ForEach-Object {
            Write-Host "$($_.lastTimestamp) $($_.reason) $($_.involvedObject.name) (count $($_.count)): $($_.message)"
        }
    }
}

Write-Host ''
Write-Host '--- HTTP check: /healthz via temporary port-forward ---'
$LocalPort = 18081
$KubectlArguments = @(
    'port-forward', '--address', '127.0.0.1',
    '-n', 'watchshop', 'svc/watchshop-web', "${LocalPort}:80"
)
$PortForwardJob = Start-Job -ScriptBlock {
    param([string[]]$Arguments)
    & kubectl @Arguments
} -ArgumentList (,$KubectlArguments)

$HttpChecked = $false
$LastConnectionError = ''
try {
    for ($Attempt = 0; $Attempt -lt 12; $Attempt++) {
        if ($PortForwardJob.State -ne 'Running') {
            $ForwardOutput = Receive-Job -Job $PortForwardJob -ErrorAction SilentlyContinue
            if ($ForwardOutput) {
                $ForwardOutput | ForEach-Object { Write-Host $_ }
            }
            break
        }

        try {
            $Request = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$LocalPort/healthz")
            $Request.Timeout = 1500
            $Response = $Request.GetResponse()
            $StatusCode = [int]$Response.StatusCode
            $Response.Close()
            $HttpChecked = $true
            if ($StatusCode -eq 200) {
                Write-Host "HTTP /healthz: PASS ($StatusCode)"
            } else {
                Write-Host "HTTP /healthz: FAIL ($StatusCode)"
            }
            break
        } catch [System.Net.WebException] {
            if ($_.Exception.Response -is [System.Net.HttpWebResponse]) {
                $StatusCode = [int]$_.Exception.Response.StatusCode
                $_.Exception.Response.Close()
                $HttpChecked = $true
                Write-Host "HTTP /healthz: FAIL ($StatusCode)"
                break
            }
            $LastConnectionError = $_.Exception.Message
        }

        Start-Sleep -Milliseconds 500
    }

    if (-not $HttpChecked) {
        $Message = 'HTTP check failed: no response through the port-forward.'
        if ($LastConnectionError) {
            $Message = "HTTP check failed: $LastConnectionError"
        }
        Write-Host $Message
    }

    if ($PortForwardJob.State -eq 'Running') {
        try {
            $HomeRequest = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$LocalPort/")
            $HomeRequest.Timeout = 3000
            $HomeResponse = $HomeRequest.GetResponse()
            $HomeStatusCode = [int]$HomeResponse.StatusCode
            $HomeResponse.Close()
            if ($HomeStatusCode -eq 200) {
                Write-Host "HTTP / (watch page): PASS ($HomeStatusCode)"
            } else {
                Write-Host "HTTP / (watch page): FAIL ($HomeStatusCode)"
            }
        } catch [System.Net.WebException] {
            if ($_.Exception.Response -is [System.Net.HttpWebResponse]) {
                $HomeStatusCode = [int]$_.Exception.Response.StatusCode
                $_.Exception.Response.Close()
                Write-Host "HTTP / (watch page): FAIL ($HomeStatusCode)"
            } else {
                Write-Host "HTTP / (watch page): FAIL ($($_.Exception.Message))"
            }
        }
    } else {
        Write-Host 'HTTP / (watch page): skipped because the port-forward stopped.'
    }
} finally {
    Stop-Job -Job $PortForwardJob -ErrorAction SilentlyContinue
    Remove-Job -Job $PortForwardJob -Force -ErrorAction SilentlyContinue
}
