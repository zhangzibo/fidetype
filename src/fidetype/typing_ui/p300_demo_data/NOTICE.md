# P300 demo data notice

Fidetype derived the accompanying action examples from *bigP3BCI*, version 1.0.0, by B. Mainsah, C. Fleeting, T. Balmat, E. Sellers and L. Collins (2025), PhysioNet. The source dataset and this derived log are licensed under Creative Commons Attribution 4.0 International. [Source and attribution](https://doi.org/10.13026/0byy-ry86) · [Licence terms](https://creativecommons.org/licenses/by/4.0/)

The reproduction example selects the first three participant directories in sorted order from the released Study A row-column calibration manifest. For each, it fits Fidetype's flash LDA on calibration run 01, decodes two flash sequences per trial on calibration run 02 and sends the resulting NTS through the example Collector trust configuration. That configuration has no fitted risk control for EEG.

The log retains one example of each final action observed for all three contributors. It orders the actions alphabetically and assigns new sequence numbers. It omits all subject identifiers, trial order, text, scores and times. The log illustrates actions that occurred. It cannot measure their frequency, correctness or timing.

To reproduce the two records from a source checkout, run `python examples/make_p300_typing_demo.py <directory-containing-bigP3BCI-data>`. The example checks the manifest, the selected recordings and the illustrative guard configuration before emitting the derived records to standard output.
