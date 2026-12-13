# Weaker-noise replay cold review, 2026-12-12

**Verdict: one fix required for multi-system replay.** The noise arithmetic and historical guard call passed the independent comparisons.

## Finding

At `replay_v2.py:47`, an exception from one guard closes the shared iterator. The plan's admission rule stops the affected system and calls for reporting its reason. With four generated trials and two guards, a missing-input exception from the second guard on its first call left the healthy guard with one of its twelve expected records. Running the healthy guard alone produced all twelve. A caller that supplied one-shot iterators cannot recover by continuing the iterator.

Keep failures attributable to individual guards and let the other guards finish on the same noise draws. Report the failed system and exclude its partial rows from scoring. A shared loader or matrix failure still affects the decoder input as a whole. Add a regression with a failure partway through replay that compares every surviving guard's records with its standalone run.

## Verification

- Reviewed `replay_v2.py` blob `5a3ae9a27678237c34932f98a435058e528783de` and `test_replay_v2.py` blob `1f4e361a1714d7ab106c6b7b75fc464dc2b75bb8` against plan blob `67bdb070594e4fa72cc08b0d3270f0f8266181ec` at `1bd42fa6`.
- All 13 focused cases passed with a temporary copy of the working SDK. Across four unequal-length generated matrices, including a masked token, all 24 inputs received by two mutating guards matched the real input or the pinned `01ff0ff` mixture byte for byte, including dtype.
- The same 13 cases passed with the historical SDK at `ce15bfa`. I saved a synthetic guard and loaded two instances with the same generated decoder. The proposed replay and historical `run_signal_checks` produced identical record fields at all twelve trial/track keys. Both used the historical ordinary-guard call with `utterance_id="p15-07"`.
- The probes exercised the replay producer in temporary CPU source copies. They used generated signals and decisions. Historical data, cards, private caches and the admission integration were outside this review.

## Isolation recheck, 2026-12-12

**PASS.** Reviewed `replay_v2.py` at `43f0a9ab5f27b7dcd48f4ae953cd5269f0b78bce` and `test_replay_v2.py` at `643113f1ccda85ad68cc1f76269ccc4b45728872`. All 18 synthetic CPU cases passed in a temporary source copy. After a fifth-call guard failure, both surviving guards received byte-identical inputs and produced the same records as in standalone replay. Shared input failures still aborted the result.

An independent four-trial probe used one-shot inputs and two failing guards. One raised on its first call and the other returned an invalid decision on its twelfth. The collector discarded both guards' rows, reported each trial, track and fixed reason, and returned all 12 standalone records for the surviving guard. The isolation finding is closed.
