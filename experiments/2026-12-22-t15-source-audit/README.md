# T15 source audit for P5-25 and P5-26

2026-12-22, base `8bb91409`. **Both T15 holds remain.** The December check compared an archived GPU output with a CPU reconstruction. It did not reproduce the original execution environment. The inference loop, model and preparation sources do not explain the mismatch by a change in their formulas. A generated example below shows how the same formulas can produce different bytes. The specific historical cause and downstream effect remain unknown.

This audit used source, configuration, aggregate logs and receipts. It did not open recordings, cached feature or output matrices, trial metadata, decisions, trained weights or text. No real inference, admission, tuning or scoring. The [T12 result](../frozen-score-online-replay/t12-results.md) stands. The separate D-27 preparation stays paused.

## What produced each file

| Source | Order and computation | Evidence |
|---|---|---|
| Evaluation, `derived/m4-13` | Dedicated L0, global stable length sort of 701 eligible inputs, batches of 16. GPU with four host threads. | [Queue](../2026-11-15-m4-13-long-train/queue.ps1) at `01cea4b0` requested `--gpu`. The private queue log records exit 0 on November 17. The decode stdout JSON agrees with `decode-m4-13-long0-val_eval.json`, including device `cuda`. The [writer](../2026-11-15-m4-13-long-train/decode.py) selects that device only when available. The [contemporary setup](../../wiki/questions/compute-setup.md) at that commit describes Windows ROCm 7.2.1, PyTorch 2.9.1 and RX 7800 XT. The sidecar does not attest exact library builds. |
| Calibration, `derived/trust-reruns-m4-13` | 722 val_select inputs. CPU, four threads, stable length sort **within each session**, batches of eight. | [Queue](../2026-11-17-trust-reruns-m4-13/run_queue.py) and [CPU writer](../2026-11-17-trust-reruns-m4-13/decode_cpu.py), `97a2fc4f`. The val_select sidecar confirms CPU and four threads. Its batching cannot reconstruct the evaluation archive. |
| December 17 diagnostic | First global evaluation batch only. Historical loop, CPU PyTorch 2.9.1+cpu, one intra-op and one inter-op thread. | Private aggregate `receipt.json`, `pilot.py` SHA-256 prefix `be008c857b14`, lines 29–61 and 71–154. The worker, monitor and verifier match their local pins. The pilot matches the receipt and the returned aggregate matches its rows. These consistency checks do not independently authenticate the original archive. |

Both sidecars agree on step 115000, lookahead zero, the [checkpoint pin](../../src/fidetype/pretrained/manifests/t15-m4-13.json) and all [model settings](../2026-11-15-m4-13-long-train/config.json) with 45 sessions. The historical writer records the checkpoint digest, not an ordered digest of complete output matrices. The December output-file hash binds a later snapshot. It cannot establish the bytes present when the learned guard ran.

## Checks on the mismatch

- The [preparer](../2026-11-13-m4-01-02-lookahead/prep.py) sorts validation group names, assigns odd zero-based positions to evaluation and casts features through float32 to float16. The [loader](../2026-11-15-m4-13-long-train/t15.py) keeps known items in roster and numeric index order. The decode loop stably sorts by length, zero-pads in float32, applies log-softmax and saves valid float32 rows only. Frame count is `(bins - 14) // 4 + 1` for inputs at least 14 bins long.
- Before reporting the mismatch, the pilot checked the archive and checkpoint digests, all eligible input lengths and the complete ordered archive key list. The boundary length was tied. The pilot selected after sorting the full roster. For the first 16 it required exact feature bytes against the cache, matching session table, strict state load, matching output keys, shapes, finite values and float32 dtype. It executed the original `torch.no_grad()` block from Git. Both producers use evaluation mode with cuDNN disabled. The [recorded result](../../wiki/log.md) was zero complete byte matches across that batch. A single differing bit can fail a matrix. There is no recorded bound on the errors or proof of changed decisions. The earlier exit 3 had no usable receipt.
- Comparing Git blobs at `01cea4b0` and `8bb91409`, the prep script, model config and [GRU source](../../src/fidetype/decoders/lookahead_gru.py) are each byte-identical. The evaluation writer changed a docstring. In its loader only the priority helper changed. The calibration writer changed path handling and file publication since `97a2fc4f`. Its inference loop has the same Python syntax tree. The [learned-score producer](../2026-11-18-p5-23-learned-confidence/run.py) still reads these two distinct archives through the [roster-order helper](../2026-11-16-p14-05-safe-wpm/run.py). The changes since `52ef14c2` concern paths and the reported metric version.
- The [pretrained check](../2026-11-19-p14-01-pretrained/results.md) used another inference implementation and another guard. Its action agreement cannot validate the learned scores. Neither the downstream word decoder nor the guard runs in the pilot's matrix comparison.

