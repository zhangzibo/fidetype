# Independent P5-60 replay review

**PASS.** Reviewed the launcher (`d7118052268b`), aggregate JSON (`8a4063de66c7`) and final results text (`7e594c776c14`) against registration `867b9e2538e6f668c2a393802ef8309d5625a714`.

- Verified the registered M4-13 bank digest against the earlier stage-2 receipt and regenerated it from the 701 templates. The default packaged guard and its matched ungated control shared config `tcfg-1016759f08a3f9a1`. Only the shipped arm enabled the coherence gate at 0.1869751254594959. Both used the same verified local word decoder. The historical A0 card used a different config and contributed no control counts.
- Reproduced the software digest and independently recounted all 900 checkpoint ordinals in read-only mode. Rest and other movement each had 300 offers suppressed. Other modality had 287 offers retained, 12 suppressed and one commit retained. Independently recomputed all 12 rate estimates and two-sided exact intervals, plus both one-sided commit bounds for each of the six arm-by-kind comparisons. The aggregate and results table agree.
- Freshly evaluated nine segment pairs covering all five observed kind-by-transition combinations, including the sole commit. Actions matched the checkpoint. The retained candidates, text and commit extent matched across arms in these checks. The remaining decisions were checked from their registered action records. All four registered CPU tests passed using the pinned package, including invalid-pair rejection and interrupted checkpoint recovery.

The registered commit criterion passed on each synthetic kind. Offer suppression is descriptive. The experiment measures one guard on this bank and supplies no real-activity interruption rate.
