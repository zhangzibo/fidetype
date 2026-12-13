# Draft weaker-noise study integration

`study_v2.run_study` processes one decoder input and returns the draft report in memory. This integration has been exercised with generated resources. It has no command-line entry point or results writer.

| Argument | Caller supplies |
|---|---|
| `set_name` | One registered decoder input, `t15`, `m413` or `t12`. |
| `repo_root`, `derived_root` | The checkout used by admission and the directory containing this input's derived resources. The checkout check keeps the saved guard and pinned evidence on the same repository path. |
| `decoder`, `lexicon` | A configured CPU word decoder with the historical `words_fn` and temporary `_wcache`, and its matching pronunciation lexicon. Supply a dedicated decoder instance because the decoder stage resets its word cache on a miss. |
| `p5_cache`, `p6_cache`, `previous_nbest` | Already decoded n-best mappings for this decoder. P5 is required and can be empty. P6 and the previous signal-run cache are optional. Cache keys alone cannot establish decoder identity. |
| `p5_scores_db`, `p6_scores_db`, `previous_scores_db`, `model_path` | Closed, checkpointed, single-link local fluency databases and the pinned CPU model path. The previous database is optional. A generated fixture with all required scores can pass `None` for the model path. |
| `archive_reader` | Optional trusted reader for the held-input archive. The default numeric NPZ reader disables pickle. |

The loader verifies trial order, references and the historical signal digest before cache preparation. One fluency scorer serves both guard rescoring and the admission table. It preserves their different historical cache precedence and shares newly computed scores. Loaded guards use the same decoder pipeline across real, 5% and 10% inputs.

The result has `provenance`, `systems` and `failures`. Each successful system has flags-only outcomes and aggregate cards for both fluency modes. Guard load, identity and evaluation failures omit that system's artifacts. A source-integrity failure takes precedence over a missing-guard reason. Shared resource failures abort the call with a fixed stage diagnostic. Trial IDs, candidate strings, score tables and filesystem paths stay outside the report.

## Remaining prerequisites

The full-study tests cover four generated T15 trials and six generated T12 trials. The T12 fixture uses the checkpoint metadata and registered test-session order. A separate generated reader failure verifies that memory exhaustion aborts before replay and reaches the caller as a fresh `MemoryError` with a fixed stage message and an empty exception chain. Full-study coverage of M4-13 remains open.

The study integration needs independent review. A measured run also requires a reviewed and published prospective plan, verified decoder and lexicon construction, decoder-specific cache provenance, the matched held-out resources and a pinned CPU fluency backend for cache misses. Source checks in the downstream pipeline cover its stated scope. They do not attest the caller's resources or the entire study implementation. The synthetic checks provide integration evidence only. See the [plan](plan.md) and [pipeline contract](pipeline-v2.md).
