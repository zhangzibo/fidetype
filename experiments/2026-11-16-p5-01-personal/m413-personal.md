# M4-13 personal guard replay adapter (unregistered)

This adapter asks how a fixed T15 word decoder behaves with a static guard or a guard recalibrated for **the same participant**. It supports one profile for T15 across sessions. A session, guard variant, feedback simulation or random seed is a repeated condition for T15. The input cannot estimate a between-person effect.

## In-memory entry

`m413_personal.replay` accepts two `Partition` objects. The four data columns follow the historical rerun loader's `load_part(..., with_keys=True)` return order: float32 phoneme log-probability matrices, word references, aligned phoneme-symbol references and trial keys. Supply the separately verified participant and checkpoint identity for each partition. The adapter has no file loader or experiment launcher.

| Required argument | Source and meaning |
|---|---|
| `select`, `held` | The documented M4-13 long0, lookahead-zero splits have 722 val_select and 701 val_eval items. Each matrix has 41 columns in B2T symbol order at 80 ms per frame, blank index zero. Each word reference must be available; a missing reference stops the replay. |
| `select_keys`, `held_keys`, `session_order` | Independent complete split rosters and original session order. Keys follow `session\|part\|split-local-index\|L0`. The same session and split-local index can refer to distinct trials in the two parts. Verify the raw trial mapping and source exclusions before constructing the columns. |
| `checkpoint_sha256`, `decode_fn` | Verify the successful M4-13 finish marker, best checkpoint, both decode metadata files and their associated matrices. Supply the frozen P14-03 word route (phoneme beam, lexicon, tuned n-gram settings), including its behavior on recomputed temperatures and null inputs. The adapter compares the supplied checkpoint pins and rosters. A caller-supplied string alone cannot attest file contents or decoder resources. |
| `initial_count`, `n_recal`, `seed`, `arm` | Explicit initial val_select prefix size, later fit-block size, seed and one of `static`, `drift`, `drift_guard_risk`. For paired arms use identical admitted inputs and settings, starting each call from a fresh calibration. |

## Chronology and denominators

1. Fit the initial SDK guard on the specified val_select prefix. Word labels score sentence correctness; phoneme-symbol references fit frame temperature. The original checkpoint was itself selected using val_select PER.
2. Replay the remaining val_select rows in session/index order. The adaptive arms call `PersonalTrust.decide`, record the issued decision, then call `feedback` with that item's word reference (oracle). Score drift uses the SDK's `p_top1`. Risk drift uses the observed wrong-commit loss. The opt-in third test uses guard risk with the original split alarm budget. The static arm keeps its initial guard.
3. When the SDK has an open proposal and enough labels, pass the matching fit-block phone references to `maybe_recalibrate`. The SDK uses the older `n_recal` labels for fitting and the next 48 for its check, with the update taking effect on subsequent decisions. The public updater performs its own null checks, acceptance, rejection and tightening. The report counts the fit and check labels allocated per attempted proposal, including rejected proposals. The initial fit is reported separately.
4. Score every val_eval item with the resulting fixed guard. Within this adapter, val_eval labels enter only at scoring. Each session contributes counts to one participant total. Wrong-commit rate and its two-sided CP95 use **all scored items**, including OFFER and WITHHOLD. Precision uses **commits only** and is undefined at zero commits. Coverage uses commits over all scored items. The report counts OFFER and WITHHOLD separately. A tightened item means the controller had already tightened before that decision. It is distinct from a naturally abstaining decision.

Both partitions require canonical B2T phone-symbol references. Each reference contains at least one nonblank phone. A single internal ASCII space represents SIL between words. The adapter checks these references and requires a callable matrix-to-word readout before fitting.

The historical word readout used three settings from `tune.json`, selected on 400 trials with published logits. The T15 split audit mapped 16 of those trials to the 701 val_eval items and another 16 to val_select. Excluding the 16 val_eval tuning trials changed the edit penalty to 8 on an exact WER tie. The effect on this personal guard's commits and errors is unknown. For historical reproduction, pin the exact tuning artifact and its trial-to-split mapping alongside the word readout and resources. An exclusion retune requires its own declared artifact identity and tuning roster. [T15 split audit and retune follow-up](../../wiki/questions/t15-split-audit.md)

The fit/update stream and the terminal held-out evaluation are separate offline splits. Their sessions overlap in calendar time. The held-out report therefore measures a fixed operating point; it cannot establish prospective day-to-day performance. Selection-stream results include adaptation items and must stay separate from held-out evidence.

## Decisions and evidence still needed

- Freeze the private input manifest, trial mapping, word decoder resources, participant identity, prefix and fit sizes, feedback assumption, seeds and arm comparison before a measured run. Determine whether the selection stream has enough post-trigger labels for both fit and check. A run with zero proposals cannot demonstrate a recalibration benefit.
- The T12 Part R plan used score-record replay with an initial offer-only check block, a daily arm, decoder-specific proxy nulls and a permutation analysis. This adapter exercises the current public controller with actual decoder inputs. Its initial SDK calibration, separate candidate fit block and terminal evaluation differ from that historical design. A literal reproduction of the four T12 arms and R1–R5 on T15 needs a separate design for check-block chronology, daily resets, null evidence and permutation controls. The T12 day-level shuffled counts and uniform guard risks cannot be reused for M4-13.
- The published T15 summaries give aggregate results for other guards. They do not supply paired item keys, word and phone labels, live guard scores, errors and post-alarm check labels for this replay. Historical log-probabilities alone also lack word labels and a frozen word readout. Oracle feedback is simulated; actual corrections and notice rates would require additional observations. This implementation supplies no measured P15-19 result, registration or P11 evidence.

Sources: [P5-01 plan](plan.md), [guard-risk addendum](plan-p5-10.md), [M4-13 rerun input contract](../2026-11-17-trust-reruns-m4-13/common.py), [M4-13 update-gate design](../2026-11-17-p15-03-f1-m4-13/plan.md), [cross-rerun summary](../../wiki/questions/m4-13-trust-reruns.md).

Generated CPU batch, from the checkout root:

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -m pytest -q experiments/2026-11-16-p5-01-personal/test_m413_personal.py
```
