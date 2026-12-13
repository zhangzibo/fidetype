# Connect the observed decision loop to the curator

`measured_caller.measure` is an in-process integration for a host that already has an admitted selector pair and an authorized sequential replay. Use the existing [curator command](run-counterbalanced.md) directly when both scored-arm files already exist.

## Bind the inputs

- Pass the curator's existing path arguments (`settings`, `assignment`, `library`, both packets and both evidence directories) in an argparse namespace. Supply the pair returned by the reviewed `fit_pair` and the two frozen [scoring manifests](score-assessment.md) without decision rows. Obtain settings, accepted thresholds and artifact identities from the scoring run.
- Key `LoadedGuard` records by `(arm, role, block)`. At load time bind the authenticated fitted artifact digest, actual decoder version, guard configuration ID and the updater that owns the active guard and loop. Arms require separate loop state. The host provides session transitions and guard loading.
- Before consuming the stream, the caller retains the loop object for each binding. Each item must arrive with that same loop, including when two loops have identical versions, thresholds and guard configuration IDs.
- Yield `Observation(arm, role, block, item, decoded)` in the host's observed sequence. The source item carries its opaque assignment ID. Construct `DecodedItem(id, artifact, version, logits)` at the decoder output boundary using that output's source ID and loaded decoder identity. Do not copy expected identities from the assignment onto anonymous logits. The integration checks the two IDs against each other and the next assigned item in that arm and role. It preserves cross-role and cross-arm interleaving as supplied.

```python
from measured_caller import measure

report = measure(
    curator_args, selectors, manifests, loaded_guards, observed_items,
    prefix_view=lambda guard, logits: prefix_out(guard, tap, logits, k),
    feedback=observed_feedback, references=private_reference_dir,
    private_dir=private_scratch_parent,
)
```

Supply the host's frozen prefix routine with the original tap and candidate limit. The integration snapshots both alarm flags and calls the active loop's `decide` once on that view. It verifies the returned decision's version, score and commit flag against the capture and accepted threshold before requesting feedback.

`observed_feedback(event, view, decision)` handles the host's existing offer feedback. For every live commit it must return the observed binary loss, 0 for correct or 1 for wrong, even when the ACI monitor ticket withholds. A missing or invalid commit loss stops the call before the loop observes that item. For a live noncommit, the loop receives `None`. The integration calls `loop.observe` once for each accepted item before requesting the next observation. The host must omit its own calls to `decide` and `observe` for these items.

Both arms finish before the assessment scorer opens independent references. Detached prediction words stay in private process memory until that join. Only the scorer's text-free arm files enter the temporary directory. The existing curator reads those files and returns its aggregate report. The directory is removed on exit. The adapter does not log inputs or persist predictions, references, or feedback.

A rejected call yields no report. Earlier observations may already have advanced the host's loop. Resume only from a verified host checkpoint with matching history. The caller remains responsible for independent source identities, extent and order of exposure, and the association of each loaded object with its recorded digest. A pending selector tie, admission, paired fits and eligibility remain governed by the existing design. Generated integration checks supply no measured evidence.
