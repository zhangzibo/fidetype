---
title: Leaderboard identifiers and public labels
type: overview
tags: [benchmark, leaderboard, reproducibility]
sources: []
updated: 2026-12-15
---

# Leaderboard identifiers and public labels

## Decision on 2026-12-15

**Keep the existing machine identifiers.** [P8-19](../questions/roadmap-standard.md#p8-19-benchmark-leaderboard-identifiers-keep-internal-codes) needs no new naming scheme or alias table. The [open benchmark](../concepts/open-benchmark.md) already separates the identity of a result from the words a reader sees.

Use the leaderboard's top-level `decoder` and `policy` fields for labels. Keep internal codes out of headings, descriptions, tooltips, history subjects and search text. Use the [display-name map](../../src/fidetype/benchmark/display_names.json) for historical names. For example, the raw policy containing “learned confidence L” is displayed as “Sentence guard using confidence learned from beam, language-model and acoustic features, with a no-signal check”.

Keep exact card filenames, entry keys, fragment identifiers and rerun paths where someone must copy or resolve them. A code span alone does not justify an exception. Keep the full configuration ID in the machine recipe. The [renderer](../../src/fidetype/benchmark/leaderboard.py) points readers to that field.

## Why identity matters

| Dependency | Effect of a rename |
|---|---|
| [Scorer](../../src/fidetype/benchmark/scorecard.py) and [rescore comparison](../../src/fidetype/benchmark/hub/recipe.py) | The scorer takes an explicit entry ID or derives one from the track, decoder and policy. Rescore compares serialized cards including the ID and names. It omits the recipe and the temporary source filename. Changing only an ID can break equality with all scores unchanged. |
| [History](../../src/fidetype/benchmark/entry_history.py) and [track pages](../../benchmark/site/index.html) | History uses the card filename as its key. The filename stem determines the entry anchor. Renaming a file can break a saved link independently of the entry ID. |
| [Frozen configuration](../../src/fidetype/trust/frozen.py) | The configuration ID uses the first 16 hexadecimal digits of SHA-256 over the canonical payload. The recipe validator can compare it with a saved configuration or a recorded ID. A display name cannot replace that reference. |
| [Registered replay](../../src/fidetype/benchmark/hub/card_replay.py) and [timing evidence](../../src/fidetype/benchmark/leaderboard.py) | The published T15 always-commit replay checks both a specific entry ID and a recipe digest. Two EMG timing entries pin whole card files and evidence files. Those checks are specific to these artifacts. A label edit does not itself change a split, adapter or weights hash. |

## Local evidence

Checked the public artifacts at `33fbcbc9` with the wording checker in `597b1b1b`. The repository file is [benchmark/site/leaderboard.json](../../benchmark/site/leaderboard.json). The [site build](../../tools/site/build.js) copied it and [history.json](../../benchmark/site/history.json) byte for byte to the site's `benchmark/` directory.

- All 57 rows across 10 tracks matched the [source cards](../../benchmark/results/) on track, entry ID and complete recipe. All 57 IDs and filenames were unique. Every link resolved to one entry anchor. Eight IDs and seven filenames contained a task or model code, counting lowercase spellings.
- All 57 recipes declared `rescore` and passed structural checks. All recorded a split digest and adapter hash. 40 rows had a configuration ID (25 distinct), and 17 gave a reason for its absence. The T15 recipe SHA-256 matched `6862975dde9ba3e985c9112d2fcd8ef60ba705269b46071364a4137c4cfc76ee`. Both timing card and evidence pairs matched their pins after line-ending normalization.
- A case-insensitive scan found no matching internal codes or stale policy label in the display fields, 498 history subjects, prose and accessible labels on 13 benchmark HTML pages, or 91 benchmark search entries. Technical text still shows seven coded filenames, two short T15 entry IDs and literal command paths. Of 192 recipe steps, 189 matched verbatim on the board, track pages and Markdown. Three EMG build steps omit internal codes in explanatory parentheses. Their executable paths and arguments remain intact.
- The [wording check](../../tools/hygiene/wording.js) passed on 141 files. The local build checked 448 files with no broken local links. The [leaderboard wording tests](../../tests/test_leaderboard_public_wording.py), [site benchmark tests](../../tests/test_site_benchmark_page.py) and two synthetic [hub rerun and rendering tests](../../tests/test_hub_cli.py) passed (52 tests). No historical submission was rescored. No private inputs, weights or original training runs were verified.

## Device support labels, 2026-12-15

The [device support guide](../../docs/device-support.md) now uses descriptive labels for eight evidence links. All 65 Markdown targets and all other text stayed unchanged. The [site renderer](../../tools/site/md.js) and [search indexer](../../tools/site/search.js) were run in memory. The public datasets and decoder outputs sections each went from four visible experiment identifiers to zero. Only those two search entries changed. The wording check passed, but its case-sensitive rule alone misses lowercase identifiers.

The [adapter registry](../../src/fidetype/adapters/registry.py) now assigns each of the six reports a stable label by exact path. Other evidence links use the filename alone. The normal device page renderer regenerated the guide from the 36 entries in the [public catalogue](../../docs/adapters.json). This check skipped live adapter discovery. The [focused tests](../../tests/test_adapter_registry.py) check the generated page, repeated report links and the filename fallback.

The [pretrained results](../../docs/pretrained-results.md) retain exact model lookup keys. The checker's named NTS gap references and excluded design records do not grant an exception to leaderboard prose.
