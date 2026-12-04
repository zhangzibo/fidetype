# P300 speller: replay, classifier, trust guard, text

A P300 speller is the most common non-invasive typing BCI. The screen shows a grid of characters. Rows and columns flash in random order. The user looks at one character. When its row or column flashes, the EEG shows a positive wave about 300 ms later (the P300). The speller adds up the evidence over many flashes and picks a character.

This page shows the Fidetype trust layer on a public P300 speller dataset. For each character the trust layer decides:

| Decision | What the user sees | When |
|---|---|---|
| **Commit** | the character is typed | the evidence is strong enough for the calibrated limit |
| **Offer** | the character is suggested; the user accepts or rejects it | the evidence is medium |
| **Withhold** | nothing | the evidence is weak, or the user did not look at any character |

The rule: never put words in the user's mouth. A wrong commit is the error that the trust layer limits. The trust layer can also refuse to make a configuration at all. Then nothing is typed. This is a valid result.

## Run it

Without data (synthetic runs, a few seconds on a laptop CPU):

```
python -m fidetype.demo.p300_speller --synthetic
```

With the public dataset (about 30 seconds for 13 participants):

```
python -m fidetype.demo.p300_speller --data <folder>/bigP3BCI-data --out p300-out
```

Options: `--sequences N` (use only the first N flash sequences of each character; fewer sequences give a faster but weaker speller), `--subjects A_01 A_02` (only these participants), `--paradigm RC|CB|RD`, `--study A`, `--alpha 0.05`, `--delta 0.1`, `--seed 0`, `--out DIR`. Without `--data`, the command looks in `$FIDETYPE_DATA/raw/bigp3bci/bigP3BCI-data` (default `~/bci-data`).

With `--out`, the command writes:

