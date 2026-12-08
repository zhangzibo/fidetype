import importlib.util
import json
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("backspace_replay", Path(__file__).with_name("replay.py"))
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def test_physical_edits_and_alignment():
    def mark(keys):
        return R.markers(R.key_categories(keys))
    assert mark(["Key.backspace", "x", "Key.backspace", "z", " ", "a", "Key.enter"]) == [True, False]
    assert mark(["x", " ", "Key.backspace"]) is None
    assert mark(["x", "Key.backspace", " "]) is None
    assert mark(["x", "Key.left"]) is None
    with pytest.raises(ValueError, match="list of key names"):
        mark("Key.backspace")
    assert R.aligned(["a", "b"], ["b", "a"]) == (2, ["a", "b"])
    assert R.aligned(["a"], ["z", "a"]) == (1, [None, "a"])


def test_prediction_and_blinded_score(tmp_path, monkeypatch, capsys):
    sessions, adaptation, evaluation, refs = [], {}, {}, {}
    for u in range(8):
        a, b, c = [f"{u}-{j}" for j in range(3)]
        sessions.extend([dict(typist=u, session=a, order=0, role="adapt", items=[a]),
                         dict(typist=u, session=b, order=1, role="eval", items=[b, c])])
        keys = ["a", "q", "Key.backspace", " ", "b", " ", "c", " ", "d"]
        adaptation[a] = {"keys": keys if u else ["a", " ", "b", " ", "c", " ", "d"],
                         "candidates": [["red blue green gray", 0]]}
        evaluation[b] = {"candidates": [["red blue", 0], ["tan blue", -.1], ["two different", -.11]]}
        evaluation[c] = {"candidates": [["", 0]]}
        refs[b], refs[c] = "tan blue" if u != 1 else "red blue", "extra"
    manifest = {"sessions": sessions}
    def write(name, obj):
        data = json.dumps(obj).encode()
        (tmp_path / (name + ".json")).write_bytes(data)
        return R.sha(data)
    baseline = {i: row["candidates"][0][0] for i, row in {**adaptation, **evaluation}.items()}
    for name, obj in [("adaptation", adaptation), ("evaluation", evaluation), ("references", refs), ("baseline", baseline)]:
        manifest[name + "_sha256"] = write(name, obj)
    digest = write("manifest", manifest)
    monkeypatch.setattr(R, "registration", lambda: digest)
    (tmp_path / "references.json").unlink()
    seal = tmp_path / "sealed.json"
    args = [str(tmp_path), str(seal)]
    R.main(["predict", *args])
    sealed = seal.read_bytes()
    assert b"red" not in sealed and len(json.loads(sealed)["ranks"]) == 16
    with pytest.raises(FileExistsError):
        R.main(["predict", *args])
    with pytest.raises(ValueError, match="differs"):
        R.main(["score", *args, "--seal-sha256", "wrong"])
    assert seal.read_bytes() == sealed
    capsys.readouterr()
    write("references", refs)
    R.main(["score", *args, "--seal-sha256", R.sha(sealed)])
    report = json.loads(capsys.readouterr().out)
    arm = report["backspace"]
    assert (arm["words"], arm["initial_correct"], arm["changes"], arm["repaired"], arm["damaged"]) == (24, 9, 7, 6, 1)
    assert arm["damage_fraction"] == 1/9 and 0 < report["sham_mean"]["changes"] < 7
    assert report["coverage"]["marks"] == 7 and report["sign_tests"][0]["typists"] == 8
    assert report["verdict"] == "no support"
    baseline[b] = "different frozen output"
    manifest["baseline_sha256"] = write("baseline", baseline)
    digest = write("manifest", manifest)
    with pytest.raises(ValueError, match="frozen prediction"):
        R.main(["predict", str(tmp_path), str(tmp_path / "other-seal")])
    assert not (tmp_path / "other-seal").exists()
    sessions[0]["order"] = 2
    with pytest.raises(ValueError, match="precede"):
        R.inventory(manifest)


def test_sham_mean_fraction_uses_seed_specific_denominators():
    sessions, adaptation, evaluation, refs = [], {}, {}, {}
    for u in range(8):
        a, *ev = [f"{u}-{i}" for i in range(4)]
        sessions.extend([dict(typist=u, session=a, order=0, role="adapt", items=[a]),
                         dict(typist=u, session=ev[0], order=1, role="eval", items=ev)])
        adaptation[a] = {"candidates": [["red blue", 0]], "keys": ["a", "x", "Key.backspace", " ", "b"]}
        for j, i in enumerate(ev):
            evaluation[i] = {"candidates": [["blue" if j else "red", 0], ["tan", -.1]]}
            refs[i] = "tan" if j else "red"
    manifest = {"sessions": sessions}
    seal = R.predict(manifest, adaptation, evaluation)
    sham = R.score(manifest, seal, evaluation, refs)["sham_mean"]
    assert sham["seeds_with_changes"] == 100
    assert sham["damage_among_changes"] == .39
    assert sham["damage_among_changes"] != sham["damaged"]/sham["changes"]
