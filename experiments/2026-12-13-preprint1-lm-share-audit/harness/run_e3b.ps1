# Pilot E3b: tier harness on dev items for one data set (e2q, sb, hw, ge, t12 or t15), three stages, with resume.
# Launch detached (repo root):
#   Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','experiments\2026-12-13-preprint1-lm-share-audit\harness\run_e3b.ps1','-Ds','e2q'
# Check:  Get-Content <bci-data>\derived\preprint1-e3b\<ds>-run.log -Tail 5   (done when <ds>-DONE exists)
# Stop:   Stop-Process -Id (Get-Content <bci-data>\derived\preprint1-e3b\<ds>-run.pid)
# Resume: launch again; each stage skips the items in its checkpoint file.
param([Parameter(Mandatory = $true)][ValidateSet('e2q', 'sb', 'hw', 'ge', 't12', 't15')][string]$Ds)

$ErrorActionPreference = 'Stop'
$Repo = Resolve-Path (Join-Path $PSScriptRoot '..\..\..')
Set-Location $Repo
$Data = if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $HOME 'bci-data' }
$Out = Join-Path $Data 'derived\preprint1-e3b'
New-Item -ItemType Directory -Force $Out | Out-Null
$Log = Join-Path $Out "$Ds-run.log"
$PID | Out-File -Encoding ascii (Join-Path $Out "$Ds-run.pid")
Remove-Item (Join-Path $Out "$Ds-DONE"), (Join-Path $Out "$Ds-FAULT") -ErrorAction SilentlyContinue

$env:OMP_NUM_THREADS = '1'; $env:HIP_VISIBLE_DEVICES = '-1'; $env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'; $env:MKL_NUM_THREADS = '1'
$Script = 'experiments\2026-12-13-preprint1-lm-share-audit\harness\harness.py'
$RepoPy = '.venv\Scripts\python.exe'
$TorchPy = 'C:\venvs\fidetype-rocm\Scripts\python.exe'
$NbestPy = if ($Ds -in 'sb', 'ge') { $TorchPy } else { $RepoPy }

function Invoke-Stage([string]$Py, [string]$Stage) {
    "$(Get-Date -Format s) start $Stage $Ds" | Add-Content -Encoding utf8 $Log
    $errFile = Join-Path $Out "$Ds-$Stage.err"
    $p = Start-Process -FilePath $Py -ArgumentList @('-I', $Script, $Stage, $Ds) -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $Out "$Ds-$Stage.out") -RedirectStandardError $errFile
    Get-Content (Join-Path $Out "$Ds-$Stage.out") -ErrorAction SilentlyContinue | Add-Content -Encoding utf8 $Log
    if ($p.ExitCode -ne 0) {
        "$(Get-Date -Format s) FAULT in $Stage (exit $($p.ExitCode)); see $errFile" | Add-Content -Encoding utf8 $Log
        "$Stage exit $($p.ExitCode)" | Out-File -Encoding ascii (Join-Path $Out "$Ds-FAULT")
        exit 1
    }
}

Invoke-Stage $NbestPy 'decode'
Invoke-Stage $RepoPy 'llm'
Invoke-Stage $RepoPy 'score'
"$(Get-Date -Format s) DONE" | Add-Content -Encoding utf8 $Log
Get-Date -Format s | Out-File -Encoding ascii (Join-Path $Out "$Ds-DONE")