- `nts/run-NNN.jsonl`: one NTS stream per test run (see [Stream format](#stream-format)).
- `trust-config.json`, `audit.jsonl`, `sheet.txt`: the frozen trust configuration, one record per decision, and the guarantee sheet. Only if the guard is not refused.
- `results.json`: the numbers below, the null controls (all shuffle seeds), the sheet warnings and the counts per participant.

Each test word prints as one line. Committed characters show as they are, offered characters in parentheses, withheld characters as `_`:

```
  A_03  intended 'TOWARDS'      shown 'TOW__D_'
  A_17  intended '5149736'      shown '5_____6'
```

If the gate rule fails (see [Null controls](#null-controls)), the command prints `guard refused: <reason>` and types nothing.

## Data

| | |
|---|---|
| Dataset | bigP3BCI, version 1.0.0. Creators: B. Mainsah, C. Fleeting, T. Balmat, E. Sellers, L. Collins |
| Citation | Mainsah, B., Fleeting, C., Balmat, T., Sellers, E., & Collins, L. (2025). bigP3BCI: An Open, Diverse and Machine Learning Ready P300-based Brain-Computer Interface Dataset (version 1.0.0). PhysioNet. [https://doi.org/10.13026/0byy-ry86](https://doi.org/10.13026/0byy-ry86) |
| PhysioNet citation | Goldberger, A., Amaral, L., Glass, L., Hausdorff, J., Ivanov, P. C., Mark, R., ... & Stanley, H. E. (2000). PhysioBank, PhysioToolkit, and PhysioNet: Components of a new research resource for complex physiologic signals. Circulation, 101 (23), e215-e220. |
| Licence | CC BY 4.0, [https://creativecommons.org/licenses/by/4.0/](https://creativecommons.org/licenses/by/4.0/) (attribution required; commercial use allowed) |
| Derived | decoder outputs (NTS streams). Fidetype does not change or redistribute the EEG. |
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
3. **Models.** Each participant has 5 calibration runs. Model `i` is fitted on the 4 calibration runs other than run `i`. Its Gaussian score model comes from an inner leave-one-run-out on the same 4 runs. Model `i` decodes calibration run `i` (the calibration items of the trust layer) and test run `i`. So the calibration items and the test items come from the same 5 models, and no score model saw the labels of a run that it decodes.
4. **Item posteriors.** The score of an item is the sum of the ratios of the flashes that lit it. One extra class, "no selection" (prior 0.5, ratio 0), stands for "the user looked at no item".
5. **NTS stream.** Each test run becomes an NTS JSON Lines file. The trust guard reads the `hypothesis` events of the file, not the decoder output in memory.
6. **Trust guard.** One guard for all participants, calibrated with [`fidetype.trust.calibrate`](trust-quickstart.md) (n-best route, alpha 0.05, delta 0.1) on the 468 calibration characters.

### Null controls

A guard must not commit when the EEG does not carry the user's choice ([guarantee sheet](trust-guarantee.md)). The n-best route needs the decoder output on null input. The demo makes three kinds of null input from each calibration run. Each keeps the real flash ratios. Only their link to the flashes is wrong.

| Control | What it stands for | Role |
|---|---|---|
| Sequence shuffle | the flash ratios shuffled over the flashes of each sequence: the stimulus log and the EEG are out of step (marker or EEG desynchronisation). 10 shuffle seeds. | gate |
| Lag of one flash | each flash gets the ratio of the flash before it: a constant marker delay. No randomness, so one run. | gate |
| No attention | each flash gets a non-target ratio of the same run: the user looks at no item | reported only |

**Rule.** A control passes if the calibrated guard commits on at most floor(0.05 x 468) = 23 of the 468 null inputs. The guard is calibrated only if:

1. the sequence-shuffle control passes for at least 9 of the 10 shuffle seeds,
2. the lag control passes, and
3. the automatic controls of `fidetype.trust.calibrate` pass.

Else the guard is refused and the speller types nothing. We fixed this rule before we looked at the 10-seed results. The thresholds of the guard do not depend on the null inputs: the null inputs only feed the controls. The saved guarantee sheet shows the shuffle seed that it was calibrated with, under the name "shuffled"; `results.json` holds all 10 seeds.

**History of this choice.** The first version of this demo shuffled the ratios over all flashes of a trial. That control refused the guard. The first version then used "no attention" as the gate. That was wrong: it replaced a failed control by an easier one. The second version used the sequence shuffle with one seed. With one seed, the result depended on the seed: the gate failed at 3 sequences and passed at 2, and some counts were near the limit. So the current version uses 10 seeds and the rule above. The "no selection" class and its prior 0.5 were chosen after we had seen test results. Treat the numbers below as a demonstration, not as a pre-registered result.

## Results (Study A, 13 participants)

Test set: the 5 test runs of each participant, 468 characters. Calibration: the 5 calibration runs, 468 characters. Wrong-commit rate = wrong commits / all characters. Seed 0 (calibration split); shuffle seeds 0 to 9. Reproduce with `--sequences N`.

| Flash sequences per character | 7 (all) | 3 | 2 |
|---|---|---|---|
| Best-item accuracy (decoder alone) | 0.855 | 0.658 | 0.579 |
| Top-1 is "no selection" | 55 | 156 | 231 |
| Gate: sequence shuffle, seeds that pass (need 9 of 10) | 10 of 10, pass | **0 of 10, fail** | 10 of 10, pass |
| Sequence shuffle: commits per seed, median (range), allowed 23 | 15 (10 to 19) | 31.5 (27 to 36) | 11.5 (5 to 15) |
| Gate: lag of one flash (allowed 23) | 22 / 468, pass | not run | 10 / 468, pass |
| No attention (reported only) | 2 / 468 | not run | 1 / 468 |
| **Trust guard** | calibrated | **guard refused** | calibrated |
| Commit threshold on calibrated p(top-1) | 0.84 | - | 0.41 |
| Commit | 288 (61.5 %) | 0 | 91 (19.4 %) |
| Offer | 0 | 0 | 377 (80.6 %) |
| Withhold | 180 (38.5 %) | 468 (all) | 0 |
| Wrong commits | 2 | 0 | 6 |
| **Wrong-commit rate on the test set** (limit 0.05) | **0.0043** | - | **0.0128** |
| Wrong among commits | 0.0069 | - | 0.066 |
| Offers whose first choice is right | - | - | 0.263 |
| Offer null control (sheet) | pass | - | **fail** |

"Not run": the lag and no-attention controls need a calibrated guard, and no seed gave one.

What the numbers say:

- With all 7 sequences, the guard types 61.5 % of the characters, and 2 of 288 typed characters are wrong. The sequence shuffle passes for all 10 seeds (at most 19 commits). The lag control passes with 22 commits, one below the limit 23. It has no randomness, but a small change of the decoder can move it across the limit.
- With 3 sequences, the guard commits on 27 to 36 of the 468 sequence-shuffled null inputs, for every seed. The trust layer refuses the configuration, so the speller types nothing. With the decoder alone, a third of the characters would be wrong.
- With 2 sequences, the gates pass for all 10 seeds. But the guard offers on 80.6 % of the characters, and the offer null control of the sheet fails: the guard offers on null input about as often as on real input. So these offers do not depend on the signal. An app must not show them as the user's intent. Only 26 % of the offers have the right first choice.
- That 3 sequences fail and 2 pass is not a seed effect: it holds for all 10 seeds. We have not found the cause yet. We did not change anything to make a setting pass.

### Each participant gets a different result

The guard is pooled over 13 participants. The bound is on the pool, not on each participant. The sheet warns: "labels permuted inside each user certify more commits on the real users than on random groups of the same sizes: part of the certificate is which user." With all 7 sequences, the 4 participants with the weakest responses (held-out accuracy 0.36 to 0.61 on their calibration runs) get 18 commits on 144 characters (3, 5, 1 and 9). 126 of the 180 withheld characters are theirs. The other 9 participants get 270 commits on 324 characters. `results.json` lists the counts per participant.

### Why the test number is not the guarantee

The guarantee of the sheet holds if the calibration characters and the new characters are exchangeable. The test rate above is an empirical check made outside these assumptions. The deviations:

1. The calibration runs had no feedback. The test runs were recorded in online sessions with feedback.
2. 13 participants are pooled; the characters of one participant (and of one word) are not independent.
3. The test spells the same 5 words (DRIVING, QUICKLY, TOWARDS, DAYLIGHT, 5149736) as the calibration, at the same grid positions. Other text and other positions are not tested. The decoder has no language model, but it sees each target position in calibration.
4. Calibration and test use the same 5 models per participant, but each test run is decoded by one of them (test run `i` by model `i`), not by a model fitted on all calibration data.
5. The "no selection" class, its prior and the choice of controls were changed after test results were seen (see above).

## Stream format

One file per run. Per character trial:

| Event | Content |
|---|---|
| `fidetype.stimulus` | one per flash: `t` (seconds from the first sample), `stimulus = "flash"`, `code` (the flash group), `items` (the lit items). Never the target. An extension event (NTS rule EXT-2); a consumer that does not know it ignores it. |
| `frame` | at the last flash plus 0.8 s: the log-posterior over the 72 items and `<none>` ("no selection"). `vocab_type = "other"`, no blank. |
| `hypothesis` | final, the 5 best items with their posterior probability (`score_semantics = "uncalibrated_prob"`). "No selection" has the empty text. |
| `segment_end` | `unit = "trial"`. |

The header `meta` holds the dataset, its licence (`data.licence = CC-BY-4.0`) and attribution, the decoder name and the SHA-256 of the decoder weights. The streams reach the conformance level `provenance` (`fidetype validate`).

## Limits

- The decoder is a baseline (bin means + shrinkage LDA). Published P300 decoders reach higher accuracy on these data.
- The flash ratios are treated as independent. So the item posteriors are too sure; the trust layer calibrates them, but only through `p(top-1)`.
- One study and one paradigm: the row-column paradigm is tested. The checkerboard and random paradigms and other grids are untested.
- Replay only. A live speller needs a stimulus program and an EEG stream (for example over [LSL](lsl.md)).

## Code

- [`src/fidetype/adapters/bigp3bci.py`](../src/fidetype/adapters/bigp3bci.py): reader, reference decoder, NTS writer, synthetic runs.
- [`src/fidetype/demo/p300_speller.py`](../src/fidetype/demo/p300_speller.py): the end-to-end command and the null controls.
- [`tests/test_adapter_bigp3bci.py`](../tests/test_adapter_bigp3bci.py): tests on synthetic EDF files (no real data in the repository).
