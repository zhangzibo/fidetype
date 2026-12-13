# Draft CLI cold review, 2026-12-12

**Changes requested.** Two generated T15 cases distinguish the CLI's admission behavior from the protocol and its documented input contract.

1. **A missing guard suppresses valid sibling systems.** `run_draft.py` includes all guard paths in the mandatory set in `_study_files`. In a generated fixture I removed just the B1 guard and its pin. Direct `run_study` retained both sibling systems with identical artifacts. The CLI exited 2 before the builder and produced no manifest. The protocol requires a missing system-specific input to stop that system and report its omission. Represent an explicitly unavailable guard separately from a present, unpinned guard. Keep shared inputs mandatory, verify every present guard, and ensure a file that appears after preflight cannot be used without a pin. Test that the writer receives both intact siblings and the fixed failure reason.

2. **A supplied fluency model can pass with the wrong registered identity.** The CLI validates its bytes against the manifest author's SHA-256. The independent `fluency_v2.MODEL_SHA256` check runs only on a cache miss. I supplied a small generated placeholder and its correct manifest digest on a cache-complete run. The CLI exited 0 and wrote eight draft artifacts for two systems. No backend loaded and this probe changed no scores. The guide calls a non-null model a pinned CPU fluency model. Check its manifest digest against the registered digest before decoder construction. Retain the explicit null option for cache-only operation and test both cases.

**Scope and checks.** I traced the three input layouts against `inputs_v2` and `guards_v2`, the asset roles against `build_word_decoder`, and the arguments and report against `run_study` and `write_draft`. The CLI checks the exact path roster and verifies file bytes on both sides of the study. These checks assume stable snapshots. Caller-chosen digests do not independently establish the decoder origin of a cache or the identity of executed source. The writer controls the fresh destination, validates the historical evidence and emits draft-only files. Generated output contained none of the tested path, candidate or trial markers.

Twelve checks passed on isolated TEMP source copies: seven supplied cache/parser cases and five independent cases, including both reproductions and rejection of each missing CPU mask before loading. A separate fresh-process probe confirmed that direct descriptor writes and child-process output were suppressed on failure. The two integration probes used the real study and writer with generated historical evidence and a stand-in word builder. Eight supplied model-fixture cases were deselected. All inputs were generated; no model, live participant data or measured output was used.

| Reviewed file | Git blob |
|---|---|
| run_draft.py | `029c96523a9ad4fed5e412c4f8bd934a148203f5` |
| test_run_draft.py | `b653c203b0ab4c0030cd0376cd25329a82d95332` |
| draft-cli.md | `a051811eb0118a601e78830e86be03ec53229318` |

## Recheck, 2026-12-12

**Changes requested for failure reporting.** Both original findings are resolved. A missing or mismatched guard now omits only its system. A non-null model must match the registered digest and its file hash before decoder construction, including on cache hits. The guide describes both gates.

I traced calls to the actual `guards_v2.ft.load` on generated T15 inputs. Changing one guard by a single byte left its temporary loader path absent. Both sibling paths contained exactly their pinned bytes. The loader never received the mismatched bytes or an original guard path.

One regression remains in `run_draft.py` at `report["failures"].update(failures)`. With both a mismatched B0 guard and a changed historical B0 card, the real pipeline reported `historical source unavailable or mismatched`. The written manifest replaced that reason with `guard identity mismatch`. B0 stayed omitted and the admitted sibling retained its artifacts. Preserve the pipeline's specific evidence failure as `run_study` does. Replace its generic `missing guard` reason when the guard loader can explain it, and continue to suppress artifacts on post-replay guard drift. Add a combined-failure regression at the manifest boundary.

Ten generated TEMP cases passed, including the combined-failure reproduction, two loader traces, and the supplied missing, late, drift and model-pin cases. Tests used a stand-in word builder, real guard loading and the real draft writer. Reviewed blobs were `bb32afbbc7ff0f67860f2cd48ff492fbd48c541d` (CLI), `38fcc991ae97240e7e08ddc911cc28a55b01aecb` (tests) and `f50a61e1578ccb0b264e0082f342accf6fa8543b` (guide).

## Final failure-precedence recheck, 2026-12-12

**PASS.** With a mismatched B0 guard and a changed historical B0 card, the written draft manifest retained `historical source unavailable or mismatched`. In a separate A0 case, removing its guard and changing its historical conservative outcomes produced the same reason. Only B0 remained admitted in that case. All four of its written artifacts matched the generated baseline, and the destination contained exactly those artifacts and the manifest.

Seven generated CPU cases passed through the CLI entry point with temporary inputs and outputs, a stand-in word decoder, the real pipeline and the real draft writer. The six supplied cases also checked guard-only failure reasons, a late guard, and suppression of artifacts after post-replay guard drift. This resolves the remaining CLI finding. The verdict covers draft failure reporting only.

Reviewed Git blobs: `run_draft.py` at `75a69afcda454cf034bcacb15bc415169cefc884` and `test_run_draft.py` at `d318cd53bf750b9f6e668b7a067218fc45495079`.
