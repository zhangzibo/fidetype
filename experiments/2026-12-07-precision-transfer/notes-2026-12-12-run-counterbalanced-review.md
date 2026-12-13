# Counterbalanced runner cold review, 2026-12-12

**Verdict: changes requested.** Two generated CLI probes reproduced problems with procedure validation and diagnostic privacy.

| Reviewed file | Git blob |
|---|---|
| `run_counterbalanced.py` | `1acdf38c661ad6c6291f0b79a8f50cb166da6424` |
| `test_run_counterbalanced.py` | `a2302fd4d0d7283e49d8c5ea8db7facafdf5ecf9` |
| `run-counterbalanced.md` | `1d7cca55a6a84a664dd173611438e13e5026d199` |

1. **A substituted procedure can produce a pending-selection verdict.** With a valid arm B exact-match tie, the CLI correctly exited 2. Changing only the library's training digest while retaining the registered procedure returned the same exit 2 and identical pending-selection message. Both runs had empty stdout. In `run()`, `fit_pair` reads candidate evidence and can raise `PendingSelection` before the returned selectors' procedure is compared to registration. The second run therefore reports a tie for a procedure the curator never registered. Verify the selector's procedure fingerprint against registration before reading candidate evidence, using the same fingerprint definition as the fitter. Test both a legitimate tie and the substituted-library case, which should exit 1.
2. **CLI argument errors can print private input paths.** Appending an unknown option and a generated private path to an otherwise complete invocation made `parse_args()` echo the path to stderr and exit 2. This also shares the documented pending-selection status. Use a fixed argument-error diagnostic and an exit status distinguishable from a verified tie. Check both output streams with a generated private marker.

**Affected behavior checked.** All 13 focused subprocess tests passed on masked, single-thread CPU in a fresh short TEMP directory. The success case matched the underlying producer and analyzer. The suite rejected swapped packets, changed assignment, mismatched scored settings or artifact, reversed item order, and missing decisions or candidate evidence. An independent generated case kept the same two candidates eligible in each role and changed one error in opposite directions on X and Y. Both oriented common-candidate contrasts and their balanced mean were +0.5, matching the hand calculation. These checks verify the descriptive arithmetic. Authentication of the supplied registration and scoring records remains a curator responsibility.

## Recheck, 2026-12-12

**PASS.** Both findings are resolved on these Git blobs.

| Reviewed file | Git blob |
|---|---|
| `run_counterbalanced.py` | `a9adb78cbe44e3b9fab8ff5dd87f5800b7bc4e12` |
| `test_run_counterbalanced.py` | `4fe35c5df5e0ee6fb32cd1381cb320b82555be54` |
| `run-counterbalanced.md` | `c3ff352321dbadb287cc65f184cecb701256a912` |

All 16 focused synthetic tests passed on masked, single-thread CPU. The pre-fit procedure fingerprint matches the fitter's definition. An independent generated arm A tie exited 2. Substituting a final-epoch artifact in that same library exited 1 with empty stdout and the fixed evidence diagnostic. Instrumented file opens showed the runner read only the settings, assignment, two packets and library before rejecting it. The valid untied case still returned the expected aggregate.

A missing option value, an unknown option with an attached private marker, an extra positional marker and an abbreviated option each exited 1 with empty stdout and exactly `Invalid command arguments.` on stderr. The revised guide states the verified exit behavior.
