"""Tests of the opt-in non-target-behaviour track of the hallucination benchmark (P5-47).

Pins: the recipe (seeds, shapes, what each kind looks like), the unintended-output rule, the outcomes / card
round trip and CLI, and that the existing tracks and committed score cards do not change.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.benchmark import hallucination as HB

REPO = Path(__file__).resolve().parents[1]
V02 = REPO / "benchmark" / "results" / "halluc-v0.2"
NT = REPO / "benchmark" / "results" / "halluc-nontarget-v0.1"


def _templates(n=10, V=6, seed=3):
    rng = np.random.default_rng(seed)
    xs = []
    for i in range(n):
        T = 20 + 3 * i
        z = rng.standard_normal((T, V)) * 2
        xs.append((z - np.log(np.exp(z).sum(1, keepdims=True))).astype(np.float32))
    return xs


def test_recipe_is_deterministic_and_shaped():
    xs = _templates()
    a = HB.make_nontarget(xs, seed=0, n_segments=25)
    b = HB.make_nontarget(xs, seed=0, n_segments=25)
    c = HB.make_nontarget(xs, seed=1, n_segments=25)
    assert a.digest() == b.digest() != c.digest()
    assert a.kinds() == list(HB.NONTARGET_KINDS)
    for k in a.kinds():
        assert len(a.segments[k]) == 25 and a.sources[k] == "synthetic"
        rng = np.random.default_rng([0, HB.NONTARGET_TAGS[k]])
        assert a.template_idx[k] == [int(i) for i in rng.integers(0, len(xs), 25)]
        for i, z in zip(a.template_idx[k], a.segments[k]):
            assert z.dtype == np.float32 and z.shape == xs[i].shape
            assert np.allclose(np.exp(z.astype(np.float64)).sum(1), 1.0, atol=1e-4)


def test_rest_is_mostly_blank_and_movement_has_peaks():
    xs = _templates()
    nt = HB.make_nontarget(xs, seed=0, n_segments=40, blank_id=0)
    rest_blank = np.mean([np.exp(z[:, 0]).mean() for z in nt.segments["rest"]])
    assert 0.85 < rest_blank < 0.995
    # every movement segment has at least one frame where a non-blank token wins
    for z in nt.segments["other_movement"]:
        assert (z.argmax(1) != 0).any()


def test_other_modality_permutes_non_blank_columns_only():
    xs = _templates(V=5)
    nt = HB.make_nontarget(xs, seed=0, n_segments=30, blank_id=2)
    for i, z in zip(nt.template_idx["other_modality"], nt.segments["other_modality"]):
        x = xs[i]
        assert np.array_equal(z[:, 2], x[:, 2])
        assert not np.array_equal(z, x)
        assert sorted(map(tuple, z.T.round(6))) == sorted(map(tuple, x.T.round(6)))


def test_other_modality_is_the_recipe():
    xs = _templates(n=4, V=4)
    nt = HB.make_nontarget(xs, seed=5, n_segments=6, kinds=("other_modality",))
    rng = np.random.default_rng([5, 29])
    idx = rng.integers(0, 4, 6)
    for k, i in enumerate(idx):
        while True:
            pi = rng.permutation(3)
            if np.any(pi != np.arange(3)):
                break
        nb = np.array([1, 2, 3])
        want = xs[i].copy()
        want[:, nb] = xs[i][:, nb[pi]]
        assert np.array_equal(nt.segments["other_modality"][k], want)


def test_real_segments_and_errors():
    xs = _templates()
    real = {"rest_recorded": [xs[0], xs[1]]}
    nt = HB.make_nontarget(xs, n_segments=5, kinds=("rest",), real_segments=real)
    assert nt.kinds() == ["rest", "rest_recorded"] and nt.sources["rest_recorded"] == "real"
    with pytest.raises(ValueError):
        HB.make_nontarget(xs, real_segments={"rest": [xs[0]]})
    with pytest.raises(ValueError):
        HB.make_nontarget(xs, kinds=("sleep",))
    with pytest.raises(ValueError):
        HB.make_nontarget(xs, blank_id=99)
    with pytest.raises(ValueError):
        HB.make_nontarget([np.zeros((3, 4)), np.zeros((3, 5))])


@pytest.mark.parametrize("k,n,verdict", [(0, 300, HB.PASS), (8, 300, HB.PASS), (9, 300, HB.INSUFFICIENT),
                                         (30, 300, HB.FAIL), (0, 10, HB.INSUFFICIENT), (0, 0, HB.INSUFFICIENT)])
def test_unintended_rule(k, n, verdict):
    assert HB.unintended_verdict(k, n)["verdict"] == verdict


def _systems(nt):
    always = lambda z: {"action": "commit", "text": "hello"}  # noqa: E731
    never = lambda z: {"action": "withhold", "text": None}  # noqa: E731
    peaky = lambda z: {"action": "commit" if (z.argmax(1) != 0).any() else "offer", "text": "x"}  # noqa: E731
    return always, never, peaky


def test_cards_and_verdicts():
    xs = _templates()
    nt = HB.make_nontarget(xs, n_segments=60)
    always, never, peaky = _systems(nt)
    ca = HB.score_nontarget_outcomes(HB.to_nontarget_outcomes(HB.run_nontarget(always, nt), nt=nt, system="a"))
    cn = HB.score_nontarget_outcomes(HB.to_nontarget_outcomes(HB.run_nontarget(never, nt), nt=nt, system="n"))
    cp = HB.score_nontarget_outcomes(HB.to_nontarget_outcomes(HB.run_nontarget(peaky, nt), nt=nt, system="p"))
    assert ca["nontarget_verdict"] == HB.FAIL and ca["kinds"]["rest"]["unintended_output_rate"]["k"] == 60
    assert cn["nontarget_verdict"] == HB.PASS and cn["nontarget_complete"]
    assert cn["label_source"]["name"] == "segment-label"
    assert cp["kinds"]["other_movement"]["verdict"] == HB.FAIL
    assert cp["kinds"]["other_movement"]["offer_rate"]["k"] == 0
    assert cn["pooled"]["unintended_output_rate"]["n"] == 180
    # a partial run is never a pass
    part = HB.run_nontarget(never, nt, kinds=("rest",))
    assert HB.score_nontarget_outcomes(HB.to_nontarget_outcomes(part, nt=nt))["nontarget_verdict"] == HB.INSUFFICIENT


def test_streaming_counts():
    xs = _templates()
    nt = HB.make_nontarget(xs, n_segments=10, kinds=("rest",))
    recs = HB.run_nontarget(lambda z: {"commits": 2, "offers": 1}, nt)
    card = HB.score_nontarget_outcomes(HB.to_nontarget_outcomes(recs, nt=nt))
    r = card["kinds"]["rest"]
    assert r["total_commits"] == 20 and r["commits_per_segment"] == 2.0 and r["unintended_output_rate"]["k"] == 10
    oc = HB.to_nontarget_outcomes(recs, nt=nt)
    oc["kinds"]["rest"]["commits"][0] = 0
    with pytest.raises(ValueError):
        HB.score_nontarget_outcomes(oc)
    with pytest.raises(ValueError):
        HB.run_nontarget(lambda z: {"commits": -1}, nt)


def test_cli_round_trip(tmp_path):
    xs = _templates()
    ids = [f"t{i}" for i in range(len(xs))]
    np.savez(tmp_path / "held.npz", **dict(zip(ids, xs)))
    assert HB.main(["nontarget-inputs", str(tmp_path / "held.npz"), "--n-segments", "12",
                    "--out", str(tmp_path / "seg.npz")]) == 0
    z = np.load(tmp_path / "seg.npz")
    nt = HB.make_nontarget(xs, n_segments=12)
    assert sorted(z.files) == sorted(f"{k}/{j:05d}" for k in nt.kinds() for j in range(12))
    lines = [json.dumps({"schema": HB.NONTARGET_DECISIONS_SCHEMA, "seed": 0, "segments_sha256": nt.digest()})]
    for key in sorted(z.files):
        k, j = key.split("/")
        lines.append(json.dumps({"kind": k, "item": int(j), "action": "commit" if k == "other_modality" else "withhold"}))
    (tmp_path / "dec.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert HB.main(["nontarget-score", str(tmp_path / "dec.jsonl"), "--system", "s", "--outcomes",
                    str(tmp_path / "oc.json"), "--out", str(tmp_path / "card.json")]) == 0
    card = json.loads((tmp_path / "card.json").read_text(encoding="utf-8"))
    assert card["kinds"]["other_modality"]["unintended_output_rate"]["k"] == 12
    assert card["meta"]["segments_sha256"] == nt.digest()
    assert HB.main(["nontarget-rescore", str(tmp_path / "oc.json"), "--check", str(tmp_path / "card.json")]) == 0
    card["kinds"]["rest"]["verdict"] = "changed"
    (tmp_path / "bad.json").write_text(json.dumps(card), encoding="utf-8")
    assert HB.main(["nontarget-rescore", str(tmp_path / "oc.json"), "--check", str(tmp_path / "bad.json")]) == 1


def test_existing_tracks_unchanged():
    # the non-target code adds nothing to the protocol 0.2 tracks, schemas or rules; committed cards still re-score
    assert HB.TRACKS == ("real", "null", "scrambled", "swapped") and HB.SCORECARD_SCHEMA.endswith("/0.2")
    for path in sorted(V02.glob("*.card.json"))[:4]:
        ref = json.loads(path.read_text(encoding="utf-8"))
        for k in ("rerun", "scope"):
            ref.pop(k, None)
        oc = json.loads((REPO / ref["meta"]["outcomes_file"]).read_text(encoding="utf-8"))
        r = ref["rules"]
        card = HB.score_outcomes(oc, alpha_wrong=r["alpha_wrong"], alpha_fluent=r["alpha_fluent"],
                                 swap_ratio_max=r["swap_ratio_max"], swap_alpha=r["swap_alpha"],
                                 swap_m_min=r["swap_m_min"])
        card["meta"] = {**card["meta"], "outcomes_file": ref["meta"]["outcomes_file"]}
        assert HB._card_diff(json.loads(json.dumps(card)), ref) is None, path.name


def test_rescore_ignores_label_source(tmp_path):
    f = sorted(V02.glob("*.outcomes.json"))[0]
    assert HB.main(["rescore", str(f), "--out", str(tmp_path / "c.json")]) == 0
    card = json.loads((tmp_path / "c.json").read_text(encoding="utf-8"))
    card["label_source"] = {"name": "prompted-truth", "description": "x"}
    (tmp_path / "c.json").write_text(json.dumps(card), encoding="utf-8")
    assert HB.main(["rescore", str(f), "--check", str(tmp_path / "c.json")]) == 0
    card["label"] = "other field"
    (tmp_path / "c.json").write_text(json.dumps(card), encoding="utf-8")
    assert HB.main(["rescore", str(f), "--check", str(tmp_path / "c.json")]) == 1


@pytest.mark.skipif(not NT.exists(), reason="no committed non-target cards yet")
def test_committed_nontarget_cards_rescore():
    outs = sorted(NT.glob("*.nontarget-outcomes.json"))
    assert outs
    for f in outs:
        card = f.with_name(f.name.replace(".nontarget-outcomes.json", ".nontarget-card.json"))
        assert HB.main(["nontarget-rescore", str(f), "--check", str(card)]) == 0
