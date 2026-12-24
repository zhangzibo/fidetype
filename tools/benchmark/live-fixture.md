# Repeat the live benchmark check

1. From current `main`, create a fresh branch in this repository named
   `checks/kt-scoring-YYYYMMDD-N`, for example `checks/kt-scoring-20261223-1`.
   Use a positive suffix of up to six digits without leading zeros.
   Add only `outputs.json` and `submission.json` under
   `benchmark/submissions/kt-semg/pipeline-check__abstain/`. Copy their
   exact bytes from PR 3 head `22ca68f0cf7b7fb81c5f8242ebc6699f22d02e9a`.
   Keep the public output URLs and digests unchanged.
2. Open a non-draft PR to `main`. Leave the branch unchanged. After reviewing
   the diff and successful validation, a maintainer adds **benchmark: score**
   once. Let the normal workflows score, report and remove the label.
3. Before closing the PR, run **Actions → benchmark-fixture-check → Run
   workflow** on **main**. Enter the PR number, the validation run ID from
   the score job's download step (`run-id`), and the scoring run ID from the
   bot comment. The initial validation or the label-triggered one can supply
   the artifact. A later green workflow may have skipped reporting.
   If the report is missing, dispatch with the expected IDs from Actions so
   the check fails visibly. Use `0` for an absent run. Check before the
   seven-day artifacts expire. Use a fresh PR for a new test.

The check reads public evidence with the job's read-only token. It never
approves, fetches truth or executes PR code. It expects 172 withheld units,
zero commits, two failed signal controls and a passing null-commit check.
It verifies the scorer version at checkout, the expected output of the
private steps, and delivery of the leak-checked card and comment. The
[scorer](../../src/fidetype/benchmark/pr.py) withholds the card on a leak.
The receipt cannot independently compare private truth or distinguish the
configured credential types. Review the pins if workflow code, the scorer
or log formatting changes.
