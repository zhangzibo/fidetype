# P19-05 CPU scorer: independent review, 2026-12-13

Review only. No code changed. Reviewed blobs: `score.py` `cda74278`, `test_score.py` `ee5ddb3d`, `render_results.py` `887a3c24`, `test_render_results.py` `248f2f87`, `results/scorer-metric-map.md` `9ae18868`. These are the blobs the earlier self-reviews passed.

## What I checked

| Check | Result |
|---|---|
| `preregistration.md` SHA-256 (LF) | `1971de03…83cf`. Matches the sidecar, `config.json` and `score.py` `PLAN`. |
| `p19-11-t15-control-preregistration.md` | `6c149820…d60d`. Matches its sidecar. Section 12 (C5) changes only the P19-11 T15 control. It changes no P19-05 scoring rule. The scorer only pins the file. |
| `drop_score.json` | `1dffd6e5…77a2`. Matches. Its `threshold` is 0.92. |
| Use of the LTT threshold 0.92 | No rule uses it. `make_engine` replaces the drop-score threshold with the start-guard floor 0.90 (`score.py:500-503`). The value 0.92 appears only as `drop_ltt_report_only` (`score.py:426`). This matches section 7a. |
| Live run layout (read only) | `<out>/models/<uid>/{done.json, final.pt, lp.npz}`, `checks.json`, `budget.json`, `execution.json`, `DONE`. `done.json` has `id, arm, k, seed, final_sha256, lp_sha256, n_decoded = 4560`. Keys are `<session name>|<part>|<i>`. This matches `mpd.py:554-735, 1075-1081` and what `score.py:316-383` reads. `checks.json` shows all 7 hashes ok. The repo `results/budget.json` is byte-identical to the derived copy. |
| Budget cuts | A scratch tree with the real `budget.json` (groups 0-2 cut; no model folders for cut units) passed `read_states`. Hypotheses used seed 1 only at K = 25 and K = 50, with the qualifiers "1 seed at K = 25" and "1 seed at K = 50". HG1 ignored the cut cells. The label-free share became null (J-shuf cut). The renderer accepted the summary. A failed seed-2 cell gave H1 N, M-N, HG1 N and G-N. No crash and no silent redefinition. |
| Formulas against sections 7-9 | T-label order and thresholds (T-F: ≥ 10 commits and LB95 > 0.05; T-V: < 70; T-P: UB95 < 0.05 and per-item UB ≤ 0.05). Clopper-Pearson bounds. Strict Fix 1 gate (grid 0.995 → 0.900, n_min 60, UB ≤ 0.05, stop at first failing level). Commit rule s_1 ≥ max(gate, block threshold), commit gate, no alarm. Check block 45, phase C 3,080, fresh 2,297, secondary layout 280, check-only variant. Session-cluster bootstrap with 10,000 resamples, `default_rng(0)`, 5th / 95th percentiles, shared draw over arms and seeds. H0 (−0.10, UB < 0), H1 (−0.03, UB < 0, every seed < 0, K = 25 / 50 / 100), H2 (−0.02, against L-200 and L-long-200), H3 (UB < +0.05, seed 1), H4 N, HG2 (T-P both seeds), HG3 (ECE ≤ 0.10, error ≤ 5 % with n ≥ 30, "too few items" counts as not met). Label order M-N → M-V → M-0 → M-T → M-P; "+parity". Z is used as seed 1 and seed 2 (section 5b). All of these are correct. |
| Metrics chosen after data | None. Every threshold is a constant from the plan. The scorer was committed (`4e875484`) before any test label was read. |
| Text and participant data | The summary holds counts, rates, bounds and integer session numbers only. A fault keeps only the fixed `ScoreFault` text or the exception type name. The CLI test checks that no truth text or session name appears. |
| Determinism | Fixed seeds (bootstrap 0; feedback RNG `[seed, U1, session, index]`), one torch thread, ordered iteration. Only the 24 h CPU cap can change the output, and then it marks units `CPU cap`. |
| Tests (CPU, `OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `-I -B`, no cache) | `.venv` has no torch: 34 pass, 5 fail with `ModuleNotFoundError: torch`. With `C:\venvs\fidetype-rocm\Scripts\python.exe`: **39 of 39 pass**. No repo file changed. |

No CPU dry-run output exists outside the live folder, so I did not run the scorer end to end on real lp archives.

## Findings

### HIGH

None.

### MEDIUM

None.

### LOW

**L1. HG1 reads N while the guard label is G-F.** `score.py:192-201, 222-232`.
- Plan clause: section 9 HG1 "pass iff no condition has label T-F"; section 9b "G-F: HG1 fails (any T-F)".
- Scenario: O-full gets T-F (15 wrong in 60). Lin-200 fails on the GPU. The summary shows HG1 = N and guard label G-F. By 9b, G-F means that HG1 failed. A reader sees two answers. One observed T-F settles HG1 as fail. A missing cell cannot change that.
- Fix: set HG1 = "fail" when `observed_failures` is not empty. Keep `complete = False` and the `missing` list. Change the renderer HG1 check (`render_results.py:144`) to match. This reverses finding 3 of the earlier cold review. Make that choice in the open and record it.

**L2. The decoder-text fallback uses a different input.** `score.py:508-511`.
- Plan clause: section 8 WER / CER = "top-1 text of the frozen E2 word route".
- The guard calls the route on the stream after the frozen frame temperature (2.556 in `start_guard.json`). The fallback calls `ctx.tap(lp)` on the raw log-probs. If the fallback ever runs, those items get a different top-1 text without any notice. The layer decodes on each final decision (`dropin.py:899-908`), so the fallback should never run.
- Fix: make the fallback a `ScoreFault`, or count it in the summary and require 0.

**L3. The route cache grows without limit.** The route closure (`p14-03 run.py:77-99`) caches every n-best list by an lp hash. One engine serves about 22 units × 4,560 items, about 100,000 entries with per-character confidences. That can use about 1 GB of RAM. It does not change a result.
- Fix: build a new engine for each unit, or check free RAM before you start. Section 12 caps the CPU stage at 24 h. One process is well inside that.

**L4. No test covers the real cut layout.** `test_score.py:19-35` always writes `kept = all units` and never writes `cut` states.
- Plan clause: sections 6b and 11 (cut order, `budget.json`).
- My scratch probe passed (see the table). A regression could still break it unseen.
- Fix: add a test that uses the cut groups 0-2 of the committed `results/budget.json`, has no model folders for cut units, and checks the qualifiers and the HG1 exclusions.

**L5. Descriptive rows have unstated choices.** Section 8 does not define these. They change no label.
- `smallest_observed_parity_k` (`score.py:171-175`) uses seed 1 of J-K only.
- WER and CER keep the OOV items, while PER drops them (`score.py:627-635`). Section 8 says WER "uses the same rules as PER". The text after that points to the H1-W / H2-W rules, so I read it as the hypothesis rules.
- `label_free_share` is printed as "—" when J-shuf is cut, with no reason.
- `labels_at_open` is at least 1,165, because the gate is first evaluated after the session-17 check block. That is when the gate is first used, so it is correct, but it is not stated.
- Fix: state these four choices in `scorer-metric-map.md` before scoring. Print "N (cut)" for the share.

**L6. Test interpreter.** The metric map runs `.venv\Scripts\python.exe`. That venv has no torch, so `make_engine` raises `ImportError` and the CLI exits 2. 5 tests also fail there.
- Fix: name the CPU interpreter that has torch (for example `C:\venvs\fidetype-rocm\Scripts\python.exe -I` with the GPU masks) in the handoff block.

## Notes (no action)

- A hash fault, a "missing" unit state or a guard cross-check failure in any one unit makes the whole summary M-X / G-X / T-X with no partial results. Section 9a ("a hash, input or code check fails → M-X, no result") allows this.
- Any future `*amend*.md` file in this folder makes the scorer refuse (`score.py:57`). This is intended. It forces a new scorer review.
- The queue prune for this job has `dry_run: true`. If it ever deletes `final.pt`, `score_archive` faults on the hash check.

**Verdict: ready to score.** (The LOW items are clarity and robustness fixes. L1 and L6 are worth fixing first if time allows.)
