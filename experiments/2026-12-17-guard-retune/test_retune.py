"""Generated cases only. No study corpus, study decoder or external caches."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.streams.spec import NeuralTextStream
from fidetype.lm.beam import Hypothesis
from fidetype.trust.types import Candidate, NBest

spec = importlib.util.spec_from_file_location("m212_retune", Path(__file__).with_name("run.py"))
r = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = r
spec.loader.exec_module(r)


def row(risk, wrong=False):
    return r.Row(wrong, risk, risk, risk)


def bundle(clean):
    return {"clean": clean, **{key: [row(1, True)] * len(clean) for key in r.NULLS}}


def test_split():
    texts = [str(i) for i in range(3760)]
    parts = r.split(texts)
    assert list(map(len, parts)) == [3000, 120, 120, 120]
    assert [x for part in parts for x in part] == texts[400:]
    texts[-1] = texts[3520]
    with pytest.raises(ValueError):
        r.split(texts)


def test_blend_and_score_direction():
    good = r.Row(False, .8, .25, .25)
    bad = [r.Row(True, .2, 0, .75), r.Row(True, .2, .75, 0)]
    cal = bundle([good, *bad])
    arms = r.compare(cal, lambda: cal)
    for name in ("default", "inconsistency", "p_top1"):
        assert arms[name]["rule"]["threshold"] is None
        assert arms[name]["test"]["wrong_per_commit"] is None
        assert not arms[name]["test"]["meets_screen"]
    assert arms["blend"]["rule"] == {"weight": .5, "threshold": .25}
    assert arms["blend"]["test"]["wrong_auroc"] == 1.0
    assert arms["default"]["test"]["wrong_auroc"] == 0.0
    assert arms["p_top1"]["test"]["wrong_auroc"] == .5


@pytest.mark.parametrize("name", r.NULLS)
def test_null_veto_and_frozen_test(name):
    clean = bundle([row(.25)])
    unsafe = bundle([row(.25)])
    unsafe[name] = [row(.25, True)]
    assert r.tune(unsafe, (.5,)).threshold is None
    result = r.compare(clean, lambda: unsafe)["blend"]
    assert result["rule"] == {"weight": .25, "threshold": .25}
    assert result["test"]["null_commits"][name] == 1
    assert not result["test"]["meets_screen"]
    assert result["test"]["wrong_auroc"] is None


def test_wrong_limit_and_incomplete_controls():
    rows = [row(.25, True)] + [row(.25)] * 19
    rule = r.tune(bundle(rows), (None,))
    assert rule.threshold == .25
    assert r.report(rule, bundle(rows))["wrong_per_trial"] == .05
    assert r.tune(bundle(rows[:-1]), (None,)).threshold is None
    broken = bundle(rows)
    broken["uniform"] = []
    with pytest.raises(ValueError):
        r.tune(broken, (None,))


@pytest.mark.parametrize("candidates", [[], [Candidate(" ", 0)], [Candidate("a", float("nan"))],
                                        [Candidate("a", 0)], [Candidate("a", 0, char_confidences=(1.2,))]])
def test_invalid_always_abstains(candidates):
    pipe = r.TrustPipeline(lambda _: NBest(candidates))
    result = r.score(pipe, object(), "a")
    assert not result.eligible
    assert result.wrong == (not candidates or candidates[0].text != "a")
    assert not r.Rule(None, .99).commits(result)


def test_calibrated_signals_are_distinct():
    # Shared first word gives the alternative half credit for consistency.
    raw = NBest([Candidate("a b", np.log(.75), char_confidences=(.9, .9, .9)),
                 Candidate("a c", np.log(.25))])
    pipe = r.TrustPipeline(lambda _: raw)
    result = r.score(pipe, object(), "a b")
    assert result.eligible and not result.wrong
    assert result.uncertainty == pytest.approx(.25)
    assert result.inconsistency == pytest.approx(.125)
    assert result.default == pytest.approx(.125)
    assert result.risk(.5) == pytest.approx(.1875)


@pytest.mark.parametrize("frames,valid", [
    ([np.nan], False), ([np.inf], False), ([-np.inf], False),
    ([.6, np.nan], False), ([.4, None], False), ([1.01], False),
    ([], False), (None, False), ([0.], True), ([.4, 0.], True),
])
def test_frame_validity_controls_and_reload(tmp_path, monkeypatch, frames, valid):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path / "unused"))
    text = "ab" if frames and len(frames) == 2 else "a"
    h = Hypothesis(text, 0., 0., 0., char_confidences=np.ones(len(text)),
                   char_frame_posteriors=frames)
    stream = NeuralTextStream(np.log([[.1, .7, .2], [.2, .1, .7]]),
                              np.arange(2), ["_", "a", "b"])
    cache = r.cached_decoder(lambda s: r.adapt_beam([h], s.meta), tmp_path)
    items = [r.Item(stream, text)]
    first = r.batch(r.TrustPipeline(cache), items, 19)
    cache.save()
    cache = r.cached_decoder(lambda _: pytest.fail("unexpected decode"), tmp_path)
    again = r.batch(r.TrustPipeline(cache), items, 19)
    assert first == again
    assert not again["clean"][0].wrong
    for key in ("clean", *r.NULLS):
        assert again[key][0].eligible is valid
        assert r.Rule(.5, 0).commits(again[key][0]) is valid
    for weights in r.ARMS.values():
        result = r.report(r.Rule(weights[0], 0), again)
        assert result["top1_wrong"] == 0
        assert all(n == int(not valid) for n in result["invalid"].values())
        if not valid:
            assert result["abstained"] == 1 and not any(result["null_commits"].values())
            assert r.tune(bundle(again["clean"] * 120), weights).threshold is None


@pytest.mark.parametrize("bad_score,valid", [(2., False), (1., False), (0., True)])
def test_winning_frame_variant_after_normalization(bad_score, valid):
    rows = [
        dict(text="x", score=-1., char_frame_posteriors=[.9]),
        dict(text=" a  b ", score=bad_score, char_frame_posteriors=[.9] * 6,
             confidence_variants={"frame": [.8, .8, .8, .8, np.nan, .8]}),
        dict(text="a b", score=1., char_frame_posteriors=[.4, .5, .6]),
    ]
    nb = r.adapt_beam(rows, {})
    assert nb.texts == ["a b", "x"]
    assert nb.top.char_confidences == ((.4, .5, .6) if valid else ())
    result = r.score(r.TrustPipeline(lambda _: nb), object(), "a b")
    assert result.eligible is valid and not result.wrong


def test_generated_entry_and_resume(tmp_path, monkeypatch):
    # Exercise real SDK calibration, null transforms, cached decoder, summary
    # and recovery. Replace the corpus, simulator, LM and costly beam search.
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        monkeypatch.setenv(key, "1")
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path / "unused"))
    old_env = dict(r.os.environ)
    monkeypatch.setattr(r, "CONDITIONS", ((10, "median", .5),))
    monkeypatch.setattr(r, "sentences", lambda n, seed: [str(i) for i in range(n)])
    monkeypatch.setattr(r, "split", lambda _: (["ab"], ["a", "b", "b", "a"], ["b"], ["a"]))
    monkeypatch.setattr(r, "CharNgramLM", lambda order: SimpleNamespace(train=lambda _: None))
    calls = []
    seeds = []

    def simulate(text, seed):
        seeds.append(seed)
        probs = np.random.default_rng(seed).dirichlet([1, 2, 3], size=6)
        return SimpleNamespace(stream=NeuralTextStream(np.log(probs), np.arange(6), ["_", "a", "b"]))

    def beam(stream, lm, **kwargs):
        assert kwargs == dict(r.RETUNED, n_best=10)
        calls.append(1)
        return [dict(text="a", score=0., char_frame_posteriors=[.9]),
                dict(text="b", score=-1., char_frame_posteriors=[.8])]

    monkeypatch.setattr(r, "NoisyDecoderSimulator", lambda config, seed: SimpleNamespace(simulate=simulate))
    monkeypatch.setattr(r, "ctc_prefix_beam_search", beam)
    out = tmp_path / "generated"
    args = ["--out", str(out)]
    assert r.main(args) == 0
    assert calls and len(set(seeds)) == 6
    assert seeds[-2:] == [1120000, 1240000]
    assert dict(r.os.environ) == old_env
    result = json.loads((out / "summary.json").read_bytes())["median-0.5"]
    assert result["delta_correct"] == 0 and not result["improvement"]
    for arm in result["arms"].values():
        assert arm["test"]["abstained"] == 1
        assert not any(arm["test"]["invalid"].values())
    assert not (tmp_path / "unused").exists()
    with pytest.raises(SystemExit):
        r.main(args + ["--resume"])
    calls.clear()
    # Simulate an interruption immediately before final publication.
    (out / "summary.json").rename(out / "first.json")
    (out / "STOP").touch()
    assert r.main(args + ["--resume"]) == 3
    assert not (out / "summary.json").exists()
    (out / "STOP").rename(out / "acknowledged")
    assert r.main(args + ["--resume"]) == 0
    assert not calls
    assert (out / "first.json").read_bytes() == (out / "summary.json").read_bytes()
    (out / "manifest.json").write_text("{}")
    with pytest.raises(SystemExit):
        r.main(args + ["--resume"])
