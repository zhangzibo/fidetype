# Fidetype open benchmark v0.1

How to score neural text entry on public datasets from NTS files, and how to submit a result to the leaderboard.

**Status:** Alpha ([status levels](../docs/glossary.md#status-levels))

This benchmark scores neural text entry from **NeuralTextStream (NTS) files**. The scorer does not need your decoder code. The benchmark ships **no data and no weights**. You download every dataset from its original source.

- Leaderboard (generated): [`site/index.html`](site/index.html), [`site/leaderboard.md`](site/leaderboard.md)
- Results (one JSON file per entry): [`results/v0.1/`](results/v0.1/), [`results/v0.2/`](results/v0.2/) (tracks v0.2)
- Code: [`src/fidetype/benchmark/`](../src/fidetype/benchmark/)
- Concept page: [`wiki/concepts/open-benchmark.md`](../wiki/concepts/open-benchmark.md)
- Data licences: [`LICENSES/DATA.md`](../LICENSES/DATA.md)

## Tracks

| Track | Data | Licence | Scored split | CI unit |
|---|---|---|---|---|
| `spanishbcbl-meg-async` | SpanishBCBL typing MEG | CC BY-NC 4.0 (**research only**) | test: 637 trials, 17 sentences, 19 participants | sentence x participant (two-way) |
| `b2t25-t15-copytask` | Brain-to-Text '25, T15 copy task | CC0 1.0 | test: 816 trials, 14 days | day |
| `toronto-semg-composed` | Toronto forearm sEMG | CC BY 4.0 | test: 551 composed sentences, 19 participants | participant |

`python -m fidetype.benchmark info <track>` prints the source URL, version, checksum and download steps.

## Tracks v0.2: seven datasets, licence-clean fixed splits

Full definition: [docs/benchmark-tracks.md](../docs/benchmark-tracks.md). Split files: [`src/fidetype/benchmark/splits/tracks-v0.2/`](../src/fidetype/benchmark/splits/tracks-v0.2/). They hold only salted hashes (no text, no signals, no plain ids).

| Track | Modality | Licence | Scored split (test) |
|---|---|---|---|
| `b2t25-t15` | intracortical speech | CC0 1.0 | 816 trials (same as v0.1 `b2t25-t15-copytask`) |
| `b2t24-t12` | intracortical speech | CC0 1.0 | 880 trials (official test partition) |
| `willett-hw` | intracortical handwriting | CC0 1.0 | 254 trials, last 3 sessions |
| `toronto-semg` | forearm sEMG | CC BY 4.0 | 551 composed sentences (same as v0.1) |
| `kt-semg` | forearm sEMG | CC BY 4.0 | 172 typing bursts, last 6 runs |
| `spanishbcbl-meg` | MEG | CC BY-NC 4.0 (**research only**) | 637 trials (same as v0.1) |
| `emg2qwerty` | wrist sEMG | CC BY-NC-SA 4.0 (**research only**) | 104 sessions, one per user |

Check your download against the split hashes, then list the units of a split:

```bash
python -m fidetype.benchmark verify <track> --data <path>      # = python -m fidetype.benchmark.tracks verify
python -m fidetype.benchmark.tracks select <track> --data <path> --split test --out units.jsonl   # local only
```

Every entry on a v0.2 track reports CER / WER (key error rate on key tracks), eWPM next to the no-BCI reference, safe WPM at alpha 0.05, and runs the shuffled and null-input controls.

### Submit and score on a v0.2 track

Format and rules: [docs/benchmark-submission.md](../docs/benchmark-submission.md). A submission is a folder with `submission.json` (schema `fidetype.benchmark.submission/0.2`), `units.jsonl` (one row per scored unit, keyed by the salted unit hash of the split file: action, n-best texts, optional latency) or NTS streams, and the two required control runs `controls/shuffled.jsonl` and `controls/zeros.jsonl`.

```bash
python -m fidetype.benchmark check <track> <submission>                                # format + split, no data
python -m fidetype.benchmark truth <track> --data <path> --out truth.jsonl              # local, never commit
python -m fidetype.benchmark score <track> <submission> --truth truth.jsonl --out card.json
```

The score card holds [CER / WER](../docs/glossary.md#cer-wer) (key error rate on key tracks), [eWPM](../docs/glossary.md#ewpm) next to the no-BCI reference, [safe WPM](../docs/glossary.md#safe-wpm) at [alpha](../docs/glossary.md#alpha-delta) with its certification status, wrong-commit rate, error among commits and commit rate, all with cluster-bootstrap CIs over the track CI unit, plus the control results. Exit code 0 only if the shuffled, zeros and null-commit (<= 5 %) controls pass. Baseline score cards: [`results/v0.2/`](results/v0.2/). All seven v0.2 tracks have entries: the four new tracks, and b2t25-t15, toronto-semg and spanishbcbl-meg (the v0.1 decoders and policies rerun in the v0.2 format, same numbers where the definitions agree; [details](../experiments/2026-11-17-p6-02b-v02-entries/results.md)).

The [T12 v2 neural input audit](../experiments/2026-12-17-input-controls/results.md)
supplements the original output-level controls. On zero input the guard
committed on 0/880 trials and offered text on all 880. Always commit failed
the 5% limit with 880/880 commits. The [aggregate cards](../experiments/2026-12-17-input-controls/t12-controls.json)
include the shuffled and zero-input results for both policies. Rankings stay unchanged.

The separate [Willett handwriting v2 audit](../experiments/2026-12-17-input-controls/results.md#willett-handwriting-v2)
covers 27 of 254 sentences held out by both splits. The guard offered text
on 24 real trials, abstained on all shuffled and zero-input trials and
never committed. The [aggregate card](../experiments/2026-12-17-input-controls/willett-controls.json)
applies only to v2. The published RNN still uses output-level stand-ins.

### Train / test overlap check

Declare the data that your decoder, its tuning and its calibration used in the `training_data` field of `submission.json`. The scorer compares it with the scored units by id, by the committed B2T '25 HDF5 map, and by sentence text. The card gets an `overlap_check` block: `pass`, `overlap` or `not checked` (no declaration). An overlap gives a warning, and the board marks the entry `[TRAIN/TEST OVERLAP]`. Rules: [docs/benchmark-submission.md](../docs/benchmark-submission.md#train--test-overlap-check). The B2T '25 HDF5 trials to leave out for `b2t25-t15`: [docs/benchmark-tracks.md](../docs/benchmark-tracks.md#train--test-overlap-b2t25-t15-and-the-hdf5-files).

### Hub: datasets and rerun recipes

The hub command line reads the dataset registry. It prints the official source of each dataset and checks your local copy. It never downloads or re-hosts data. Every score card carries a rerun recipe (key `rerun`): the dataset version, the split digest, the adapter hash, the scorer version and the exact commands. Guide: [docs/hub-design.md section 12](../docs/hub-design.md#12-hub-command-line-and-rerun-recipes-p13-06).

```bash
python -m fidetype.benchmark.hub list                                      # or: fidetype hub list
python -m fidetype.benchmark.hub instructions brain-to-text-25             # official source + verify steps
python -m fidetype.benchmark.hub verify brain-to-text-25 --data <path>/t15_copyTask.pkl
python -m fidetype.benchmark.hub recipe results/v0.2/b2t25-t15__published__ltt.json
python -m fidetype.benchmark.hub rerun <card> --submission <dir> --truth truth.jsonl   # level rescore
```

## Hallucination tracks

The tracks `real`, `null`, `scrambled` and `swapped` test whether a decoder + trust policy commits text without matching neural evidence, and they report the [fluent-wrong](../docs/glossary.md#fluent-wrong) rate. Guide: [docs/hallucination-benchmark.md](../docs/hallucination-benchmark.md). Protocol `fidetype.halluc/0.2`: the swapped track uses a paired swapped / real commit-ratio test, so a system that rarely commits cannot pass it only because it rarely commits. Score cards (T15, T12): [`results/halluc-v0.2/`](results/halluc-v0.2/) (current) and [`results/halluc-v0.1/`](results/halluc-v0.1/) (old protocol, kept). Opt-in signal-check tracks (truncated signal, graded noise mix, near-miss sentence) test the signal check more strictly; they have their own card and do not change the protocol 0.2 cards ([guide, section 1.2](../docs/hallucination-benchmark.md#12-signal-check-tracks-opt-in)). Command: `python -m fidetype.benchmark.hallucination --help`.

## How to submit

1. **Download the data** from the source in `info <track>`. Do not ask us for a copy: we do not redistribute it.
2. **Rebuild the truth** locally and check it against the committed split:
   ```bash
   python -m fidetype.benchmark prepare b2t25-t15-copytask --data t15_copyTask.pkl --out truth.jsonl
   ```
   The command stops if your data do not match the split hashes. Keep `truth.jsonl` local. Never commit it.
3. **Run your decoder** on the trials of the scored split (`test`). Train only on the open splits (`train`, `val`, `cal`; see the split file).
4. **Write one NTS stream per trial** to `streams/<trial id>.jsonl` (or `.npz`). Add one final `hypothesis` event:
   - `nbest[0].text` is your output text; more n-best items are the OFFER candidates.
   - `"fidetype.action"`: `"commit"`, `"offer"` or `"abstain"` (default `"commit"`). `"fidetype.offer_k"` caps the shown candidates (default 3).
   - Helper: `fidetype.benchmark.submission.write_trial(path, stream, texts, scores, action=...)`.
   - A stream with frames only is scored as "always commit the CTC greedy text".
5. **Run the controls**: the same decoder on time-shuffled input (`controls/shuffled/`) and on all-zero input (`controls/zeros/`). Without them, the entry shows "controls: no".
6. **Write `submission.json`** (schema `fidetype.benchmark.submission/0.1`): `track`, `decoder` (`name`, `version`, `url`, **`weights_licence`**, `training_data`, `training_regime`), `policy`, `guarantee` (`method`: `none`, `crc`, `ltt` or `aci`; `alpha`, `delta` for LTT, `n_cal`, `scope`, `calibration_split`), `submitter`.
7. **Check and score**:
   ```bash
   python -m fidetype.benchmark check my-submission --truth truth.jsonl
   python -m fidetype.benchmark score my-submission --truth truth.jsonl --out result.json
   ```
   Entry gate: every stream must reach the conformance level **trust-ready** (`python -m fidetype.conformance`).
8. **Open a pull request** that adds `benchmark/results/v0.1/<your entry>.json` and a link to your stream files (host them yourself; do not put them in this repository). A maintainer reruns the score command. Scoring in CI is planned for roadmap phase P13.

Reference submission: `tools/benchmark/make_b2t25_published.py` builds a full stream submission for the B2T '25 track from the published decoder output. It scores with one command.

## Rules

- No truth text, labels or anything derived from them in a stream (NTS spec 5.3). The scorer checks the headers.
- Report every eWPM next to the no-BCI reference (gaze typing). The board does this for you.
- State the licence of your weights. Weights trained on CC BY-NC data are research-only.
- Do not upload raw or participant data anywhere in this repository.

## What the metrics mean

| Column | Definition |
|---|---|
| CER | Character edit distance of the top-1 text / truth length, pooled over trials |
| eWPM [95% CI] | Effective words per minute with the documented simulated user (`aac-gaze-v1`, word model); a sentence counts only if it ends exactly right |
| Safe WPM v0.2 @ alpha, Safe WPM v0.1 @ alpha | Words per minute of committed, right text; each wrong commit adds a correction time; shown only under a certified CRC / LTT bound; `! ABOVE alpha` if the measured test rate is above alpha ([docs/safe-wpm.md](../docs/safe-wpm.md)). v0.2 is the headline since 2026-11-22: it adds prefix credit and a reading cost of 0.5 s + 0.3 s per committed word per commit. v0.1 keeps the earlier values. Add `neural_s` (seconds) per trial to the truth file to use measured times |
| Wrong-commit | Wrong commits / all trials (the marginal rate that CRC and LTT control) |
| Error among commits | Wrong commits / commits |
| Commit rate | Commits / all trials |
| Controls | Shuffled and zeros input give a higher CER (paired CI above 0), and the zeros input commits on at most 5% of trials |
| Guarantee | The declared CRC / LTT bound (alpha, delta, n_cal) and the measured test wrong-commit rate |
| Conformance | The weakest NTS conformance level over the stream files |
| Scored from | `stream-submission` (scored end to end), `committed-per-trial` or `committed-aggregate` (our baselines, scored from committed experiment results) |

## Known limits

These limits are true today. Read the leaderboard with them in mind.

| Area | Limit |
|---|---|
| Scoring of pull requests | CI checks a submitted pull request, but it does not score it yet: the private truth store is not set up ([truth store](../docs/benchmark-truth-store.md)). A maintainer reruns the score by hand. CI never scores the research-only tracks (`spanishbcbl-meg`, `emg2qwerty`). |
| Test truth is public | Every dataset is public, and `prepare` / `truth` rebuild the test truth from a download. The benchmark cannot stop a submitter from tuning on the test split. The overlap check compares only the training data that a submission declares. |
| Overlap check on old cards | No committed score card has an overlap check. They were scored before the check existed, so the board shows no overlap mark for them. |
| Who submitted | Every committed entry comes from the maintainers. No outside group has submitted an entry yet. |
| How the entries were scored | Of the 57 cards of tracks v0.1 and v0.2, 1 is scored end to end from NTS streams, 36 from v0.2 unit rows, and 20 from committed experiment results (9 per trial, 11 as aggregates) (column "Scored from"). |
| Participants | `b2t25-t15`, `b2t24-t12` and `willett-hw` each come from one participant. A result on these tracks does not show how a decoder works for other people. |
| Simulated user | eWPM and safe WPM use a documented simulated user (`aac-gaze-v1`) and a modelled reading cost. No study with users measured them. The MEG and Toronto tracks use a rate model for the neural time, because their data hold no times ([safe WPM, section 6](../docs/safe-wpm.md#6-assumptions-and-limits)). |
| One action per unit | A submission gives one action per unit. A streaming guard that commits word by word cannot be scored on the leaderboard yet ([safe WPM](../docs/safe-wpm.md)). |
| Bound and drift | The certified bound is marginal (wrong commits / all trials), not a bound on precision. On `b2t25-t15`, `cal` is the first half of each day and `test` the second half, so drift within a day can break the bound. |
| Controls | 23 of the 57 entries show "no" in the column Controls: a control failed or did not run. 16 of them fail the null-commit check, and 4 have no shuffled and no zeros run. The hallucination tracks have their own limits ([hallucination benchmark, section 6](../docs/hallucination-benchmark.md#6-limits)). |

## Rebuild the board

```bash
python -m fidetype.benchmark leaderboard --results benchmark/results/v0.1 benchmark/results/v0.2 --out benchmark/site
```

Never edit `site/` by hand. To preview the full site, run `node tools/site/build.js --out _site` from the repository root. The build replaces `_site/` and checks local links. Open `_site/benchmark/index.html` for the overview or `_site/benchmark/leaderboard.html` for all entries.

Track pages: the same command writes `site/tracks/<track>.html`, one page per track, and `site/history.json`. Each page has stable anchors: `#e-<card file name>` for one entry, `#history` for the entry history. The history comes from git: each commit that added or changed a card, with the date, the split, the scorer and metric versions and the rerun level of that version. Commit the regenerated `site/` together with the changed cards (or in a later commit). The history is read up to the parent of the commit that holds the pages, so a card change in that commit shows the row "this commit / with this page". CI regenerates `site/` and fails on a difference: `python -m fidetype.benchmark.leaderboard --check`. On the main page each track heading has the id `track-<track>`.
