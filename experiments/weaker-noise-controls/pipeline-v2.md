# In-memory weaker-noise pipeline

`pipeline_v2.run_pipeline(set_name, trial_ids, signals, truths, guards, llm_scores, *, source_commit=None)` processes one registered decoder input. Supply ordered, repeatable sequences of IDs, matrices and raw reference strings. Keep them stable until the call returns. Key configured guard objects by registered system name. Each guard supplies its own `config_id` and historical `decide` interface. Supply the prior fluency scorer's completed CPU lookup table.

The pipeline calls `replay_systems` once for all eligible guards. For each survivor it passes the complete replay to `admit_replay`, then passes that snapshot directly to `render_cards`. Admission checks the ordered ID and reference hashes, the historical signal digest and real flags. Both modes must pass the historical card comparison.

The return value has three keys. `provenance` is `draft`. Under `systems[system]`, `outcomes` holds flags-only documents and `cards` holds aggregates, each keyed by `llm-table` and `conservative`. `failures` maps omitted roster members to fixed reasons. A system can complete with zero commits. A shared replay or evidence error aborts the decoder input. All artifacts stay in memory.

## Source checks

The pipeline checks the Git blob ID of the exact bytes at each pinned path. The split comes from `81af859`. The summary, mode-specific source outcomes and published cards come from `ce15bfa`. It compares checkout files with pinned content, allowing Windows checkout line endings, and checks their original raw-byte hashes again before returning artifacts. The split digest covers the pinned manifest bytes. Each output mode carries the corresponding historical outcome and card blob IDs.

An ordinary Python import produces draft artifacts without implementation blob IDs. To record those IDs, load the pipeline in a fresh interpreter before importing any of the six implementation modules or constructing the guards. With the SDK available, use the following entry from the repository root:

```python
import runpy

loader = runpy.run_path("experiments/weaker-noise-controls/pipeline_v2.py", run_name="_pipeline_bootstrap")
pipeline = loader["load_verified_pipeline"]()
```

Call `pipeline.run_pipeline` on the returned module. The loader compiles the pipeline, replay, admission, level scorer, card renderer and benchmark module from the bytes it hashes. It bypasses bytecode caches for those modules. Git blob IDs use LF-normalized source. The pipeline checks the checkout against those loaded blobs before replay and again before returning. An optional full implementation commit must match all six blobs. These are source identities for an in-process run using the loaded functions; upstream decoder weights, other dependencies, cache contents and configured guards remain the caller's responsibility. The draft label applies to both entry points.

The pipeline reads each guard's config ID once before replay. An ordinary identity failure omits that system with a fixed reason. Resource exhaustion aborts the run. An unavailable or changed shared evidence file aborts the whole decoder input with a fixed diagnostic.

## Remaining gates

The synthetic integration exercises the public artifact format and failure handling. Measured scoring requires independent review of the integration, review and publication of the prospective protocol, and a verified historical loader, configured guards and CPU fluency cache-miss path for all ten systems. Publication of measured artifacts belongs to the subsequent results run under the [plan](plan.md).
