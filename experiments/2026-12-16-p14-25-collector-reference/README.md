# P14-25 · Collector reference replay

This is the R6 recovery described in the [P14-21 results](../2026-11-17-p14-21-edit8-rows/results.md).
The [original rule](../2026-11-17-p14-21-edit8-rows/plan.md) still applies.
Use the saved input and profile from the interrupted M4-13 edit-12 attempt.
The job needs no raw recordings, decoding, GPU or external service.

## Preflight

From the checkout root on Windows, use the CPU environment.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$script = 'experiments/2026-12-16-p14-25-collector-reference/reference.py'
.venv\Scripts\python.exe -I -B $script
```

The default mode inspects the two derived P14-21 R6 folders, the historical
prep checks and both existing edit-8 captures. It reads no reference labels
and opens no socket. The [tests](test_reference.py) use generated inputs.

## Check and stop

The December 16 attempt used a hidden process below normal priority.
Its TEMP directory contains `run.pid`, `progress.log`, `aggregate.json`
and, once the wrapper finishes, `exit.txt`. Check only this attempt.

```powershell
$dir = Join-Path $env:TEMP 'p14-25-ref-20261216-2138'
Get-Content (Join-Path $dir 'progress.log') -Tail 4
Test-Path (Join-Path $dir 'exit.txt')
```

The first progress line names a separate scratch directory directly under
TEMP. While active, the monitor reports elapsed time and decision count
about every two minutes. To cancel this attempt only, create its STOP file.

```powershell
$line = Get-Content (Join-Path $dir 'progress.log') -TotalCount 1
if ($line -match '^keep_awake=on scratch=(p14-25-[a-z0-9_]+)$') {
    $scratch = Join-Path $env:TEMP $Matches[1]
    if (Test-Path -LiteralPath $scratch -PathType Container) {
        New-Item -ItemType File -Path (Join-Path $scratch 'STOP')
    }
}
```

The monitor checks every five seconds. An interruption cannot qualify as
a reference. The collector closes the stream and the process releases the
Windows power request. Normal context exit removes private scratch files.
Never copy them or trial text into the repository.

## Restart policy

A real-time stream cannot resume mid-session. There is no automatic retry.
For a separately authorized new attempt, start from the first event using
the same environment and a fresh log directory. The December 16 permission
covered one long attempt only.

```powershell
$dir = Join-Path $env:TEMP ('p14-25-ref-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $dir | Out-Null
$p = Start-Process -WindowStyle Hidden -PassThru -FilePath (Resolve-Path .venv\Scripts\python.exe).Path -ArgumentList '-I','-B','-u',$script,'--run-with-authorized-labels' -RedirectStandardError (Join-Path $dir 'progress.log') -RedirectStandardOutput (Join-Path $dir 'aggregate.json')
# Keep a process handle open so Windows PowerShell can retrieve the exit code.
$handle = $p.Handle
$p.Id | Set-Content (Join-Path $dir 'run.pid')
$p.PriorityClass = 'BelowNormal'
$p.WaitForExit()
if ($null -eq $p.ExitCode) { throw 'No child exit code recorded.' }
$p.ExitCode | Set-Content (Join-Path $dir 'exit.txt')
```

Use that new directory in the check and stop commands. The run flag also
requires permission for the derived M4-01/02 text cache. Labels stay in
memory. The collector uses an ephemeral loopback WebSocket port, requests
Windows keep-awake and refuses to replay if the request fails. Expect
about 37 minutes with a 300-second allowance over the 2,171.5-second
stream. Require a successful exit and a complete aggregate before use.
