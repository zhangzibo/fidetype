"""Fit generated tune tuples through the CLI and the frozen P15-05 routines."""
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit_tune as F
from fidetype.lm import llm
from fidetype.trust.types import Candidate, NBest


@pytest.mark.parametrize("smoke,unknown", [(False, False), (True, True)])
def test_registered_fit(tmp_path, monkeypatch, capsys, smoke, unknown):
    monkeypatch.setattr(F.D.H, "DERIVED_ROOT", tmp_path)
    own = tmp_path / "t15-calho"
    own.mkdir()
    vocab = F.D.B.SYMBOL_VOCAB
    logits = np.full((1, len(vocab)), -7.0, np.float32)
    logits[0, 2:4] = [2.0, 0.0]
    x = logits - np.logaddexp.reduce(logits, axis=1, keepdims=True)
    phones = [vocab[2]] * 200 + [vocab[3]] * 50
    texts = (["missing word"] if unknown else ["one"]) * 200 + ["two"] * 50
    expected_stage = "reference" if smoke else "holdout"

    def inputs(*, checkpoint):
        assert checkpoint == expected_stage
        return [x] * 250, texts, phones

    monkeypatch.setattr(F.D, "tune_inputs", inputs)
    weights = tmp_path / "synthetic-model"
    weights.write_bytes(b"generated")
    upstream = F.upstream
    scratch_dirs = []

    def resources(scratch):
        scratch_dirs.append(scratch)
        mod = upstream(scratch)
        assert mod.CFG["llm_weight_grid"] == [1.0]
        mod.CFG["llm"].update(path=str(weights), sha256=hashlib.sha256(weights.read_bytes()).hexdigest())
        loader = mod.load_module

        def load(name, path):
            bt = loader(name, path)
            bt.CONFIG["word_counts_cache"] = str(tmp_path / "absent")
            def decoder(trials, settings):
                assert trials == [] and settings == dict(lm_weight=1, edit_penalty=12, word_bonus=3)
                assert Path(bt.CONFIG["word_counts_cache"]).parent == scratch
                return SimpleNamespace(
                    lex=SimpleNamespace(prons={"one": [vocab[2]], "two": [vocab[3]]}),
                    words_fn=lambda stream: NBest([Candidate("one", 0), Candidate("two", -1)]))
            bt.Decoders = decoder
            return bt
        mod.load_module = load
        return mod

    class GeneratedScorer:
        def __init__(self, path, *, n_threads, **kwargs):
            assert Path(path) == weights and n_threads == 1

        def score(self, phrases):
            scores = {"one": -2.0, "two": -1.0, "missing word": -6.0}
            return [scores[t] for t in phrases]

    monkeypatch.setattr(F, "upstream", resources)
    monkeypatch.setattr(llm, "LlamaCppLLM", GeneratedScorer)
    assert F.main(["--reference-smoke"] if smoke else []) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["checkpoint"] == expected_stage and result["n_tune"] == 250
    assert result["llm_weight"] == 1 and result["max_variants"] == 16 and result["demote_margin"] == 1
    assert result["fluent_logp_per_word"] == (-3.0 if unknown else -2.0)
    # One CTC frame. The deficit of "two" against "one" is exactly their
    # tempered log-odds; rank ceil(251 * .95) falls among the last 50 rows.
    temp = result["frame_temperature"]
    probabilities = np.exp(logits[0].astype(float) / temp)
    # At the NLL minimum, expected logit equals the mean true logit (200/250 * 2).
    assert np.average(logits[0], weights=probabilities) == pytest.approx(1.6, abs=1e-5)
    assert result["tau"] == ("inf" if unknown else pytest.approx(2.0 / temp))
    assert len(scratch_dirs) == 1 and scratch_dirs[0].parent == own
    assert not scratch_dirs[0].exists()


@pytest.mark.parametrize("sizes", [(249, 249, 249), (250, 250, 249), (250, 251, 250)])
def test_partial_or_misaligned_input_stops_before_resources(monkeypatch, sizes):
    monkeypatch.setattr(F.D, "tune_inputs", lambda *, checkpoint: tuple([None] * n for n in sizes))
    monkeypatch.setattr(F, "upstream", lambda tmp: pytest.fail("initialized word/LLM pipeline"))
    with pytest.raises(ValueError, match="complete aligned"):
        F.main([])
