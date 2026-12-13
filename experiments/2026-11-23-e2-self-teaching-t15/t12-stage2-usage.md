# T12 stage-2 wrapper

The dry run builds a generated 24-day roster in memory. It reports session membership, the original 20-run plan order and the A/B/C item counts on S8-S23. It prints to stdout. Dates and counts are fixtures. It produces no model, WER, safety estimate or result file.

From the experiment directory, use the repository CPU interpreter in isolated mode with bytecode writes disabled and the three CPU environment variables from AGENTS.md. Pass the script name and the required option:

    t12_stage2_wrapper.py --dry-run

For the batch, select test_t12_stage2_wrapper.py with pytest. The tests exercise the frozen loader on seven temporary generated archives and stub main at the optimizer boundary. They also check the CLI, the five primary days, exclusion of S7 from base training and source drift.

## Trainer boundary

The [registration](plan.md) at 29c1dc9 pins the historical source tree. The wrapper checks Git blob identities for the E2 plan, T12 pilot plan, v2 preregistration, v2 config and trainer. The trainer blob is 6d3251706142ede343786943fcb7c73483ec33dc and its adjacent config is 410629bdb6bfff712bf76775a113a758f7e6c982. A later maintenance commit (9b14b727) changed checkpoint writes in the checkout. The adapter loads the registered source bytes and checks the adjacent config before import. The local Git object database must contain the registration commit.

The fit_base adapter expects a complete chronological roster and a separately admitted immutable view containing exactly its first seven v2 session archives. It sets the frozen module's DERIVED and RUN in a dedicated interpreter and calls its original zero-argument main with no overrides. The original load_parts(("train", "val")) discovers the seven session stems in date order and filters known, nonempty, frame-compatible phoneme labels. The v2 model constructs one day layer per base session. The adapter accepts a fresh base-fit destination under an external e2-t12 folder. Input staging, restart management, the S7 tuning pipeline and measured replay require separate registration and integration.

See the [unregistered amendment draft](t12-stage2-amendment-draft.md) for remaining decisions and prerequisites. The only command-line mode is the generated roster check.
