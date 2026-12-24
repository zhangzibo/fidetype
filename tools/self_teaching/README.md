# P19-08 independent training-label reproduction

Prospective procedure only. The [registered study](../../experiments/2026-12-10-self-teaching-harm/preregistration.md)
used archived frozen top-1s. Its H2 refusal failure stands. The [v2 draft](../../experiments/2026-12-10-self-teaching-harm/preregistration-v2-draft.md)
is unregistered. At f0a8dab5 all 21 expected selected inputs were nonempty by
file metadata alone (nine M4, seven F exports, five resources). Public
first-word counts cannot identify the ordered training strings. Changing a
suffix can preserve every first-word outcome. No independent historical
label digest was established.

## After independent review and authorization

1. Follow the [source attestation](../../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-source-attestation.md).
   Freeze the selected 21-file manifest separately. Rebuild M4 from the verified
   upstream archive in a fresh location. Keep the extraction, code, lexicon and
   environment receipt. Require the existing M4 comparison to pass. Freeze an
   independent JSON map of the nine rebuilt basenames to lowercase SHA-256
   digests and retain its digest separately. A copy of the selected inputs
   cannot establish independent origin.
2. Freeze the reviewed producer, Python, CPU PyTorch, NumPy and the existing
   static_policy_v2.manifest_sha256() route pin before decoding. Use one CPU
   thread and both GPU masks. The full model and LM require a separately
   budgeted environment. No real inference was attempted under the small
   test budget. In a private Python process with this directory on the import
   path, supply local Path objects and the two retained digest strings.

   ~~~python
   from reproduce import reproduce
   independent_pin = reproduce(rebuilt_m4, rebuild_manifest, rebuild_pin,
                               resource_root, route_pin, new_private_directory)
   ~~~

   The resource root uses the five original base, guard and language resource
   locations. No selected replay log is read. Use an empty private workspace
   outside both input trees and the repository. Keep exceptions private.
3. Retain the returned pin separately. Pass the new directory, its manifest.json
   and that pin as the independent side of the [ordered comparison](../../experiments/2026-12-10-self-teaching-harm/compare-top1-v2.md).
   Require all seven sessions, 1,327 roster rows, 400 training strings and zero
   text, phone or eligibility differences including all 2,000 permuted cases.
   Stop on any discrepancy. Preserve mismatches without picking alternate
   sources or rerunning to select agreement.

The [frozen arm](../../experiments/2026-12-04-commit-guard-v2/plan.md) carries
the S7 day layer forward unchanged. The producer uses the E2 stream order,
phase-C-only log_probs and original collate (16 slots, 100-bin padding).
Nontraining C slots retain lengths with zero signals. Phase B contributes
only roster and geometry. Only training signals reach the model. Empty
targets keep references out of inference. The full prefix_out top-1 is
taken before any commit threshold. Only required check and evaluation
references accompany the private projection. File byte matches are not
expected. CPU numerical differences are possible. Agreement could establish
reproduced values only. Historical byte identity requires an authenticated
archive. Policy choice, registration and actual harm measurement remain open.
