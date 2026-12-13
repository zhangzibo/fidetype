# T15 CPU adapter cold review

**PASS** against `af0b63f1`. Reviewed `t15_audit.py` (`2caaee8bfb3c`), `test_t15_audit.py` (`7c362a7816ea`) and `t15-run.md` (`182316781c13`).

- Independently reconstructed 701 unique ordered trial hashes from 704 evaluation positions across 41 public roster sessions. The three exclusions retained their positions. Every session has a frozen model day layer. The reader and historical preparation both sort HDF5 group keys before selecting the odd indices.
- Traced model loading, session selection and word decoding through the packaged implementation. A generated 512-channel GRU and character 6-gram loaded through the ordinary cache layout. Four separate same-size byte substitutions in the weights, pronunciation lexicon, word counts and LM each raised a digest mismatch.
- Both supplied CPU tests and standalone CLI help passed. The generated end-to-end test exercised all seven conditions, donor signal and session routing, normalized reference verification and aggregate JSON output. The run note records the historical 16-trial word-decoder tuning overlap.

The verdict covers adapter behavior. Live and held-out data stayed sealed. No full audit ran and no T15 performance was measured.