## Generated arithmetic check

[synthetic.py](synthetic.py) uses the production causal convolution and GRU forward path with generated, float16-rounded inputs and a randomly initialized model. It keeps 512 input channels, 41 outputs, patch 14, stride 4 and L0. It reduces the network to two synthetic sessions, one layer and 32 hidden units. The only switch between forwards is whether PyTorch may use oneDNN during the grouped `conv1d` call. The model, batch, valid lengths and all other dispatch settings stay fixed. The third forward restores the first setting.

From the repository root, supply an existing trusted CPU-only package directory in `$cpuPackages` if torch is outside the environment. Omit the optional argument when the environment already has this build.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-t15-source-audit/synthetic.py --cpu-packages $cpuPackages
```

Generated CPU observations with PyTorch 2.9.1+cpu and NumPy 2.5.4. Counts refer to entire valid matrices. Differences are maxima over valid elements.

| Stage | Same setting, equal | Changed setting, equal | Changed setting, max absolute difference |
|---|---:|---:|---:|
| Smoothed features | 16/16 | 0/16 | 2.3841858e-7 |
| Final log probabilities | 16/16 | 0/16 | 9.5367432e-7 |

A change confined to the first convolution was sufficient here. Other builds may select different kernels. This CPU comparison cannot identify the first differing operation in the historical CPU/GPU comparison or justify a tolerance.

## Evidence still required

1. **Shared hold.** Preserve the failed diagnostic. Seek an independently authenticated contemporaneous record of the complete ordered outputs or scores. The [split hashes](../2026-11-18-p5-23-learned-confidence/run.py) bind membership only. The [memo lookup](../learned-score-joint-replay/audit_sources.py) uses transformed inputs and returns candidates. Neither authenticates all original evaluation outputs. No such full historical pin was established here. Without one, the reconstruction path still requires exact verification of all 701 outputs. Any new real diagnostic would require separate authorization and review. Do not substitute calibration batching, relax equality or retry the failed check.
2. **[P5-25](../frozen-score-online-replay/plan.md), `43c88bac`.** The [verifier](../frozen-score-online-replay/t15-inputs.md) needs an authenticated historical ordered score record or an independent reconstruction with authenticated outputs, word resources and frozen guard `tcfg-4211e41a0b5d69b9`. Verify all scores including masked ones, eligibility at 0.87, fallback, exactness, counts and 20 ms input durations. Join pooled decisions before sorting chronologically. Independently attest the ordered binary64 score and commit-bit digest and exact text-free projection. The two writable sentence files cannot certify each other.
3. **[P5-26](../learned-score-joint-replay/plan.md), `0ffedd44`.** Even an authenticated score list is insufficient. Independently bind the [source bundle](../learned-score-joint-replay/t15-preparation.md) and projection. Preserve the seed-zero 180/271/271 split, 701 evaluation positions and the original 300 uniform and 300 shuffled draws with their generation order. Verify 13 ordered features, native scores, whole-sentence eligibility at zero cutoff, candidate joins, losses, M4-13 grounding and frozen Qwen semantics. Only the first 180 references set the fluency median. Neither the older M4-12 joint results nor the online projection can supply these inputs.
