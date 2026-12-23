# Amendment 2 — correct the header count and harmonize the reference

2026-12-22. The original and amended inputs both stopped before scoring. The header count in [amendment 1](amendment-1.md) was wrong. Counting the labels programmatically shows **67** names for the 67 columns. Both arrays lack P9. All four eye channels are present. The complete-case exclusion is unnecessary. Do not use either stopped run.

Use `--common-reference` as the sole replacement analysis. Retain all 13 listeners, 26 trials, 1,456 windows and the full 8,192 inversions. Require exactly one pair without P9 and 12 full pairs. Require the same ordered labels across all arrays after removing P9, four trailing eye channels, and the original region channels. Subtract the same instantaneous 63-channel EEG average for everyone. Do not synthesize a channel. Keep all other original tests and thresholds unchanged.
