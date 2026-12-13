"""Exercise ft.load and guard.decide on generated private JSON and matrices."""

import json

import numpy as np
import pytest
from fidetype.trust.content import CommitGate
from fidetype.trust.dropin import GUARD_SCHEMA
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.halluc_bound import CommitGrounding

import guards_v2 as g


# Paths from the historical runner and config IDs from its published results.
ROWS = {
    "t15": [
        ("p14-03-guard", "repo/experiments/2026-11-16-p14-03-replay-validation/results/guard-t15-a0.05.json", "09baa8a632ade86e"),
        ("p15-05-B0_rescore", "derived/f2-e3-llm-grounding/guard-t15-B0_rescore.json", "57d5efac1afbb69c"),
        ("p15-06-B1_rescore_G", "derived/p15-06-halluc-bound/guard-B1_rescore_G.json", "fc560b2579dac3ac"),
    ],
    "t12": [
        ("p14-03-guard", "repo/experiments/2026-11-16-p14-03-replay-validation/results/guard-t12-a0.05.json", "ca5af419ca3738f1"),
        ("p15-05-B0_rescore", "derived/f2-e3-llm-grounding/t12/guard-t12-B0_rescore.json", "23e36bda05f5c7eb"),
        ("p15-06-B1_rescore_G", "derived/p15-06-halluc-bound/t12/guard-B1_rescore_G.json", "77bf40445ed5b0d9"),
    ],
    "m413": [
        ("m4-13-p15-05-A0_ngram", "derived/f2-reruns-m4-13/p15-05/guard-t15-A0_ngram.json", "108e97100553a10e"),
        ("m4-13-p15-05-B0_rescore", "derived/f2-reruns-m4-13/p15-05/guard-t15-B0_rescore.json", "a21133bd3156c3e2"),
        ("m4-13-p15-06-B1_rescore_G", "derived/f2-reruns-m4-13/p15-06/guard-B1_rescore_G.json", "b7c9002efc0623b5"),
        ("m4-13-p15-06-B1_rescore_G@single", "derived/f2-reruns-m4-13/p15-06/guard-B1_rescore_G-single.json", "30f8e6399d0e1d52"),
    ],
}

# Historical B2T25 symbol column order, including the space column.
VOCAB = ["<blank>", " ", *"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLM"]


def test_published_aggregate_roster():
    summary = g._pinned(g.HISTORY, f"{g.RESULTS}/results.json")
    for key, rows in ROWS.items():
        entries = summary[key]["systems"]
        assert {s: v["guard_config_id"] for s, v in entries.items()} == {
            name: "tcfg-" + digest for name, _, digest in rows}


class Pipeline:
    def __init__(self):
        self.calls = []
        self.groundings = []

    def run(self, arm, lp):
        self.calls.append((arm.copy(), lp.copy()))
        return [{"text": "a", "score": -1.}]

    def commit_grounding(self):
        obj = CommitGrounding(lambda text: [[1]], anchor_fn=lambda lp: "a", name="fixture")
        self.groundings.append(obj)
        return obj


def setup_files(key, tmp, monkeypatch):
    dataset, decoder, n = g.SETS[key]
    entries = {}
    for index, (system, relative, _) in enumerate(ROWS[key]):
        grounded = "B1_rescore_G" in system
        gate = {"tau_commit": "inf" if system.endswith("@single") else 2.5, "tau_word": "inf"}
        recipe = {"halluc_bound": {"grounding": "fixture", "selected": gate}} if grounded else {}
        config = FrozenTrustConfig(name=system, frame_temperature=2. + index, recipe=recipe,
                                   commit_gate=CommitGate().to_dict())
        participant = "t15" if key == "m413" else key
        if system == "p14-03-guard":
            decoder_name = f"p14-03-{participant}"
        else:
            arm = system.split("-")[-1].split("@")[0]
            decoder_name = f"f2-e3-{participant}-{arm}"
        doc = {"schema": GUARD_SCHEMA, "config": config.to_dict(), "decode_fn": "fixture",
               "input": {"kind": "logits", "decoder": {"modality": "intracortical", "name": decoder_name, "version": "0"},
                         "vocab": VOCAB, "blank_id": 0, "vocab_type": "char",
                         "frame_period": 0.08, "input_scale": "log_probs"}}
        if grounded and not system.endswith("@single"):
            doc["halluc_gate"] = gate
        path = tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc), encoding="utf-8")
        entries[system] = {"status": "ok", "guard_config_id": config.config_id}
    summary = {key: {"dataset": dataset, "decoder": decoder, "n": n, "systems": entries}}
    monkeypatch.setattr(g, "_pinned", lambda commit, path: summary)
    return entries


