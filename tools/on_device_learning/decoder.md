# Local key decoder replay

Run from the repository root in PowerShell using the CPU environment. Both demos generate two-channel examples in memory. The first changes the sensor pattern for two keys. The second also supplies a later session of incorrect corrections to exercise refusal.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$py = '.venv\Scripts\python.exe'
$dir = 'tools/on_device_learning'
& $py -I -B "$dir/decoder.py" --demo accept
& $py -I -B "$dir/decoder.py" --demo refuse
& $py -I -B -m pytest --noconftest -p no:cacheprovider -q "$dir/test_decoder.py"
```

The [fixed-decoder replay](README.md) learns a guard from scored alternatives. This separate tool fits the SDK's shrinkage LDA key decoder on segmented EMG windows. It needs known key onsets and one corrected or reference key per window. It does no onset detection, sentence decoding, typing or model persistence.

## Check training split membership before replay

For the emg2qwerty research replay, use [replay_training](training_sessions.py)
with the frozen roster, the matching SDK metadata rows as a tuple in roster
order, and the same local session provider as in [key_sessions](key_sessions.py).
Use one profile and only training sessions from the Fidetype 0.2 split.
This is a local diagnostic with simulated corrections and known key onsets.
It has no standing as a score on the upstream benchmark.

The entire roster must match the published training entries and the profile
before the provider opens a file. For each returned file the adapter checks
its identity and matches the file size and metadata counts to the registered
fingerprint before reading signal windows. The existing replay checks timing,
window overlap and label roles. Supply independently verified immutable
recordings and metadata. The split fingerprint does not authenticate file
contents. Keep private inputs offline and use OS network isolation. The
report lists split verification CPU seconds separately. The per-session
clock includes the corresponding file checks.

The published split contains 927 training sessions for 108 profiles. At most
105 profiles can supply setup and one later session, and 104 can supply
setup and two later sessions. There are at most 819 sessions after setup.
These are counts from the split file alone. They do not establish chronology,
window counts, source eligibility, a wrong-commit bound or adaptation quality.

## Approved training-file check, 2027-01-02

Research only, emg2qwerty, Sivakumar et al., CC BY-NC-SA 4.0.
Select three training sessions on distinct dates from one profile. Among
all such triples minimize the vector of absolute distances from the median
training file size, sorted largest distance first. Break ties by group hash
and then sorted names. This fixes the trio before reading any recording.

All three files and the catalog matched their manifest sizes and SHA-256.
The selected catalog rows reproduced all three training fingerprints.
Substituting counts from the recordings reproduced none. Use the original
catalog as the SDK does. The files contain 14,687 keystrokes versus 14,700
in the catalog. Counts from the files cannot replace catalog metadata.

Across 6,354,035 samples the time-gap check found no violations. The fixed
greedy selector counted 7,807 nonoverlapping candidate windows before the
session timing gate. One later session had two tied key-downs. The full
roster fails. Never drop ties or silently remove the failed session.
Setup and one later session passed timing with 5,119 windows combined.
Independent verification reproduced the result.

These counts do not establish window quality, a deployment claim or a
wrong-commit bound. A smaller run would require its own approved roster,
source and device checks, OS network isolation and resource limits.
No training or predictions were performed.

## Local input

Pipe UTF-8 JSON Lines to stdin. For a local input file outside the repository, set `$localFile` in PowerShell and use the following command. The schema uses ASCII keys and numeric arrays.

```powershell
Get-Content -LiteralPath $localFile -Encoding UTF8 | & $py -I -B "$dir/decoder.py" --stdin
```

Start with a header like `{"schema":"local-key-decoder/1","rate_hz":2000,"channels":2,"held":[20,20]}`. Use one profile, one channel order and gain convention, and 1–32 channels. Each positive integer in `held` gives the size of a later session's evaluation suffix. Supply the following rows in chronological order with exactly these fields.

| Field | Required value |
|---|---|
| `session`, `index` | Session 0 for setup, then 1 through the length of `held`. Item indices start at 0 each session and increase by one across all roles. |
| `role`, `label_source` | Setup has 128 `base` rows with `reference`. Each later session has 128 `fit` rows with `correction`, then 48 `check` and the declared number of `evaluate` rows, both with `reference`. |
| `unit`, `start` | A unique opaque 64-character lowercase hex digest for the source event and its nonnegative window start in session samples. Use nonoverlapping windows. Exact window duplicates are rejected across all sessions. |
| `window` | 400 frames of finite numbers, each a list of channel values. Use the 150 ms before and 50 ms from key onset at 2 kHz. |
| `key` | One SDK key code from `fidetype.adapters.kt_semg.KEY_VOCAB`, such as `KeyA`, `Space` or `Backspace`. Editing keys count as individual keys. |

The producer must verify source rights, profile, event identity, chronology and alignment. Choose the roster and nonoverlap rule before scoring. The tool cannot verify their provenance. Do not supply names or free text. Data, models and ledger stay in process memory. Only aggregate JSON goes to stdout. The generated CLI tests deny Python socket calls, subprocesses and file writes. Use OS network isolation for actual inputs.

## How to interpret the report

1. Setup trains an incumbent. Each new proposal refits from that session's correction prefix alone. The SDK computes two half-window log-RMS vectors and fits scaling on the training rows. Each fit needs at least two classes and nonsingular regularized covariance. Unseen keys retain the SDK prior floor.
2. Both decoders score the same fresh check rows. The score is the top key posterior. The evidence gate requires mean absolute `tanh(early − late)` over channels above 0.5, using the two log-RMS vectors. This heuristic screens for temporal contrast and has no calibrated probability interpretation. A weak signal can leave little coverage.
3. The SDK's `GuardedUpdateLoop` applies its paired decoder noninferiority test on exact key errors and calibrates a session threshold with alpha 0.05 and delta 0.10. Both decoders see the same 100 uniform noise windows in [−1, 1] and 128 fit windows with frames permuted jointly across channels. The seed is the session number. Each control allows at most floor(0.05 × count) commits. Only an accepted proposal replaces the decoder. After refusal, the incumbent needs its own successful controls. A refused fallback or infeasible threshold prevents commits. Each live proposal and decision is checked against the in-memory ledger.
4. Only then does the tool read evaluation rows. The before arm keeps that day's incoming decoder with fresh checks and a copy of the online risk state. The after arm follows the gate. Each arm observes complete commit feedback after deciding each key. This updates online risk control and alarms. Only the live risk state carries forward. Check and evaluation rows never enter model fits or null generation.
5. Each arm pools errors and wrong commits over all evaluation keys, including noncommits in the denominator. Read the 5% point check alongside coverage, precision and the sparse-commit flag. Zero commits give null precision. The descriptive 95% Clopper–Pearson interval assumes independent trials. Session dependence can invalidate it. The SDK's separate online certificate covers observed tickets only and can be null. These key-level diagnostics do not establish sentence-level safety or deployment performance.

Process CPU seconds include validation, feature extraction, training, paired checks, controls and ledger verification. The 600-second budget applies separately to setup and each adaptation. It excludes evaluation, upstream processing and blocked I/O. The tool checks the budget at boundaries and cannot interrupt an SDK call. Exit 2 means invalid or incomplete input, a processing failure or a budget overrun. A completed replay can include refusals and missed point criteria.
