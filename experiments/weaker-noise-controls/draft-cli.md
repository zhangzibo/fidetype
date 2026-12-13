# Offline draft round trip

`run_draft.py` takes one private UTF-8 JSON manifest and a fresh local destination for one decoder input. Its two required options are `--manifest` and `--destination`. Use the isolated repository Python with `-I`. The process requires `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1` before loading the decoder. All paths must be absolute and local. Keep the manifest outside version control.

| Manifest field | Required value |
|---|---|
| `schema` | Literal `weaker-noise-draft/1` |
| `set_name` | One of `t15`, `m413`, `t12` |
| `repo_root`, `derived_root` | This checkout and the private input root containing the historical layout |
| `text_assets` | Object mapping `lexicon`, `word_counts`, `char_lm` and, for T12 only, `word_lm` to files |
| `nbest` | Object mapping `p5` and optionally `p6` and `previous` to JSON cache files |
| `scores` | Object mapping `p5`, `p6` and optionally `previous` to closed, checkpointed, single-link SQLite files |
| `model` | Local pinned CPU fluency model file, or JSON `null` for cache-only scoring |
| `sha256` | Object mapping every required input file path to its lowercase 64-digit SHA-256 |

Include the text assets, n-best files, score databases and any model in the hash map. A supplied model must match both its manifest digest and the registered `fluency_v2.MODEL_SHA256`, even when the score cache covers every candidate. Use `null` for cache-only operation.

Include a digest for each present guard selected by the [guard loader](guards_v2.py). A guard absent from disk may be omitted from the hash map or retain its expected digest. A present guard without a digest makes the manifest invalid. The following shared files under the derived root are mandatory:

| Set | Additional files |
|---|---|
| T12 | `texts.json`, `logprobs-meta.json`, `logprobs.npz` under `2026-11-13-confirmatory-t12-v2/` |
| T15 | `texts.json`, `sessions.json`, `logprobs-m4-12-fixed0.npz` under `m4-01-02-lookahead/` |
| M4-13 | The same two T15 metadata files and `logprobs-m4-13-long0-val_eval.npz` under `m4-13/` if present, otherwise under `trust-reruns-m4-13/` |

Each n-best JSON object maps a lowercase 40-digit frame hash to an ordered list of candidate records. An empty object is a valid explicit P5 cache. Keys convert to 20 bytes. Duplicate JSON keys fail at any depth. Every row must meet the existing [n-best contract](nbest_v2.py), including finite scores and distinct candidates in descending score order. Supply a trusted JSON export for the selected decoder. The CLI has no pickle reader or conversion mode.

The CLI verifies shared inputs before decoder construction and again before writing. It copies each verified guard into a temporary private directory for the guard loader. A guard missing at preflight stays excluded if its file later appears. A missing or unreadable guard yields `guard loading failed`; a digest mismatch yields `guard identity mismatch`. The CLI rechecks loaded guard files before writing and omits the affected system on drift. Other systems retain their own admission results. Use stable, read-only inputs throughout. The manifest attests the bytes selected by its author. Establishing their decoder, split and cache provenance requires independent evidence. The builder also checks the pinned release settings and text assets. The study checks the registered ordering, signal digest and historical evidence.

Use a fresh directory ending in `-draft` outside the checkout and the reserved `signal-v0.2` tree. Exit 0 means the writer completed the draft bundle. Read `draft-manifest.json` for the admitted systems, omitted systems and failure reasons. A completed bundle may contain zero admitted systems. An interrupted write can leave a partial directory without that manifest. The CLI uses a fixed error diagnostic and exit 2 on rejection.

## Remaining gates

The generated round trip exercises a T15 fixture with cached candidates. Measured results still require independently sourced decoder-specific caches, matched held-out inputs and guards, the pinned CPU fluency backend or complete score coverage, and an authorized run under the published prospective protocol. Each system needs admission, both fluency modes, reconciliation with historical cards and final source-integrity checks. Publication and measured result generation are separate steps. [Protocol review](notes-2026-12-12-protocol-review.md) and [plan](plan.md).
