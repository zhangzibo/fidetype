# Candidate evidence cold review, 2026-12-12

**Verdict: changes requested.** A filesystem failure exposes private identifiers in the caller-visible error.

| Reviewed file | Git blob |
|---|---|
| `candidate_evidence.py` | `bcb2278b03b8c279fdd2b082dc11833bc3abd187` |
| `test_candidate_evidence.py` | `0642db0614362e3fde37c33d4bba64c6feb690e6` |
| `candidate-evidence.md` | `fb97cd9db59d6d87e5f5dc20a97aa896d7cdad32` |

**Blocking finding.** The record open at `candidate_evidence.py:73` sits outside the handler that sanitizes reader failures. On Windows, a valid generated packet under an existing private directory with a long name raised an `OSError`. Its message contained the private parent name, item digest and candidate digest. Staging cleaned up and the destination remained absent. The same error interrupted two focused tests with a longer temporary base. Cover staging, record writes, cleanup and publication with a fixed filesystem diagnostic that suppresses the underlying path in a formatted traceback. A generated write-failure regression should verify that diagnostic and cleanup independently of host path limits.

**Metric and selector checks.** All 12 focused tests passed with a short, fresh temporary base on masked, single-thread CPU. An independent comparison against the original trainer's `greedy` and `edit` functions matched edits and reference-phone counts in 200 generated cases with variable output lengths, ties and empty references. The original word-route evaluator compares the first hypothesis literally and uses an empty string for an empty n-best. The generated round trip read only each assigned arm's item/candidate pairs, wrote only the two digests and counts or exactness, and selected the expected distinct artifacts. Wrong roster hashes and substituted item or candidate identities were rejected. These checks bind a record to the requested keys. Authenticating source contents remains the reader's responsibility.

## Recheck, 2026-12-12

**PASS.** The filesystem diagnostic finding is resolved on the following Git blobs.

| File | Git blob |
|---|---|
| `candidate_evidence.py` | `0ce305ba2dd690e097b8ab26297b238f090f3f1d` |
| `test_candidate_evidence.py` | `df7a18e4c95d385ea22c8963598058e13c30ebce` |
| `candidate-evidence.md` | `fb97cd9db59d6d87e5f5dc20a97aa896d7cdad32` |

All 13 generated tests passed under a short TEMP path on masked, single-thread CPU. They covered the second-record write failure, arm isolation, digest binding and selector round trip.

Independent probes triggered errors during staging, record open, publication by rename, and cleanup after publication. Each returned the fixed filesystem diagnostic with an empty exception chain. Formatted tracebacks omitted the private TEMP path, item and candidate digests, and injected error detail. Failures before publication left the parent empty. A cleanup error after successful rename returned the same diagnostic with the complete two-record destination already published.
