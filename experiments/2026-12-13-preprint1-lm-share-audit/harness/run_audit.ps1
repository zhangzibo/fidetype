# The frozen audit (prereg.md): every data set, cheapest first. Refuses to start without a matching freeze.json.
# Launch detached (repo root), only after the freeze:
#   Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','experiments\2026-12-13-preprint1-lm-share-audit\harness\run_audit.ps1'
# Check:  Get-Content <bci-data>\derived\preprint1-audit\run.log -Tail 5   (done when DONE exists)
# Stop:   Stop-Process -Id (Get-Content <bci-data>\derived\preprint1-audit\run.pid)   (also its python child)
# A memory stop writes PAUSED and ends the run without family.json or DONE.
# Resume: launch again; finished rows are skipped. A data set with a <ds>-CAP file is skipped for good.
$ErrorActionPreference = 'Stop'
$Repo = Resolve-Path (Join-Path $PSScriptRoot '..\..\..')
Set-Location $Repo
$Data = if ($env:FIDETYPE_BCI_DATA) { $env:FIDETYPE_BCI_DATA } else { Join-Path $HOME 'bci-data' }
$Out = Join-Path $Data 'derived\preprint1-audit'
New-Item -ItemType Directory -Force $Out | Out-Null
$Log = Join-Path $Out 'run.log'
$PID | Out-File -Encoding ascii (Join-Path $Out 'run.pid')
Remove-Item (Join-Path $Out 'DONE') -ErrorAction SilentlyContinue
$env:OMP_NUM_THREADS = '1'; $env:HIP_VISIBLE_DEVICES = '-1'; $env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'; $env:MKL_NUM_THREADS = '1'
$H = 'experiments\2026-12-13-preprint1-lm-share-audit\harness'
$RepoPy = '.venv\Scripts\python.exe'
$TorchPy = 'C:\venvs\fidetype-rocm\Scripts\python.exe'

function Invoke-Step([string]$Py, [string]$Name, [string[]]$Arguments) {
    "$(Get-Date -Format s) start $Name" | Add-Content -Encoding utf8 $Log
    $p = Start-Process -FilePath $Py -ArgumentList (@('-I') + $Arguments + @('--part', 'audit')) -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $Out "$Name.out") -RedirectStandardError (Join-Path $Out "$Name.err")
    if ($p.ExitCode -eq 75) {
        "$(Get-Date -Format s) PAUSED in ${Name}: free memory below 2 GiB; launch again to resume" | Add-Content -Encoding utf8 $Log
        'memory' | Out-File -Encoding ascii (Join-Path $Out 'PAUSED')
        exit 75
    }
    if ($p.ExitCode -ne 0) { "$(Get-Date -Format s) FAULT in $Name (exit $($p.ExitCode))" | Add-Content -Encoding utf8 $Log }
    return $p.ExitCode -eq 0
}
Remove-Item (Join-Path $Out 'PAUSED') -ErrorAction SilentlyContinue

foreach ($Ds in 'hw', 'e2q', 'ge', 't12', 't15', 'sb') {
    if (Test-Path (Join-Path $Out "$Ds-CAP")) { continue }
    $NbestPy = if ($Ds -in 'sb', 'ge') { $TorchPy } else { $RepoPy }
    $TextPy = if ($Ds -eq 'sb') { $TorchPy } else { $RepoPy }
    $ok = (Invoke-Step $NbestPy "$Ds-decode" @("$H\harness.py", 'decode', $Ds)) -and
        (Invoke-Step $RepoPy "$Ds-llm" @("$H\harness.py", 'llm', $Ds)) -and
        (Invoke-Step $TextPy "$Ds-overlap" @("$H\overlap.py", $Ds)) -and
        (Invoke-Step $RepoPy "$Ds-score" @("$H\harness.py", 'score', $Ds)) -and
        (Invoke-Step $RepoPy "$Ds-surprisal" @("$H\per_word.py", 'surprisal', $Ds)) -and
        (Invoke-Step $RepoPy "$Ds-words" @("$H\per_word.py", 'score', $Ds)) -and
        (Invoke-Step $RepoPy "$Ds-tool" @("$H\secondary.py", $Ds))
    if (-not $ok) { "$(Get-Date -Format s) $Ds not completed" | Add-Content -Encoding utf8 $Log }
}
[void](Invoke-Step $RepoPy 'family' @("$H\harness.py", 'family', 'all'))
Get-Date -Format s | Out-File -Encoding ascii (Join-Path $Out 'DONE')
