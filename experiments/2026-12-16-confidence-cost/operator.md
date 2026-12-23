# Offline confidence timing

Use only after the parent releases the CPU slot and confirms the [plan](plan.md)
and input review. Run from the repo root on the reference Windows machine.
Keep the same private TEMP and default isolation registry throughout.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$py='.venv\Scripts\python.exe'
$dir='experiments/2026-12-16-confidence-cost'
$state=Join-Path $env:TEMP 'confidence-p11-15'
$log=Join-Path $env:TEMP ('confidence-supervisor-'+[guid]::NewGuid().ToString('N'))
$job=Start-Process -FilePath $py -WindowStyle Hidden -PassThru -WorkingDirectory (Get-Location).Path -ArgumentList @('-I','-B',"$dir/launch.py",'--run','--wait-minutes','10') -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err"
$job.Id
```

Each new attempt waits up to 10 minutes by default (1 to 480 allowed).
It samples all CPUs for 20 seconds and requires load below 25%. Busy
samples have a 40-second pause. Unknown load or a conflicting job stops
the supervisor. Each arm uses its own timing process and private directory.
Only measured contamination allows one repeat per arm. Incomplete or
inconsistent evidence stops the supervisor. It keeps the first complete
clean run of each arm and reports both budgets even if either arm fails
quality. The frozen comparator requires both quality checks for success.

Check `Get-Content "$log.out","$log.err" -Tail 10` and `Get-ChildItem "$state*"`.
Request a stop with `New-Item -ItemType File -Path "$state/STOP"`.
The runner stops at a window boundary. Wait for the supervisor to exit.
After approval to resume a confirmed stop, archive the control flag with
`Rename-Item -LiteralPath "$state/STOP" -NewName ("STOP-"+[guid]::NewGuid())`.
Keep every attempt folder and its own STOP. Repeat the command block
after a timeout or acknowledged stop. The supervisor reuses completed arms
and starts a stopped arm from warm-up. Preserve missing or incomplete evidence,
a stale RUNNING marker, or any other failure for parent review.

Read `$state/comparison.json` for the first clean pair and its `success` flag.
Keep logs, receipts, rows and the comparison private. Never reset the history
or launch the plan loop separately.
