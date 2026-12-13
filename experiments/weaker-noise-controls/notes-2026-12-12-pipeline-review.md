# Weaker-noise pipeline integration review, 2026-12-12

**Changes requested.** Reviewed `pipeline_v2.py` at `fceb689dc27180413310c37fc40cf64abc1800d3`, `test_pipeline_v2.py` at `c4014e35428772c4974c797f2f54bdeebf6dd585`, and `pipeline-v2.md` at `05d9caa28dcf695a6f6ed4da316c40742099b63d`.

1. **Implementation identity can name code that never ran.** At `pipeline_v2.py:39`, both identity checks read module files from disk after import. In a disposable source copy I imported the pipeline, then edited the copied replay function so every guard would fail. The pipeline returned three successful systems. All six cards identified the edited replay blob, while the process executed the earlier function. The optional commit comparison also uses the on-disk bytes. Tie the provenance to the code loaded for the run, or decline to return verified implementation identity when that binding cannot be established. Recheck the edit-after-import case as well as changes during execution.

2. **One guard's identity failure can abort its siblings and disclose the guard's error text.** At `pipeline_v2.py:98`, a generated guard whose `config_id` property raised an ordinary `RuntimeError` escaped the per-system handler. Both healthy guards received zero calls and the exception exposed the synthetic private message. The pipeline reads the same property again when calling admission. Handle ordinary guard failures at the identity boundary, retain a fixed per-system reason and keep resource exhaustion fatal. The two healthy systems should still complete.

3. **A shared-source failure exposes a private checkout path.** At `pipeline_v2.py:83`, removing the synthetic working copy of the shared summary raised `FileNotFoundError` containing its absolute location. The final shared evidence check also calls the same reader directly. Keep the decoder-wide abort and return a fixed diagnostic suitable for the failure report. Check both the initial read and the post-run recheck.

All nine supplied synthetic pipeline tests passed on isolated source copies with one CPU thread and both GPU visibility masks set to `-1`. The tests exercised the active replay, admission and renderer interfaces, both fluency modes, zero-commit systems, an isolated decision failure, historical blob and split checks, and draft outputs. Three additional synthetic probes reproduced the findings above. The built-in pipeline operations used CPU code. The caller still supplies the configured guard and fluency table. This review used generated signals and temporary historical fixtures only.

## Recheck, 2026-12-12

**PASS. All three findings are resolved.** Reviewed `pipeline_v2.py` at `eb887056598d2ed61766c956d88af99dfe126dae`, `test_pipeline_v2.py` at `cffbe7d6cd595044c8d60bf83496bad9d74a4bab`, and `pipeline-v2.md` at `dc4dd96acc5bf0ce19a4269907e521fe0c8ec681`.

- The fresh-interpreter loader compiled the six sources it hashed. It rejected replay source drift both after import and during evaluation. Repeating the original source substitution under ordinary import produced draft cards and outcomes without implementation hashes. That entry point also rejected a supplied source commit. The positive commit comparison used synthetic Git responses.
- A guard whose identity getter raised was omitted with the fixed identity reason in each of the three roster positions. In every case both healthy siblings completed all 12 evaluations. The supplied tests also confirmed one identity read per guard and propagation of `MemoryError`.
- An absent shared summary or split stopped the decoder input with a fixed diagnostic at either the initial read or final check. The exception carried no underlying path-bearing context.

All 14 supplied tests and six independent cases passed on isolated source copies with generated fixtures and CPU masks. This recheck covers the draft pipeline and its documented six-module source identity. Measured scoring and source verification against an actual implementation commit remain outside the recheck.
