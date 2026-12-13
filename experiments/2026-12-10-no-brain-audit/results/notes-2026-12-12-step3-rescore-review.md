# Independent review of the stored step-3 rescore, 2026-12-12

**PASS for the descriptive rescore.** Reviewed Git blobs `12b3d81f369ba20f350337f1e6a39a00a9ea92cf` ([scorer](../rescore_step3.py)) and `7ae5896fdb2f8139cbdeccfc71459f50a51cde78` ([report](../step3-rescore.md)).

I ran the scorer read-only on the saved test outputs. It matched 99 unique primary rows to 693 indexed audit rows across seven conditions, including one empty reference and two empty real outputs. It reproduced 16 commits and zero exact commits. A separate calculation matched all 21 published CER, WER and BLEU-1 values at four decimals. Removing a row, duplicating a row, or changing a reference in memory each stopped scoring.

Across 8,806 reference characters, I counted 3,574 real edits, 9,941 deranged-floor edits, 7,856 output-length-null edits and 7,027 Gaussian-input edits. The seed-0 random strings matched the 7,736 normalized real-output characters in length item by item. With the same 6,367-edit denominator, the two shares are 2,085/6,367 = 0.3275 and 2,914/6,367 = 0.4577. Their difference of 0.1302 is descriptive. Conditioning on observed output length prevents a causal attribution of that difference to the language model.

The original Gaussian-input headline still fails C3 (<0.25). The report discloses second use of the test split. The working files do not independently date the procedure relative to the first archive read. All review checks used saved outputs and emitted only aggregates or validation status.
