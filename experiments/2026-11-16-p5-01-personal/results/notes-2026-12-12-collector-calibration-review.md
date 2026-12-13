# Collector correction route cold review

**Changes requested before wiring.** Reviewed [calibration.py](../../../src/fidetype/collector/calibration.py) at `00370b46d9247f22b4829b7d0cc9e2fbdfb480cc` and [its tests](../../../tests/test_collector_calibration.py) at `c584f14d997546355aceb5866ed054edbe70ef05`. All four focused synthetic CPU tests passed.

1. **A delayed correction can label another input after restart.** I closed a route, opened a fresh controller for the same subject, session name and guard, and produced a different decision with the same action, sequence and utterance. The old record carried its original input reference, which differed from the new decision's reference. The new route accepted it and added one label. The weak reference at lines 100–105 checks the current cache entry, but the incoming record has no checked link to that controller generation. Bind feedback to a fresh authenticated session generation or a unique decision token, validate the recorded input reference where available, and test this restart case.
2. **Eviction can produce a false label receipt and a drift update.** With the real personal controller's buffer set to one, two decisions evicted the first pending input while its collector result remained available. Applying that first correction at lines 107–110 returned `labelled`, stored zero labels and advanced the risk monitor from zero observations to one. Make the personal feedback operation confirm it consumed the matching pending input before updating drift or evaluating a proposal. Cover mismatched buffer lifetimes in a regression.

Independent probes removed each required consent purpose separately, expired consent, and withdrew it after observation. All four cases ignored the correction and stored zero labels. The supplied gate test reached the real proposal path, rejected the candidate and preserved the guard config ID. This review exercised the standalone route with generated inputs.

## Restart and eviction recheck

**PASS on both findings.** Verified calibration.py at `935d3737b267abe92af7c3f018e75d05e0c01901` and test_collector_calibration.py at `2d5dfc50d7c99795db38777c8bd43d89e8d9025d`. All seven focused synthetic CPU tests passed.

Independent restarts reused the subject, session and decision coordinates with identical and different inputs. The earlier token was refused in both cases. Supplying the new token with the old input reference was also refused when the inputs differed. Eviction and replacement of the pending personal input at the same key both returned ignored before feedback or proposal evaluation. Labels and risk observations stayed at zero until a valid current correction incremented each once. This recheck covers the standalone route under its serialized-call contract.
