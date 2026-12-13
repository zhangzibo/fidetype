# Preparing a counterbalanced comparison

Assign block identifiers separately from private item identifiers. Before export, the producer checks every aggregate identifier against all item IDs across roles and blocks. Any exact match rejects the complete export.

`produce_counterbalanced.py` reads one UTF-8 JSON export and writes the [comparison input](design.md#counterbalanced-validation-exposure) as JSON on standard output. The generated fixture in [the tests](test_produce_counterbalanced.py) exercises the producer and then passes its output bytes to `compare.py`.

| Input | Contents |
|---|---|
| `registration` | Digest of the registered design. All identity fields use lowercase 64-digit SHA-256 hex strings. |
| `selectors.a`, `selectors.b` | Recorded `procedure` and chosen `artifact` digests, plus `visible_ids` from the selection record. This is one ordered list of item IDs per visible block, in block order. A saw X and B saw Y. |
| `assessments.x`, `assessments.y`, `assessments.untouched` | Each contains the two arms' recorded `settings` as specified in the design, plus ordered `blocks`. The selection setting binds the compact selector manifest described below. |
| Block | `block` is the matched-block digest shared across the three roles. `ids` is the complete ordered roster from the assignment record. Arms `a` and `b` each carry their recorded `artifact`, accepted session `threshold` (null for an unaccepted session), and ordered `decisions`. |
| Decision | `id` is the stable opaque source item ID. `score` is the frozen score, with null for a missing or nonfinite value. `gate` is the combined text/risk gate. `wrong` is the recorded Boolean first-word loss under the registered definition. It may be null for an excluded item. `alarm_clear` is the Boolean pre-decision alarm state. |

Hash each ordered ID list as compact UTF-8 JSON. Replace `visible_ids` with `visible_rosters` containing those list digests, keep `procedure` and `artifact`, then hash this manifest with sorted keys and compact separators. These digests bind order. Use a single item identity namespace across roles, blocks and fits so that a repeated recording keeps its ID.

The producer checks that both decision streams match the assigned roster item for item. It checks exposure against the assignment, counts each paired transition at .99, and validates the aggregate with the reviewed analyzer before writing it. Keep item lists and decision streams private. Source verification must establish that the IDs represent the recorded items, that the manifests describe actual exposure and settings, and that the upstream loss flags implement the registered loss. Generated checks establish software behavior only.
