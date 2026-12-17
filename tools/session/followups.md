# Reserved CPU follow-ups on Windows

Use the existing local Codex 0.174.0 daemon and the project CPU venv with the `ws` extra. The checkout has one reserved child and one durable queue under `%LOCALAPPDATA%/Fidetype/followups`. A tick reads the loaded thread IDs, the owner's latest turn and input, and the child's identity, queue and status. It can dispatch while the owner is active or after that same turn finishes normally. An unloaded thread waits. Use the same Windows account and checkout for all commands.

## Reserve and arm

In the owning foreground Codex shell, use the host-provided identity. Leave the variable as supplied. Select the existing idle direct child explicitly. Run `probe --thread <reserved-child-uuid>` first and check for `idle direct-input True`. Some spawned v2 workers reject native direct input. A second root or another worker cannot authorize the plan.

```powershell
$python = (Resolve-Path .venv/Scripts/python.exe).Path
$script = (Resolve-Path tools/session/followup.py).Path
if (-not $env:CODEX_THREAD_ID) { throw 'Use the owning foreground Codex shell' }
& $python -I -B $script reserve --owner $env:CODEX_THREAD_ID --worker <reserved-child-uuid>
& $python -I -B $script arm --plan tools/session/briefs/offer-holdout.json
```

The orchestrator asks the child to accept the reservation in one setup turn. In that child's own Codex shell, run `.\.venv\Scripts\python.exe -I -B tools/session/followup.py accept` and finish the turn. Acceptance binds the child's identity and that turn. From then on, use the dispatcher exclusively for this child. Approval and sandbox settings come from the existing thread.

The example contains two assignments. The first reviews the frozen exposed-bank aggregate. The second prepares the holdout training wrapper with synthetic CPU tests once the review has a matching pass receipt. For another assignment, arm a JSON list on stdin with `arm --plan -` or use a named JSON file in `tools/session/briefs/`. Give each job a unique ID, one bounded brief, exact repository-relative read/write files, a `freeze` or `dependency` gate and an optional earlier job ID in `after`. Pre-arm successors in dependency order before yielding. Only the owning shell can arm work.

Include this handoff in every file or stdin brief. The worker makes no Git writes, leaves any edits unstaged and reports the exact paths. Only the orchestrator publishes reviewed changes with the [private-index helper](commit.js) using `node tools/session/commit.js -F <message-file> -- <path1> <path2>`. A read-only review ends with its receipt.

## Record a freeze and recheck

When the author freezes the aggregate, the owner records its SHA-256. The first file listed in `read` is the freeze target. Supply the author's digest. The dispatcher checks that digest locally and pins every other listed input. To let a separate author worker record the receipt directly, the owner adds `--producer <author-child-uuid>` to `arm`. The author must use their own Codex shell. The reserved worker cannot supply its own freeze receipt.

```powershell
& $python -I -B $script ready --job offer-aggregate-review-v1 --sha256 <author-frozen-sha256>
& $python -I -B $script tick
& $python -I -B $script status
```

Each tick claims at most one job or collects a terminal receipt. A successor needs its predecessor's pass. The worker checks its claim, exact turn, sole dispatcher input and sealed files with `begin`. Receipt collection checks those files again. Worker summaries stay in the worker thread. The local database keeps the claim, input digests, turn ID, verdict and terminal receipt digest.

A new or queued owner message holds new sends. The dispatched worker can finish and its receipt can be collected. After answering a status question, the owning foreground shell checks that the queued briefs still apply, then runs `& $python -I -B $script renew`. This binds pending jobs to the current owner input and preserves their freeze receipts. An explicit stop or pause requires `pause` and fresh reservation before new work. Interrupts target only the dispatcher's confirmed worker turn.

If the native owner goal reports `usageLimited`, the dispatcher holds new work and retains the reservation, both parties' existing consent and sealed tickets. Once the native goal reports `active`, renew from the owning foreground shell **after an actual user message in that turn**. First check that the pending briefs still apply, then run `& $python -I -B $script renew`. A native goal continuation can do its own roadmap work, but an automatic turn without a user message has no owner input anchor. Scheduled ticks keep the dispatcher held. A successful renewal lets the next tick apply the usual dependency, worker and claim checks. A paused seat still needs a fresh reservation, and a spent claim keeps its original reconciliation requirements.

The daemon can deliver a submission as soon as it is added. If it stays queued, the dispatcher requests an idle-only start for that specific submission. When the daemon consumes it first, the dispatcher verifies the new turn's sole user message, exact brief and native `clientId` against the durable claim. Each submission is added once. [Codex 0.174.0 queue implementation](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server/src/request_processors/thread_queue_processor.rs)

## Scheduler action and recovery

After independent review, the owner can configure a periodic Task Scheduler action. The following builds the action object only. Use the checkout root as the working directory and run under the logged-in account at normal privilege. A tick exits when its bounded check finishes.

```powershell
$root = (Resolve-Path .).Path
$python = (Resolve-Path .venv/Scripts/python.exe).Path
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $root -Argument '-I -B "tools/session/followup.py" tick'
```

Run `followup.py pause` to persist a stop. To authorize fresh work, reserve again, have the child accept, then arm the new plan. A lost acknowledgement leaves a spent claim and blocks further sends. If the worker's latest turn returned a matching blocked receipt after `begin` failed, the foreground owner can run `reconcile --job <id>`. This records the verified native turn and receipt, closes the job as blocked, cancels pending jobs and pauses the reservation. It preserves the spent claim. For an ambiguous delivery, inspect the actual turn and queue first. Once the worker is idle and the reservation paused, use `retire --job <id>` from the owning shell. Reconcile any remaining queue item before reserving again.
