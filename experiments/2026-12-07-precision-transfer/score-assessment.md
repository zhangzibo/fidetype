# Score private assessment decisions

Use `score_assessment.py` after candidate generation and guard evaluation have been frozen. It joins one arm's recorded outputs to references by opaque item ID. The result is the private scored file accepted by [the curator command](run-counterbalanced.md).

## Inputs

- **Assignment.** Use the curator's original [ordered assignment](selector-inputs.md). The adapter validates the rosters and consumes items in X, Y, untouched order, then in the supplied block and item order.
- **Frozen guard export.** Supply UTF-8 JSON Lines. The first line is an object with `registration`, `arm` and `assessments` in the curator's scored-arm format. Each role has its eight actual scoring-setting digests (including `selection`) and its ordered blocks. Each block has exactly `block`, `artifact` and `threshold`. Use the threshold recorded at assessment time, or null for an unaccepted session. Obtain the identities from the frozen scoring run. The curator checks them against registration and selection.
- **Guard rows.** After the manifest, supply one object per assigned item with exactly `id`, `words`, `score`, `gate` and `alarm_clear`. Use cg2's full ordered guard-view word list, including the tail even when the policy committed only the first word. Use its first-prefix score, with null for an absent or nonfinite score (including a word mismatch). Supply the recorded combined text/risk gate and pre-decision alarm-clear flag as booleans. Include every assigned row.
- **Independent references.** In a private directory, each needed reference is a UTF-8 JSON file named `<item-digest>.json` containing `id` and `truth`. Both the filename and the embedded ID must match the assigned item. Use the actual reference string. An explicitly recorded null truth takes cg2's incorrect branch. A missing file or field on an eligible item fails the export.

## Loss and exclusions

[cg2's guard view and first-word loss](../2026-12-04-commit-guard-v2/cg2.py) use the SDK's [prefix_right](../../src/fidetype/trust/commit_score.py) and the [E2 whitespace normalizer](../2026-11-23-e2-self-teaching-t15/e2.py). A multiword prediction is right when its first word matches the reference's first word. A single-word prediction claims the complete sentence, so a longer reference starting with that word is wrong. Case and punctuation are significant.

A failed gate or null score preserves the row with null loss and requires no reference lookup. All other rows receive a Boolean loss, including rows below the fixed cutoff, in uncertified sessions or during alarms. The curator applies those later policy stages.

## Command

From the experiment directory, using the repository CPU environment:

```sh
python -I -B score_assessment.py --assignment assignment.json --frozen frozen-a.jsonl --references private-references
```

Exit 0 writes one JSON object to stdout. Capture it privately as the corresponding scored-arm input. It contains item IDs and guard flags. It is unsuitable for publication. The adapter reads one guard row and one eligible reference at a time and retains the text-free decisions until validation finishes. A rejected input exits 1 with empty stdout and a fixed diagnostic. The curator remains responsible for authenticating the frozen export and reference source.
