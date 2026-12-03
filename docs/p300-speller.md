# P300 speller: replay, classifier, trust guard, text

A P300 speller is the most common non-invasive typing BCI. The screen shows a grid of characters. Rows and columns flash in random order. The user looks at one character. When its row or column flashes, the EEG shows a positive wave about 300 ms later (the P300). The speller adds up the evidence over many flashes and picks a character.

This page shows the Fidetype trust layer on a public P300 speller dataset. For each character the trust layer decides:

| Decision | What the user sees | When |
|---|---|---|
| **Commit** | the character is typed | the evidence is strong enough for the calibrated limit |
| **Offer** | the character is suggested; the user accepts or rejects it | the evidence is medium |
| **Withhold** | nothing | the evidence is weak, or the user did not look at any character |

The rule: never put words in the user's mouth. A wrong commit is the error that the trust layer limits.

## Run it

Without data (synthetic runs, about 5 seconds on a laptop CPU):

```
python -m fidetype.demo.p300_speller --synthetic
```

With the public dataset (about 20 seconds for 13 participants):

```
python -m fidetype.demo.p300_speller --data <folder>/bigP3BCI-data --out p300-out
```

Options: `--sequences N` (use only the first N flash sequences of each character; fewer sequences give a faster but weaker speller), `--subjects A_01 A_02` (only these participants), `--paradigm RC|CB|RD`, `--study A`, `--alpha 0.05`, `--delta 0.1`, `--out DIR`. Without `--data`, the command looks in `$FIDETYPE_DATA/raw/bigp3bci/bigP3BCI-data` (default `~/bci-data`).

With `--out`, the command writes:

