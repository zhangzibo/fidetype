"""Generated CPU fixtures for the optional policy. No historical outcomes or guard files."""
import json
import shutil

import numpy as np
import pytest

import static_policy_v2 as p


def test_identity_binds_source_and_effective_settings(tmp_path, monkeypatch):
    initial = p.manifest_sha256()
    path = tmp_path / "e2.py"
    path.write_bytes(p.SOURCES["e2"].read_bytes() + b"\n# fixture\n")
    with monkeypatch.context() as m:
        m.setitem(p.SOURCES, "e2", path)
        assert initial != p.manifest_sha256()
        with pytest.raises(ValueError, match="manifest drift"):
            p.load_policy(tmp_path, tmp_path, initial)
    (tmp_path / "results").mkdir()
    shutil.copyfile(p.BT / "config.json", tmp_path / "config.json")
    tune = json.loads((p.BT / "results/tune.json").read_bytes())
    tune["best"]["edit_penalty"] += 1
    (tmp_path / "results/tune.json").write_text(json.dumps(tune))
    monkeypatch.setattr(p, "BT", tmp_path)
    assert initial != p.manifest_sha256()


@pytest.mark.parametrize("role", [*p.TEXT, "guard"])
def test_refuses_wrong_resource_before_loading(role, tmp_path, monkeypatch):
    digest, settings, pins, source = p._inputs()
    for key in pins:
        path = tmp_path / p.TEXT.get(key, "guard")
        path.write_bytes(key.encode())
        if key != role:
            pins[key] = p._sha(path.read_bytes())
    monkeypatch.setattr(p, "_inputs", lambda: (digest, settings, pins, source))
    with pytest.raises(ValueError, match="resource drift .*" + role):
        p.load_policy(tmp_path / "guard", tmp_path, digest)


def test_frozen_gate_and_score_boundary():
    _, settings, _, src = p._inputs()
    loop = p.GuardedUpdateLoop()
    gate = p._definitions(src["cg2"], ["gate_ok"], {}).gate_ok
    v = dict(top1="one two", words=["one", "two"], risk=0.1, mono=np.array([0.9]), score=0.9)
    policy = p._StaticPolicy("fixture", lambda _: v, lambda view: gate(loop, view), settings["floor"])
    lp = np.zeros((2, 41))
    assert policy.decide(lp) == ("one", "two")
    v["score"] = np.nextafter(0.9, 0.0)
    assert policy.decide(lp) is None
    v.update(score=1.0, risk=1.0)
    assert policy.decide(lp) is None
    v.update(risk=0., top1="", words=[], mono=np.array([]), score=-np.inf)
    assert policy.decide(lp) is None
    assert policy.decide(lp[:0]) is None
    v.update(top1="one", words=["one"], mono=np.array([np.inf]), score=np.inf)
    with pytest.raises(FloatingPointError):
        policy.decide(lp)
    v.update(mono=np.array([0.9]), score=np.nan)
    with pytest.raises(FloatingPointError):
        policy.decide(lp)
    with pytest.raises(FloatingPointError):
        policy.decide(lp + np.nan)


def test_generated_route_and_prefix_guard(tmp_path, monkeypatch):
    from fidetype.lm import CharNgramLM

    (tmp_path / p.TEXT["cmudict"]).write_text("one W AH1 N\ntwo T UW1\n")
    (tmp_path / p.TEXT["word_counts_cache"]).write_text('{"one":20,"two":20}')
    CharNgramLM(order=3).train(["one two", "two one"] * 8).save(tmp_path / p.TEXT["char_lm"])

    rng = np.random.default_rng(34)
    frames = rng.normal(size=(160, 6, 41)).astype(np.float32)
    def synthetic_decode(lp):
        word = "one" if lp[0, 0] > lp[0, 1] else "two"
        return [dict(text=word, score=-1.0, char_confidences=[0.8] * len(word))]
    refs = ["two" if i % 2 else "one" for i in range(len(frames))]
    guard = p.trust.calibrate(list(frames), refs, vocab=list(p.b2t25.SYMBOL_VOCAB), blank=0,
                              decode_fn=synthetic_decode, confidence="learned", commit_unit="prefix",
                              null_trials=20, audit_text=False)
    guard.save(tmp_path / "guard")
    # Replace only the two resource manifests with generated fixture manifests.
    frozen = json.loads((p.CG / "config.json").read_bytes())
    key = frozen["frozen"]["guard_dir"] + "/start_guard.json"
    frozen["frozen"]["sha256"][key] = p._sha((tmp_path / "guard").read_bytes())
    (tmp_path / "config.json").write_text(json.dumps(frozen))
    pkg = tmp_path / "pretrained/manifests"
    pkg.mkdir(parents=True)
    rows = [dict(role="text", name=name, sha256=p._sha((tmp_path / name).read_bytes())) for name in p.TEXT.values()]
    (pkg / "t15-m4-13.json").write_text(json.dumps({"files": rows}))
    monkeypatch.setattr(p, "CG", tmp_path)
    monkeypatch.setattr(p, "PACKAGE", tmp_path)
    pin = p.manifest_sha256()
    policy = p.load_policy(tmp_path / "guard", tmp_path, pin)
    lp = frames[0] - np.logaddexp.reduce(frames[0], axis=1, keepdims=True)
    decision = policy.decide(lp)
    assert policy.sha256 == pin and (decision is None or set(decision) <= {"one", "two"})
    path = tmp_path / p.TEXT["cmudict"]
    path.write_bytes(b"changed")
    assert policy.decide(lp) == decision  # loaded snapshot
    with pytest.raises(ValueError, match="resource drift"):
        p.load_policy(tmp_path / "guard", tmp_path, pin)
    rows[0]["sha256"] = p._sha(path.read_bytes())
    (pkg / "t15-m4-13.json").write_text(json.dumps({"files": rows}))
    assert p.manifest_sha256() != pin
    with pytest.raises(ValueError, match="manifest drift"):
        p.load_policy(tmp_path / "guard", tmp_path, pin)
