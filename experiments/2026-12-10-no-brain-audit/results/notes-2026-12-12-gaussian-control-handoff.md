# Gaussian sensor control review handoff

Compare the unstaged files against `af0b63f1`. The criterion is the Gaussian-noise clause of P19-07 in `wiki/questions/roadmap-standard.md`.

| File | Working blob |
|---|---|
| `src/fidetype/benchmark/hallucination.py` | `ae924cf56e97` |
| `tests/test_hallucination_gaussian.py` (new) | `cc5118cf7950` |
| `docs/hallucination-benchmark.md` | `3cf37c10c7db` |

The fourth file is this handoff. For review, check noise generation before decoding, channel statistics, reference pairing by ID, corpus BLEU-1, retrieval ties and the zero-pair case. Check the existing protocol entry points for compatibility.

Author verification used the masked CPU environment and the isolated repository interpreter. The two test files `tests/test_hallucination_gaussian.py` and `tests/test_halluc_bench.py` passed all 27 tests with a fresh pytest base directory. Public wording and tracked-file hygiene passed.

The new control was exercised with generated arrays and a synthetic decoder. Its input contract requires sensor-domain arrays and a matching signal decoder. Array shape alone cannot verify provenance. The tests provide no measured participant or T15 pipeline result. The independent review and the separate T15 audit remain pending.
