# Try the ghost layer with simulated signals

Follow one event from a sensor replay to a decision. Then search a
simulated workday and see how a gate handles an agent's mistakes.
All three demos run locally on a CPU. You need no headset, camera,
account, API key or downloaded recordings.

## Install from source

Use Python 3.12 on Windows or Linux x86-64. Open a terminal in a
[checkout of the repository](https://github.com/zhangzibo/fidetype).
The demo scripts are in the checkout. Run each command from its root.

**Windows PowerShell**

```powershell
python -m venv .venv-ghost
.\.venv-ghost\Scripts\Activate.ps1
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
python -m pip install -e ".[brainflow,lsl,sign]"
```

**Linux**

```sh
python3.12 -m venv .venv-ghost
. .venv-ghost/bin/activate
export OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
python -m pip install -e ".[brainflow,lsl,sign]"
```

Keep the environment active for all three demos. If the streaming library
fails to load, see [Lab Streaming Layer setup](lsl.md).

## 1. Replay a signal

```sh
python -I tools/ghost/replay.py --synthetic
```

BrainFlow generates samples. A marker selects a short window. A stub
detector produces a state event on a local stream. Look for
`"decision": "ABSTAIN"`. This is expected. The stub has no evidence
to offer. The delay field measures processing after the window is ready.
The marker-to-guard time includes the wait for the samples.

## 2. Search a workday

```sh
python -I apps/ghost-worklog/app.py --demo --query "yesterday design"
```

Look for a design entry from yesterday. This demo writes a temporary
encrypted log, reopens it, searches it and removes it. The ranking uses
scripted scores. It does not infer what mattered to you.

## 3. Gate a simulated tool call

```sh
python -I tools/ghost/firewall.py
```

Look for nine previews. The fake agent makes four planted mistakes.
One mistake gets through, so the gate still needs human oversight.
A **do** can invoke a local test
function. **Confirm** holds the request for review. **Block** refuses it.
If EEG quality fails or the detector abstains, undoable actions require
confirmation and irreversible actions are blocked.

## Optional practice with the adaptive assistant

Generate an offline [review desk](../apps/ghost-assistant/README.md) with fictional packing slips. Use a fresh local output path outside the checkout.

```powershell
python -I -B apps/ghost-assistant/app.py --output "$env:TEMP/review-desk.html"
```

Open the HTML file. Compare the requested and packed quantities on four slips. Try the same batch with **Fixed** to see which slips a regular schedule would select. Your score measures your decisions. The queue comparison measures which slips were offered for review. All cues in this exercise are synthetic.

## Privacy and limits

See [how to read a ghost score](ghost-confidence.md) for the limits of each
signal and what to show when a detector abstains.

The [work log](../apps/ghost-worklog/README.md) starts locked with signals
off. Enable signals individually. The default is local, encrypted storage
of derived events, with no raw video or telemetry. Use **Delete all** to
remove a saved archive. Keep private folders outside cloud sync. Local
streams can be read by other software on the same machine. See the
[data flow](ghost-data-flow.md).

- Evidence for the [error gate](ghost-action-gate.md) is replay only.
  The error signal was evaluated on a non-commercial **internal benchmark**.
  A signal measured after an action cannot undo it. No live safety claim
  follows from these demos.
- Muscle-signal confirmation failed its held-out test. Do not use it to
  authorize actions.
- There are no emotion outputs. Do not use this for workplace or school
  emotion monitoring.
