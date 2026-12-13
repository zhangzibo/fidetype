# Collector local offer ranking cold review

**Changes requested, 2026-12-12.** This handoff identifies the working files reviewed against the [accepted design](../design.md). Both reproductions used generated inputs, temporary files, the normal collector CLI and an in-process replacement for the LSL source.

1. **Collector metrics can overwrite a selected model.** In [config.py](../../../src/fidetype/collector/config.py), the loader accepts a model path of `local.npz` and a service metrics path of `./local.npz`. Both `--check` and the ordinary run with ranking off returned 0. Shutdown replaced the synthetic model bytes with metrics JSON. Reject a writer destination that aliases a ranker input before starting the collector. Cover model and controls paths and verify preservation of existing bytes.
2. **A damaged local model can stop baseline collection.** In [lm_rescore.py](../../../src/fidetype/collector/lm_rescore.py), the optional model loader catches a bad ZIP directory. A one-byte change to the first compressed block of the generated model's header retained the directory but caused decompression to raise `zlib.error`. With the session grant, this escaped the CLI before collection. Handle decompression failure at model load and verify that the same synthetic stream still produces its guard decisions.

The two focused CLI tests passed. An independent generated run through guard, ranker, provenance and stdout produced OFFER, COMMIT and ABSTAIN in that order both with and without the grant. All six exported ledger references matched ledger append order. Only the granted OFFER received display indices. The action, shown choices, confidence, input reference, config ID, commit extent and sequence matched the baseline item by item. The ranker receives the eligible choices, and the tested session replacement ended the grant. All review traffic stayed in process.

| Working file | Git blob |
|---|---|
| src/fidetype/collector/lm_rescore.py | `88cbc151427b520745872319ad71a894b3254dac` |
| src/fidetype/collector/config.py | `348705c3fbf96aad1a0bcbb40ae065f129189618` |
| src/fidetype/collector/__main__.py | `219415113c63df5ba31eb1629df913dabed88643` |
| src/fidetype/collector/service.py | `5f1ef70f9695d0e80d37df74e85014a76264c246` |
| src/fidetype/collector/processors.py | `5d2a6d30c24c908ba8cf4812252c4adea82379f6` |
| src/fidetype/collector/provenance.py | `0bd8547a35280a4571c3389efdbd051538c486b8` |
| tests/test_collector_lm_rescore.py | `41e076779d922dc145ae1644dae576c2c55a7004` |
| docs/collector.md | `0636116d9d2fe0be76e64c1650f5bc22e5b8449e` |
| spec/feps/0006-collector.md | `4fe885ff3c47398b3e6977048a489f801bb5c762` |

## Recheck of the two findings

**PASS for both findings.** All 24 focused synthetic CPU tests passed. The bare loader raised `zlib.error` for a damaged DEFLATE header. The granted collector run completed in guard order and matched baseline actions, shown choices and input references.

The alias tests covered both ranker inputs across eleven writer and path cases, including hard links and per-session templates. An independent replay of the original metrics collision returned exit code 2 for each asset in all three modes (configuration check, ranking off and ranking granted). Each asset retained its original bytes.

In an independent in-process LSL run, the fixed guard emitted OFFER, COMMIT and ABSTAIN in the same order with ranking off and on. Only the granted OFFER gained display indices. Commit extent, choices, confidence, input reference, config ID and sequence matched. All six exported ledger references matched ledger append order. This check passed again after the provenance processor changed during review.

| Rechecked working file | Git blob |
|---|---|
| src/fidetype/collector/lm_rescore.py | `9d2adf2863e58f4e759b13a235323a4c3345fb1f` |
| src/fidetype/collector/config.py | `fe52b7db16c3f8127b154ed044a9d57de00618eb` |
| src/fidetype/collector/__main__.py | `219415113c63df5ba31eb1629df913dabed88643` |
| src/fidetype/collector/service.py | `5f1ef70f9695d0e80d37df74e85014a76264c246` |
| src/fidetype/collector/processors.py | `5d2a6d30c24c908ba8cf4812252c4adea82379f6` |
| src/fidetype/collector/provenance.py | `b63293900bbb012593a1e113b1042158eb0928e6` |
| tests/test_collector_lm_rescore.py | `2706c99f380da0f544b55e8298b94d461be4a3d7` |
| docs/collector.md | `0636116d9d2fe0be76e64c1650f5bc22e5b8449e` |
| spec/feps/0006-collector.md | `4fe885ff3c47398b3e6977048a489f801bb5c762` |
