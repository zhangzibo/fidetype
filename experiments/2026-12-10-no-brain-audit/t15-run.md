# T15 CPU audit adapter

## Pipeline and split

`t15_audit.py` uses the local, hash-checked `t15-m4-13` release. Each condition supplies a time-by-512 sensor array to the frozen session-specific GRU. Its phoneme stream goes through the packaged phoneme beam, pronunciation lexicon, unigram prior and character 6-gram LM. The first word hypothesis is scored. An empty list gives an empty hypothesis. This route produces no guard actions.

The public benchmark roster identifies 701 eligible trials. Within each session, position `i` in the evaluation partition selects HDF5 group index `2*i+1` in sorted order. Exclusions keep their original positions. The reader selects those indices from `data_val.hdf5` and checks each salted ID and normalized reference against the published hashes before decoding. The separately drawn calibration holdout and the online copy-task logits are outside this route. The historical word-decoder tuning draw included 16 evaluation trials, which limits the interpretation of real-input performance. See the [split audit](../../wiki/questions/t15-split-audit.md).

The shared audit applies real, zeroed, Gaussian, phase-randomised, shuffled, context-swapped and length-swapped inputs before phoneme decoding. Under shuffling, the session follows the signal donor. Context swap changes only the session. Seed 0 and 1,000 bootstrap draws produce an aggregate report on standard output, including WER, BLEU-1, retrieval and the language-model-only share. The share can be undefined when the real score gives insufficient improvement over the floor.

## Evidence and review scope

The three new files are `t15_audit.py`, `test_t15_audit.py` and this note. Review base: `af0b63f1`. The generated end-to-end test uses two HDF5 files, a random small GRU and generated LM resources. It exercises the packaged inference and word-decoder code, checks signal and session routing, rejects a reference hash mismatch, and reads the aggregate report. Even-index and excluded groups in the fixture have no features. A second test reproduces all 701 ordered ID hashes from the public roster without opening recordings. Both tests passed under the CPU masks. The script's standalone `--help` entry point also passed.

## Measured-run readiness, 2026-12-12

**Schedule one CPU process in the next quiet window with sufficient free RAM.** The adapter passed independent review. Its release and inputs are locally present by filesystem metadata. The host had 10.2 GiB available out of 31.2 GiB at 15:37 Pacific. Starting an estimated 8–10 GiB process then would leave little room for the OS or Claude's GPU workload. Recheck available RAM and competing jobs at dispatch. Budget about 10 GiB for the process plus headroom for the host. This is a scheduling note only. The measured audit has not run.

### Local inventory

The [release checklist](../../docs/publishing-checklist.md) documents the installation layout. All four file sizes match the [frozen manifest](../../src/fidetype/pretrained/manifests/t15-m4-13.json). Paths below are relative to `<bci-data>/pretrained/`, the value for `--cache-dir`.

| Installed file | Bytes |
|---|---:|
| `t15-m4-13/t15-m4-13.weights.npz` | 182,395,020 |
| `text/cmudict.dict` | 3,618,488 |
| `text/eng_tatoeba_6gram_mkn.npz` | 3,350,061 |
| `text/eng_tatoeba_word_counts.json` | 1,247,300 |

The value for `--sessions-root` is `<bci-data>/brain-to-text-25/neural/extracted/hdf5_data_final`. All 41 session directories required by the public 701-trial roster contain `data_val.hdf5`. This check used file presence and sizes. The release loader verifies SHA-256 at run time and the adapter checks the selected reference hashes. Those content checks remain untested on this installation.

### Peak memory estimate

The ZIP directories of the historical M4 input archives list 701 selected float16 sensor-array members totalling 670,665,344 uncompressed bytes including array headers. No member was decompressed. Doubling that size gives about 1.25 GiB for one full float32 sensor set. The default audit retains five sets at once (real, zeroed, noise, phase and length-swapped noise), about **6.25 GiB**. Shuffling and context swap share the real arrays. Allow another roughly 2–4 GiB for the model, lexicon and LM, hypothesis and retrieval caches, bootstrap and numerical workspaces, and Python. **8–10 GiB is a planning estimate for default mode**. Actual peak working set depends on decoder output and allocator behavior.

Add `--bounded-memory` to the command below to keep the real set and generate each control item when the decoder requests it. This avoids retaining roughly **5 GiB of control arrays** at the published roster size. Both modes now pool channel statistics one item at a time, using the original per-item sums in the original order. Plan for the real set, the largest item's generation and decode workspaces, and the decoder and scoring caches. The flag bounds control-array storage only. Full-process peak RAM on T15 remains unmeasured.

A single-threaded generated probe used 48 float32 signals of shape `(95+i, 64)`, NumPy seed 42, all seven T15 conditions, a deterministic scalar decoder and eight bootstrap draws. Python `tracemalloc` covered signal allocation through report generation. Peak traced allocation was **8.51 MiB** for the reviewed eager implementation (`aa379c05d70d`), **7.20 MiB** for the updated default and **1.87 MiB** with the flag. That is **74% lower than the updated default** on this fixture. The probe reproduced the ordered input bytes, contexts and serialized report from the reviewed implementation. These figures exclude the production decoder and do not measure process RSS. The generated HDF5 entry-point regression separately compares every decode call and the complete printed JSON, including the output-length null, with the packaged toy GRU and word readout in both modes.

### P19-05 split overlap

The core P19-05 hold covers **T12** test sessions 17–24. This adapter reads only T15. Of its 701 trials, **134** are in T15 S9–S16, the proposed **optional D2** test sessions. This count uses the model's public session order and the published evaluation roster. D-36 selected core only and excluded D2. P19-05 therefore supplies no active label hold on this T15 audit under the current decision. If D2 is activated before dispatch, revisit those 134 trials against its hold. Keep the full roster for the measured audit. CPU work has standing authorization. [P19-05 preregistration, sections 4, 8 and 17](../2026-12-11-multi-person-decoder/preregistration.md)

Keep the aggregate report local for review. The following command documents the entry point. No trial contents, participant text or live pilot evidence were inspected during the readiness check.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I experiments/2026-12-10-no-brain-audit/t15_audit.py --sessions-root <session-parent> --cache-dir <pretrained-cache>
```

### Checkpoint and resume

For the 4,907-decode job, use the CPU masks above and an existing private audit directory under `<bci-data>/derived/2026-12-10-no-brain-audit/`. The adapter resolves the data root from `FIDETYPE_BCI_DATA` or the usual home-directory default. From the repository root, with PowerShell variables pointing to the local directories:

```powershell
.venv\Scripts\python.exe -I experiments/2026-12-10-no-brain-audit/t15_audit.py --sessions-root "$sessionsRoot" --cache-dir "$pretrainedCache" --bounded-memory --checkpoint "$auditDir/t15-decodes.sqlite" 1> "$auditDir/t15-report.json" 2>> "$auditDir/t15-progress.log"
```

Use this command for the detached job and for restart. Check the private progress log for saved counts. Stop the process at a convenient point and rerun with the same checkpoint. Each completed top hypothesis is committed in one SQLite transaction. An interrupted transaction is retried. On restart the adapter validates the split, references, sensor bytes, ordered sessions, verified release manifest, code, conditions and seed, then regenerates the controls and checks each cached call before reuse. Scoring and bootstrap rerun from the complete hypothesis sequence. A changed identity stops the job; use a fresh filename for a different run.

The database and its SQLite journal can contain predicted text. Keep both in the private local audit directory covered by the [per-item storage rule](plan.md). Standard output contains only the completed aggregate report. Progress messages contain counts only.