- `nts/run-NNN.jsonl`: one NTS stream per test run (see [Stream format](#stream-format)).
- `trust-config.json`: the frozen trust configuration.
- `audit.jsonl`: one record per trust decision.
- `sheet.txt`: the guarantee sheet (what holds, under which assumptions, and the null-control results).
- `results.json`: the numbers below.

Each test word prints as one line. Committed characters show as they are, offered characters in parentheses, withheld characters as `_`:

```
  A_03  intended 'TOWARDS'      shown 'TOWA_D_'
  A_17  intended '5149736'      shown '5__9__6'
```

## Data

| | |
|---|---|
| Dataset | bigP3BCI, version 1.0.0, PhysioNet, [doi:10.13026/0byy-ry86](https://doi.org/10.13026/0byy-ry86) |
| Licence | CC BY 4.0 (attribution required; commercial use allowed) |
| Subset | Study A: 13 participants, 9 x 8 grid (72 items), row-column paradigm (`RC`), 5 calibration runs and 5 test runs per participant, 7 flash sequences per character, 32 EEG channels at 256 Hz |
| Size | 130 EDF+ files, 1 068 674 412 bytes |
| Checksums | every file has a SHA-256 in the dataset's `SHA256SUMS.txt`; our list is [`bigp3bci-physionet-1.0.0-study-a-rc.json`](../src/fidetype/benchmark/hub/manifests/bigp3bci-physionet-1.0.0-study-a-rc.json) |

Download the subset (no login):

```bash
mkdir -p bigp3bci && cd bigp3bci
curl -sLO https://physionet.org/files/bigp3bci/1.0.0/SHA256SUMS.txt
grep "StudyA/.*/RC/" SHA256SUMS.txt > subset.sha256
awk '{print $2}' subset.sha256 | while read f; do
  mkdir -p "$(dirname "$f")"
  curl -sL --fail -o "$f" "https://physionet.org/files/bigp3bci/1.0.0/$f"
done
sha256sum -c subset.sha256
```

The files hold EEG of real participants. Do not upload them to other places. Fidetype never writes the target characters or the participant folder names into a stream.

## How it works

```
EDF+ run  ->  flashes + EEG  ->  flash classifier  ->  item posteriors  ->  NTS stream  ->  trust guard  ->  text
(adapter)                       (shrinkage LDA)      (+ "no selection")   (file)          (calibrated)
```

1. **Replay.** [`fidetype.adapters.bigp3bci`](../src/fidetype/adapters/bigp3bci.py) reads each EDF+ file with the built-in EDF reader. It finds the flashes (`StimulusBegin`), the items that each flash lights (`<label>_<row>_<col>` signals) and the character trials (`PhaseInSequence`). The target signals (`StimulusType`, `CurrentTarget`) are ground truth. They are used only to fit and to score.
2. **Classifier.** For each flash: the mean EEG amplitude in 16 bins from 0 to 0.8 s after the flash, on all channels, after a causal 1 s high-pass. A shrinkage LDA (Ledoit-Wolf, NumPy only) separates target flashes from non-target flashes. A Gaussian model of the LDA scores turns each flash into a log-likelihood ratio.
3. **Item posteriors.** The score of an item is the sum of the ratios of the flashes that lit it. One extra class, "no selection" (prior 0.5, ratio 0), stands for "the user looked at no item". Without it, a trial with no response anywhere can still look sure, because the posterior is normalised over the items only.
4. **NTS stream.** Each test run becomes an NTS JSON Lines file. The trust guard reads the `hypothesis` events of the file, not the decoder output in memory.
5. **Trust guard.** One guard for all participants, calibrated with [`fidetype.trust.calibrate`](trust-quickstart.md) (n-best route, alpha 0.05, delta 0.1). The calibration items are leave-one-run-out outputs on the calibration runs (468 characters). Each participant's own decoder makes them. The test runs are never used for calibration.

### Null inputs

The n-best route needs the decoder output on null input. The demo uses "no attention": every flash gets a held-out non-target score of the same participant. This is a user who looks away from the grid. The guard must not type then.

A second, harder null input is a diagnostic only: the flash scores of a real trial, shuffled over its flashes. Strong responses then fall on random rows and columns. This does not match a physical situation, but it shows how often a decoder with strong responses commits by chance. The numbers are in the table.

## Results (Study A, 13 participants)

Test set: the 5 test runs of each participant, 468 characters. Calibration: the 5 calibration runs, 468 characters. Wrong-commit rate = wrong commits / all characters (the quantity that the guarantee limits). Reproduce with `--sequences N`.

| Flash sequences per character | 7 (all) | 3 | 2 |
|---|---|---|---|
| Best-item accuracy (decoder alone) | 0.874 | 0.671 | 0.562 |
| Top-1 is "no selection" | 44 | 133 | 211 |
| Commit | 296 (63.2 %) | 168 (35.9 %) | 134 (28.6 %) |
| Offer | 0 | 81 (17.3 %) | 123 (26.3 %) |
| Withhold | 172 (36.8 %) | 219 (46.8 %) | 211 (45.1 %) |
| Wrong commits | 2 | 8 | 13 |
| **Wrong-commit rate** (limit 0.05) | **0.0043** | **0.0171** | **0.0278** |
| Wrong among commits | 0.0068 | 0.0476 | 0.0970 |
| Offers whose first choice is right | - | 0.790 | 0.569 |
| Commit threshold on calibrated p(top-1) | 0.86 | 0.60 | 0.40 |
| Null control "no attention" (calibration) | 3 / 468 commits, pass | 5 / 468, pass | 7 / 468, pass |
| Diagnostic: shuffled flashes (test guard) | 6 / 468 commits | 14 / 468 | 29 / 468 |

What the numbers say:

- With all 7 sequences, the guard types 63 % of the characters and 2 of 296 typed characters are wrong. It withholds the rest. 124 of the 172 withheld characters belong to the 4 participants with the weakest responses (held-out accuracy 0.39 to 0.61 on their calibration runs).
- With fewer sequences, the decoder is weaker. The guard then commits less and offers more. The wrong-commit rate stays below the limit 0.05 in all three settings.
- The guarantee limits wrong commits over **all** characters, not among commits. With 2 sequences, about 1 in 10 typed characters is wrong. An app that needs a limit among commits must ask for it (see `target_precision` in the [guarantee sheet](trust-guarantee.md)).
- No participant-level guarantee: the guard is pooled over 13 participants. The guarantee sheet reports a per-user check.

## Stream format

One file per run. Per character trial:

| Event | Content |
|---|---|
| `fidetype.stimulus` | one per flash: `t` (seconds from the first sample), `stimulus = "flash"`, `code` (the flash group), `items` (the lit items). Never the target. An extension event (NTS rule EXT-2); a consumer that does not know it ignores it. |
| `frame` | at the last flash plus 0.8 s: the log-posterior over the 72 items and `<none>` ("no selection"). `vocab_type = "other"`, no blank. |
| `hypothesis` | final, the 5 best items with their posterior probability (`score_semantics = "uncalibrated_prob"`). "No selection" has the empty text. |
| `segment_end` | `unit = "trial"`. |

The header `meta` holds the dataset, its licence (`data.licence = CC-BY-4.0`), the decoder name and the SHA-256 of the decoder weights. The streams reach the conformance level `provenance` (`fidetype validate`).

## Limits

- The decoder is a baseline (bin means + shrinkage LDA). Published P300 decoders reach higher accuracy on these data.
- The flash ratios are treated as independent. So the item posteriors are too sure; the trust layer calibrates them, but only through `p(top-1)`.
- The test runs were recorded in online sessions with feedback; the calibration runs had no feedback. The participants spelled the same words in both phases. The decoder uses no language model, so it cannot learn the words.
- One study, one paradigm. The adapter reads any grid and the `CB` and `RD` paradigms too, but we report numbers for `RC` only.
- Replay only. A live speller needs a stimulus program and an EEG stream (for example over [LSL](lsl.md)).

## Code

- [`src/fidetype/adapters/bigp3bci.py`](../src/fidetype/adapters/bigp3bci.py): reader, reference decoder, NTS writer, synthetic runs.
- [`src/fidetype/demo/p300_speller.py`](../src/fidetype/demo/p300_speller.py): the end-to-end command.
- [`tests/test_adapter_bigp3bci.py`](../tests/test_adapter_bigp3bci.py): tests on synthetic EDF files (no real data in the repository).