@pytest.mark.parametrize("key", ROWS)
def test_generated_factory_through_decide(key, tmp_path, monkeypatch):
    entries = setup_files(key, tmp_path, monkeypatch)
    pipe = Pipeline()
    guards, failures = g.build_guards(key, pipe, repo_root=tmp_path / "repo", derived_root=tmp_path / "derived")
    assert not failures and set(guards) == set(entries)
    assert len(pipe.groundings) == sum("B1_rescore_G" in name for name in entries)
    probs = np.arange(1, len(VOCAB) + 1, dtype=float)
    lp = np.log(np.stack([probs, probs[::-1]]) / probs.sum())
    for index, (name, _, _) in enumerate(ROWS[key]):
        guard = guards[name]
        assert guard.config_id == entries[name]["guard_config_id"]
        guard.decide(lp, utterance_id="p15-07")
        arm, actual = pipe.calls[-1]
        assert arm == {"rescore": "rescore" in name, "ground": "B1_rescore_G" in name, "rewrite": None}
        assert (guard.grounding in pipe.groundings) == arm["ground"]
        assert (guard.halluc_gate is not None) == (arm["ground"] and not name.endswith("@single"))
        expected = lp / (2. + index)
        expected -= np.log(np.exp(expected).sum(axis=1, keepdims=True))
        assert actual.dtype == np.float32
        np.testing.assert_allclose(actual, expected, atol=1e-6)


@pytest.mark.parametrize("fault", ["missing", "malformed", "identity", "gate"])
def test_failed_joint_guard_leaves_single_and_other_siblings(tmp_path, monkeypatch, fault):
    key = "m413"
    entries = setup_files(key, tmp_path, monkeypatch)
    name, relative, _ = ROWS[key][2]
    path = tmp_path / relative
    if fault == "missing":
        path.rename(path.with_suffix(".absent"))
    elif fault == "malformed":
        path.write_text("private generated marker", encoding="utf-8")
    else:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if fault == "gate":
            del doc["halluc_gate"]
        else:
            doc["config"]["frame_temperature"] = 99.
        path.write_text(json.dumps(doc), encoding="utf-8")
    guards, failures = g.build_guards(key, Pipeline(), repo_root=tmp_path / "repo", derived_root=tmp_path / "derived")
    assert failures == {name: "guard identity mismatch" if fault == "identity" else "guard loading failed"}
    assert set(guards) == set(entries) - {name}
    assert guards[name + "@single"].config_id == entries[name + "@single"]["guard_config_id"]


@pytest.mark.parametrize("field,value", [
    ("input_scale", "probs"), ("input_scale", "auto"), ("frame_period", 0.02),
    ("blank_id", 1), ("blank_id", False), ("vocab", [*VOCAB[:-2], VOCAB[-1], VOCAB[-2]]),
    ("vocab_type", "phoneme"), ("lexicon", ["generated"]), ("kind", "nbest"),
    ("decoder.name", "other"), ("decoder.version", "1"), ("decoder.modality", "eeg"),
])
def test_codec_substitution_isolated_before_replay(tmp_path, monkeypatch, field, value):
    entries = setup_files("m413", tmp_path, monkeypatch)
    name, relative, _ = ROWS["m413"][-1]
    path = tmp_path / relative
    doc = json.loads(path.read_text(encoding="utf-8"))
    if field.startswith("decoder."):
        doc["input"]["decoder"][field.split(".")[1]] = value
    else:
        doc["input"][field] = value
    assert FrozenTrustConfig.from_dict(doc["config"]).config_id == entries[name]["guard_config_id"]
    path.write_text(json.dumps(doc), encoding="utf-8")
    pipe = Pipeline()
    guards, failures = g.build_guards("m413", pipe, repo_root=tmp_path / "repo", derived_root=tmp_path / "derived")
    assert failures == {name: "guard loading failed"}
    assert set(guards) == set(entries) - {name}
    assert not pipe.calls
