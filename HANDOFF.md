> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](README.md).

# HANDOFF: where are we

This page shows the **current state only**. Keep it short (about 150 lines). Replace old text. Do not stack dated updates here. Move old text to [docs/archive/](docs/archive/) when it is no longer current.

Start each CLI session with the [shared handbook](AGENTS.md), this page, the [tracker](wiki/progress/tracker.json) and the [decision queue](wiki/questions/decision-queue.md). These records are authoritative across CLIs. Claude-specific memory is optional.

## Where we are (2026-12-19)

The project is in a **planned pause**. The owner re-evaluates the direction. Do not start new work during the pause unless the owner asks.

| Area | State |
|---|---|
| Release 0.2.0 | Published: PyPI (`fidetype`), npm (`@fidetype/sdk`), crates.io (`fidetype`). GitHub releases `py-v0.2.0`, `ts-v0.2.0`, `rs-v0.2.0` (the Python release has the Windows installer `fidetype-0.2.0-windows-x64-setup.exe` + `.sha256`). All three tags point at `ada39b4c`. |
| Pretrained weights | On [huggingface.co/fidetype](https://huggingface.co/fidetype). `willett-hw-v2` pinned at commit `91f1c74b`. `toronto-semg-cnn` pinned at commit `f958a035`. Manifests: `src/fidetype/pretrained/manifests/`. |
| Preprint 1 | **On hold** (owner decision, 2026-12-19). The owner wants only landmark-level papers. The results stay on GitHub as research records ([papers/README.md](papers/README.md), [experiments/README.md](experiments/README.md)). Do not post to bioRxiv. |
| P19-19 | Done (`3dca8a82`, [results](experiments/2026-12-18-p19-19-front-end/results.md)). H1 passes (H PER 0.3648 against 0.3861). Control C1 fails for 3 of 6 runs. The next step is parked. |
| Main CI | The `tests` workflow is green at `ada39b4c`. The `MNE Raw replay` workflow fails (see Open follow-ups). |
| GPU | Idle. |
| Long-running jobs | None. Nothing to check, stop or resume. |

## Candidate directions for the re-evaluation

These are options only. The owner has not decided. Do not start any of them without the owner.

| | Direction | Tracker items |
|---|---|---|
| (a) | Safe label-free self-teaching from daily use, with a guarantee. Also "did the user mean it" (intended against unintended output). | P19-03, P19-08, P19-25, P17-06, P17-07 |
| (b) | A "truth meter" for generative brain decoding: how much of the output comes from the brain signal and how much from the generator. | P20-01, P20-02 |
| (c) | The no-brain test on large LLMs: run the no-brain audit on decoders with a large language model back end. | (no item yet; see [docs/no-brain-audit.md](docs/no-brain-audit.md), [experiment](experiments/2026-12-10-no-brain-audit/)) |

Other parked groups (owner start only): new GPU studies (P19-10 and the other D-53 runs, the P19-19 next step), stronger-decoder rows, outside-data rows (P19-20 needs the CSL-EMG data), PR and hosted-check rows, the P8-12 remainder, quiet-machine timing tests.

## Map of the repo

| Path | What it holds |
|---|---|
| `src/fidetype/` | The Python package (stream format, trust layer, adapters, decoders, pretrained loader, CLI). |
| `sdk/` | TypeScript, Rust and C SDKs. |
| `spec/` | The stream spec, FEPs and conformance vectors. |
| `tests/` | Python tests (pytest). |
| `benchmark/` | Benchmark results, site and submissions. |
| `docs/` | Public user docs. `docs/archive/` holds old HANDOFF entries. |
| `examples/`, `tutorials/`, `templates/`, `demo/`, `contrib/` | Code examples, tutorials, an adapter template, the offline demo, community helpers. |
| `experiments/` | Research records, one folder per experiment. Index: [experiments/README.md](experiments/README.md). |
| `papers/` | Paper drafts and outreach drafts. Index: [papers/README.md](papers/README.md). |
| `wiki/` | The LLM wiki: sources, concepts, entities, questions, diagrams, progress. Index: [wiki/index.md](wiki/index.md). |
| `references/` | Raw sources. Only `README.md` and articles are committed; `papers/` and `repos/` are git-ignored. |
| `tools/` | Build and check scripts (progress, drawio, session, hygiene, ...). |
| `release/`, `assets/`, `LICENSES/` | Release helpers, images, third-party licence texts. |
| `data/`, `_site/`, `agent-memory/`, `node_modules/` | Local only (git-ignored or placeholder). Never commit data. |

Key entry files:

| File | Use |
|---|---|
| [README.md](README.md) | Public start page. |
| [AGENTS.md](AGENTS.md) | Shared rules for every agent CLI: work cycle, hard rules, commit recipe. |
| [CLAUDE.md](CLAUDE.md) | Claude Code additions (orchestrator + subagents). |
| [wiki/progress/tracker.json](wiki/progress/tracker.json) | Task status. Build the dashboard with `node tools/progress/build.js`. |
| [wiki/questions/decision-queue.md](wiki/questions/decision-queue.md) | Owner decisions: open and decided. |
| [wiki/questions/roadmap-standard.md](wiki/questions/roadmap-standard.md) | The roadmap with every P-item. |
| [experiments/README.md](experiments/README.md) | Index of research records. |
| [papers/README.md](papers/README.md) | Index of paper drafts. |
| [RESEARCH.md](RESEARCH.md) | Plain summary of the results. |
| [docs/RELEASING.md](docs/RELEASING.md) | Release steps. |

## Status counts

From `wiki/progress/tracker.json` (`tasks`, 945 items, 2026-12-19):

| Status | Count |
|---|---|
| done | 756 |
| in_progress | 55 |
| todo | 35 |
| parked | 28 |
| externally_blocked | 71 |

Recount with:

```bash
node -e "const t=require('./wiki/progress/tracker.json');const c={};t.tasks.forEach(x=>c[x.status]=(c[x.status]||0)+1);console.log(t.tasks.length,c)"
```

## Open follow-ups (small)

| Item | State | Action |
|---|---|---|
| `uv.lock` is stale | Last changed 2026-12-12. The `arrow` and `grpc` extras were added on 2026-12-14 (`1b1d0b8d`). The `MNE Raw replay` workflow fails because of this. | Run `uv lock`. **Agents never use `uv` on this PC** (owner rule). The owner or a CI job does it. |
| `package.json` | npm auto-corrected `package.json` at publish. | Run `npm pkg fix` in the TypeScript SDK before the next release. |
| Expired GitHub secrets | `NPM_TOKEN` and `CRATES_IO_TOKEN` are expired. Trusted publishing works without them. | The owner can delete them. |
| Open PRs #3 and #4 | Test PRs (#3 KT scoring, do not merge; #4 installer draft). | Leave them. Close when no longer needed. |

## How to resume

| Step | Command |
|---|---|
| 1. Read the resume summary | `node tools/session/start.js` |
| 2. Check main CI | `gh run list --branch main --limit 5` |
| 3. Check open PRs | `gh pr list` |
| 4. Check the GPU queue | Look at the queue state and logs in `<data root>\derived\gpu-queue\` ([AGENTS.md section 4](AGENTS.md#4-environment)). GPU work runs only through the queue. |
| 5. Rebuild the dashboard after tracker edits | `node tools/progress/build.js` |
| 6. Run the hygiene check | `node tools/hygiene/check.js --ci` |
| 7. Commit | Use the private-index recipe in [AGENTS.md](AGENTS.md#repo-and-git). |

## Hard rules

The hard rules are in [AGENTS.md section 3](AGENTS.md#3-hard-rules) (repo and git, GPU and data, public wording, key decisions). Do not copy them here.

## Archive

Old HANDOFF updates, newest first. Paths, commands and "now" statements in them are stale.

- [docs/archive/handoff-2026-12-08-to-2026-12-19.md](docs/archive/handoff-2026-12-08-to-2026-12-19.md)
- [docs/archive/handoff-2026-11-13-to-2026-12-07.md](docs/archive/handoff-2026-11-13-to-2026-12-07.md)
- [docs/archive/handoff-2026-11-08-to-2026-11-12.md](docs/archive/handoff-2026-11-08-to-2026-11-12.md)
