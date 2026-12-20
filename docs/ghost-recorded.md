# Replay held-out EEG into the work log

Use a source checkout with NumPy, SciPy and the Python `sign` extra.
Set `FIDETYPE_BCI_DATA` to the private local data root or use `~/bci-data`.
Use one CPU thread. This command explicitly enables EEG for this offline run.

```sh
python -I tools/ghost/recorded.py --allow-eeg
```

Enter a new long passphrase when prompted. For unattended runs use
`--password-stdin` with a private local pipe. Keep passphrases out of command
lines, scripts and logs. The command creates a new random directory in
`derived/ghost-replay`. It reports the directory name after verifying every
event in the reopened log. An incomplete directory has no `summary.json`.
Open a verified archive with the [read-only work log](../apps/ghost-worklog/README.md).
The archive contains encrypted derived events and encrypted per-event write
timings. Only aggregate counts and timing statistics go into the summary.
No samples, target text, personal identifiers or fitted models are saved.

## Recording splits

Use `--dataset errp` or `--dataset p300` for a single set. The default runs both.
Fit a fresh model for each person. These splits test later recordings of
the same person. They do not measure generalization to new people.

| Input and use | Fit | Calibration | Replay |
|---|---|---|---|
| [BNCI 013-2015](https://bnci-horizon-2020.eu/database/data-sets), CC BY-NC-ND 4.0, **internal benchmark** only | Session 1 runs 1–9 | Session 1 run 10 | Session 2, all ten runs |
| [bigP3BCI Study A](https://doi.org/10.13026/0byy-ry86), CC BY 4.0 | Row-column Train 1–4 | Train 5 | All five Test recordings |

The local inputs are in `raw/bnci-013-2015` and
`raw/bigp3bci/bigP3BCI-data/StudyA`. No download takes place.
The internal benchmark maps observed correct and erroneous actions to
one common marker. The speller uses flash onset. The detector sees no
held-out target or correctness label. Surprise here is a P300 proxy.

## Timing and interpretation

Accelerated replay reuses the marker window, v1 detector, JSON round trip and
intent guard in process. It uses a virtual sample clock and does not publish
EEG or wait in real time. The required 800 ms observation window is added
to measured processing time. Marker to guard includes epoch selection,
prediction, serialization and policy. Marker to log includes validation and
encrypted file append through close. Timing receipts are encrypted afterwards
to avoid measuring their own writes. These estimates exclude file loading,
fitting, device lag, display lag, LSL transport and OS disk flushes.

The guard suppresses every detector abstention. A high probability alone
cannot override it. An offer is a review indication only. No action executes.
The work log separates EEG archives from the simulated webcam demo.
