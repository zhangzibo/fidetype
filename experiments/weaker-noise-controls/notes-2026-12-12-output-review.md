# Draft output writer cold review, 2026-12-12

**Verdict: changes required.** Reviewed `output_v2.py` at `fa89f5960f90`, `test_output_v2.py` at `fc4b8f38c8b2`, and `output-v2.md` at `67eed14e0e0f` against the [versioned output protocol](plan.md#versioned-outputs-and-compatibility).

1. **Windows destination alias.** `_destination` checks the supplied path components for the reserved directory name. In TEMP, `signal-v0.2.` and `signal-v0.2` referred to the same ordinary directory. Passing the former as the parent of a fresh draft made the writer create the complete bundle beneath the latter. This required neither a link nor a concurrent change. Check the resolved existing parent and its ancestors for the reserved name, retain the direct-directory checks, and exercise the alias through `write_draft`. Rejection should leave the reserved directory empty.
2. **Impossible conservative fluency accepted.** A generated study produced four unsupported commits at 0.05, all fluent in conservative mode. I changed just those four fluency bits to zero and the corresponding card count to zero. The writer accepted both documents and issued a completion manifest. Recomputing the card detects an inconsistent count but cannot detect a mutually consistent violation of the fluency rule. Before writing, require every unsupported commit on each new level to have fluent bit 1 in conservative mode. Keep the table-mode flags independent.
3. **Private path in a historical-evidence error.** After generating a valid report, I removed the synthetic checkout copy of the historical summary. The writer created no destination, but propagated a `FileNotFoundError` carrying the complete private checkout filename. Handle historical read errors at the validation boundary and return a fixed diagnostic without a path-bearing exception chain. Cover the missing-file case separately from a malformed report.

## Verification and limits

All 15 supplied tests passed on masked CPU. Four independent TEMP probes reproduced the three findings and confirmed manifest-last behavior. An injected write failure on the second artifact left one draft file and no completion manifest. Existing-destination refusal, per-system failure slots, historical blob checks and rejection of extra identifying fields passed in the supplied suite.

The extended digest is checked for agreement across successful systems. Independent verification of that digest or of new decision bits requires replay. For an all-failure report the set name comes solely from the caller, so the manifest cannot independently distinguish T12 from M4-12 by roster. This review covers draft serialization only. All probes used generated inputs, copied source and disposable directories. No measured results were read or written.


## Recheck, 2026-12-12

**PASS for all three findings.** Verified writer `79bb36672111`, tests `ac4f99325101` and documentation `86992a91f253`. All 18 supplied tests and four independent probes passed on masked CPU using generated fixtures in TEMP.

- The original Windows trailing-dot alias and a mixed-case alias with an intervening subdirectory both resolved to the reserved directory. The writer rejected both before creating a draft.
- Consistently falsified conservative flags and card counts were rejected at both new levels, including a single changed bit at 0.10. A valid draft with different conservative and table-mode flags was accepted.
- Removing either the generated historical summary or a generated source card produced the fixed validation error with no cause, context or destination directory. An interrupted artifact write still left the completion manifest absent.

This verdict covers draft serialization. Measured replay and card issuance remain separate.
