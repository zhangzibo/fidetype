# P19-11 T15 control: why it stopped with C-X at S31 (seed 2)

Date: 2026-12-13. Diagnosis only. No repo file changed, nothing staged, the control was not rerun. All work ran on the CPU with one thread. Scratch files are in `C:\Users\zhang\AppData\Local\Temp\claude\adc13548a8e006f9\e302da03-a5c8-4516-ad74-22c8d774436b\scratchpad\p1911\`.

## Verdict

- **Root cause:** hypothesis (c). One item flips between two discrete n-best states when the numbers change very slightly. The S31 phase-C item at index 42 (n_bins 1030) gives s_1 = 0.6134 on the CPU and 0.5501 in the HX0 GPU log. Every other S31 item matches to 1e-5 or better.
- **Classification:** the reproduction check in the pre-registration is **mis-specified**. It is not a runner bug. The decoder is not "really" non-reproducible: on 1,202 of 1,203 items (S27-S31) the CPU matches the GPU to 1.07e-6. The decoder does have knife-edge items, and the frozen check gives a top-1 budget of 1 % but no budget for an s_1 jump.
- **Effect on results:** none. Both scores (0.613 and 0.550) are far below the 0.90 floor, so the item is offer-only in both runs.

## Evidence

| Test | Result |
|---|---|
| (a) HX0 decoder version per session | HX0-U1-s2 `result.json`: `final_live` FB-U1-s2-S25-c, `n_accepted_updates` 0, `n_forced` 18, `a3_rollbacks` 0, no `a3_version` in any session. The S31 log rows show `shown` = `champion_version` = FB-U1-s2-S25-c in phases A, B and C. The cg2 `run.log` shows one continuous run (06:36-06:42 on 2026-12-06), with `live FB-U1-s2-S25-c` in every session. `ckpt-036` live_guard = start_guard (d4bca0a5...). **Excluded.** |
| (b) Day-layer path | cg2 HX0 uses `E.with_day(fv, fv.last_sess, d)` with fv = the branch live version (last_sess 26). The runner uses `with_day(live, day_source(31, 26) = 26, 31)`. They are the same. My CPU decode with this path gives the same greedy phoneme edit count (`ph_ed`) as the log on 294 of 294 S31 items. **Excluded.** |
| (d) Item set and order | The S31 item ids and order equal the HX0 log (294 items: 24 A, 45 B, 225 C). No duplicate ids. **Excluded.** |
| (c) Numeric drift: distribution | Full S31 reproduction on the CPU: 294 items, 293 with \|Δs_1\| ≤ 1e-5, **1 item > 2e-3** (Δ 0.0633), none between. Top-1 equal on 293 of 294. The runner's checkpoint after S30 (state-00022.pkl, read only) holds 909 items, 909 top-1 equal, max \|Δs_1\| 1.07e-6. |
| The failing item | Phase C index 42 of S31 (overall row 111). CPU s_1 0.613402; log `mono[0]` 0.550127. The top-1 differs in word 3 of 7; the first word is the same. `risk` is equal (0.8333); `low_evidence_frac` (frame level) is equal; only the n-best parts of `risk_parts` differ. The HX0 n-best lacks the CPU ranks 0 and 2. Both come from phoneme hypothesis rank 12 of 20 (acoustic -31.138). The HX0 top-1 is CPU rank 1. |
| Code drift since HX0 ran? | 18 library files in `src/fidetype` changed after commit 2627f387 (the last commit before HX0 ran), including `lm/beam.py` and `lm/ngram.py`. I ran the item's view with the 2627f387 code tree (from `git archive` into scratch) and with HEAD. Both give s_1 0.6134016110100767 (bit-equal). **Excluded.** |
| Knife-edge test | The same item with the model weights scaled by (1 + 1e-6·N(0,1)) (max \|Δlp\| 2.8e-5): one of 3 draws gives **s_1 0.550127, the HX0 value**. With 1e-4: 2 of 2 draws give 0.5501. Decoding the item alone (no batch) gives Δlp 3.8e-6 and s_1 0.6134. Uncorrelated noise on the log-probs (up to 1e-2, 40 draws) never flips it. So a small *correlated* change, of the kind a GPU-vs-CPU GRU produces, moves the item between two discrete n-best states. |

Expected rate: about 1 flip per 1,200 items, so about 3 more flips per seed over the 3,433 S27-S44 items. Every such flip triggers C-X under the current check.

## Pre-registration clauses involved

- Section 6, check 3: "**Reproduction against HX0.** With the **frozen** start-guard score, the CPU decode of S27-S44 must reproduce the HX0 logs of the same seed: the same item ids in the same order; the top-1 text equal on ≥ 99% of items; max |Δ s_1| ≤ 2 × 10⁻³ over items with a finite logged s_1 (`mono[0]`). (The T12 analysis section 9 reproduced the logged T15 F scores with a maximum difference of 7 × 10⁻⁴, CPU against GPU.)"
- Section 6 header: "Checks (any failure = label C-X, no result)". Section 7: "C-X: any check of section 6 fails".
- Section 10, threat 6: "**CPU against GPU.** Small numeric differences can move items across a threshold. Check 3 bounds this; it does not remove it."
- Freeze rule (header): "After its commit this file does not change. A later change goes in a dated amendment file, committed before the control runs."
- Config `reproduction_choice` copies check 3 and adds: "a non-finite CPU s_1 there counts as infinite".

**The fault in the specification:** the check allows 1 % top-1 mismatches but applies the s_1 bound to every item. A top-1 flip nearly always comes from an n-best change, and an n-best change moves s_1 by much more than 2e-3. So the 1 % budget can never be used. The 7e-4 figure came from items without a flip. The runner follows the text exactly (`Repro.session` checks the s_1 bound before the budget). It is not a runner bug.

## Minimal fix (proposal, not applied)

1. **Check 3 text (amendment):** split items into two groups. An item is "reproduced" when its top-1 text and its offered list equal the HX0 log. For reproduced items, max |Δ s_1| ≤ 2e-3 stays the bound (a breach is still C-X). An item that is not reproduced is a "discrete flip". Flips count against the same 1 % budget as the top-1 rule (≤ 34 of 3,433 per seed). Over the budget = C-X. Report the flip count, each flip's |Δ s_1|, and the number of flips where either score is ≥ 0.90 (descriptive).
2. **Runner:** in `Repro.session` (t15_control.py, about lines 323-333): compute the s_1 bound only when `v["top1"] == r["top1"] and v["offered"] == r["offered"]`. Otherwise count a flip. Replace the top-1 budget test with "flips ≤ allowed_mismatch()". Add `flips` and the flip Δ list to `result()`. Add the config key (for example `repro.flip_rule`) and pin the amendment's SHA-256 in the config, as for the pre-registration. Add tests: one flip with a large Δ passes; a large Δ on a reproduced item fails; 35 flips fail.
3. **Rerun:** the faulted output folder keeps its FAULT marker and its record. Start the rerun in a new folder (for example `<bci-data>/derived/p19-11-t15-control-r2/`). The S9-S26 prior labels and S27-S30 can come from the checkpoint only if the reviewer accepts the new config hash; a clean restart costs about 3 CPU h more.

## Does it need an owner-visible amendment?

**Yes.** Check 3 is a frozen pass/fail check that produces C-X. The file says a change "goes in a dated amendment file, committed before the control runs". The control has already run up to S31. So the amendment must say what was seen before it was written: S27-S30 gate state and commit counts (gate open, uncertified, 0 commits each in `run.log`), the C-X fault, and this diagnosis. No seed result, guard count after S30, or control label was computed. The fix only widens the check to the budget it already gives top-1 text. It changes no rule, threshold, floor, or label. Record it as a D-item in the decision queue for the owner to see. The orchestrator can accept it (the section-12 rule: "the orchestrator's or the owner's acceptance").

**Where it can live:** `score.py` line 57 refuses any `*amend*.md` anywhere under `experiments/2026-12-11-multi-person-decoder/` (`HERE.rglob`, so `results/` too). Do not use a different file name in that folder to get past this check: that check exists to force a scorer review. Put the amendment in a new folder outside that tree, for example `experiments/2026-12-13-p19-11-t15-control-repro-amendment/amendment-1.md` with a `.sha256` sidecar. Link it from the pre-registration's config (`repro` key, SHA-256 pin), from `results/t15-control-runbook.md` and from the decision queue. A code review of the runner change is still needed before the rerun.
