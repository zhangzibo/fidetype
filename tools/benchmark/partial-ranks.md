# Future coverage ranks · dormant adapter

[Proposal 5](https://github.com/zhangzibo/fidetype/issues/5) is pending.
This tool has no live caller, publication command or date switch. Expiry
of the discussion period alone does not adopt it.

## Private integration after adoption

1. Resolve objections and record the decision and exact cutover inventory.
   Freeze the prior [leaderboard](../../src/fidetype/benchmark/leaderboard.py)
   `build_rows` snapshot once. Preserve its scores, labels, order and ranks.
   Never classify by a submitter date or rebuild that snapshot with new cards.
2. In the trusted [scorer](../../src/fidetype/benchmark/scorecard.py), use
   `truth_keys` and the final `ids` actually scored, including offers,
   withholds and prompt indices. Bind the **final JSON-ready card** after
   any approved publication metadata is added. Supply the approved scoring
   rule revision and a separate eligibility decision. No submission folder,
   card field or matching count can provide the independent proof.
3. Pass the frozen snapshot and all future cards to the adapter. Use
   `tables` for each track across HTML, Markdown and track pages. Give
   unmatched entries a labelled unranked section. Display `n_covered` /
   `n_scored_units` for both coverage types. Keep missing legacy counts
   unknown. Update the guide and JSON consumers together, then test every
   renderer before enabling the switch.

```python
from tools.benchmark import partial_ranks as proposed

index = proposed.ScorerIndex()
# Repeat only for independently verified scoring records.
index.record(final_card, universe=truth_keys, scored=ids,
             rules=approved_revision, eligible=reviewed_eligibility)
board = proposed.build_rows(frozen_rows, future_cards, index)
groups = proposed.tables(board[track])
summary = proposed.public_ranks(board)
```

Only `summary` is the aggregate preview. Positions refer to the combined
row list within a track. Group numbers are local to this build. Never
export the private index, keys, set hashes or raw working rows. The
in-memory index retains digests and policy metadata. It cannot authenticate
its caller. Secure storage and an authenticated scorer-to-board handoff
remain prerequisites for adoption. Missing evidence leaves a row unranked.

## Behavior to review

Full and partial entries form separate future groups. Each needs at least
two eligible, distinct entries with matching track, split, target, scoring
settings, universe and exact unit set. No intersection rescoring. The
[offline preview](preview_rules.py) tie convention gives descending eWPM
ranks 1, 1, 3. Prior ranks keep their original tie convention. The adapter
conservatively requires a scored card, passing controls, finite eWPM and
clear or declared-none overlap evidence. It grants no new overlap exception.

Run the generated migration and scorer tests under the CPU masks in
[AGENTS.md](../../AGENTS.md):

```powershell
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/benchmark/test_partial_ranks.py
```
