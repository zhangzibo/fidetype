> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Preprint 1: amendments to the frozen pre-registration

The pre-registration [prereg.md](prereg.md) was frozen on 2026-12-17 (commit `11777ba7`). Its text does not change. Each change after the freeze is listed here, with its date, before the affected run.

| ID | Date | Change | Reason | Effect on the analysis | Audit items read before? |
|---|---|---|---|---|---|
| A1 | 2026-12-17 | `harness/run_audit.ps1` line 28: `$Name:` becomes `${Name}:` | PowerShell cannot parse `$Name:` (it reads it as a drive name). The launcher did not start, so no step ran. | None. The line only writes the memory-pause message to the log. | No. The run stopped at parse time, before any step. |

After A1, `freeze.json` holds the new hash of `run_audit.ps1`. All other 81 hashes are the same as at the freeze. `prereg.md.sha256` is unchanged.
