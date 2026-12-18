# Maintainer guide

## Triage

Read [GOVERNANCE](GOVERNANCE.md) for who can decide a change. Direct
security reports to [SECURITY](SECURITY.md). Keep recordings, participant
text, credentials and local account details out of public reports.
Ask for a small generated example, the affected version and the expected
result. Link duplicate reports to the first reproducible case.

## Review a pull request

1. Check that the proposed behavior matches the issue. For a spec change,
   follow the [FEP process](CONTRIBUTING.md#8-spec-changes-feps) first.
   Record the proposal date and objections. A change to a Stable part
   requires an explicit vote.
2. Check the [DCO](CONTRIBUTING.md#9-developer-certificate-of-origin-dco)
   result for the current head. If a sign-off is missing, ask the author to
   verify their rights and supply a signed-off contribution. Never sign for
   another person. A trailer check cannot establish who owns the work.
3. For adapters, check units, clock mapping, channel order and dropped
   samples with generated data. Run the affected tests. Compare the adapter
   description with the implementation and example. Ask for evidence on
   the actual device before describing it as hardware-tested.
4. For a bug fix, verify that the regression test catches the old behavior.
   Record which checks passed locally and which passed on the hosted run.
   Inspect failed or skipped jobs before accepting the change.
5. Review the final file list for accidental data and generated files.
   Link the merged commit to the issue. Document remaining limitations
   and reopen the issue if the original case still fails.

## Hand off an adapter

Get the new reviewer's agreement and verify repository write access.
Add a more specific pattern after the general adapter rule in
[CODEOWNERS](.github/CODEOWNERS). Include tests and documentation in the
review plan. Check the next ready pull request for the expected review
request. Keep the repository owner as fallback for other adapters.
