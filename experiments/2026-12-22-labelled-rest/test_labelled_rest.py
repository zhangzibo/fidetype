"""Only generated MAT fixtures and stubbed decoder decisions."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.io import savemat

import labelled_rest as rest
from fidetype.trust.offer_gate import offer_gate_id


def fixture_file(root, cube, name=rest.VARIABLE):
    folder = root / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets/t5.2019.05.08"
    folder.mkdir(parents=True)
    savemat(folder / "singleLetters.mat", {name: cube, "neuralActivityCube_a": np.zeros((3, 201, 192))})


def test_exact_cue_interior_and_native_order(tmp_path):
    cube = np.arange(2 * 201 * 192).reshape(2, 201, 192)
    fixture_file(tmp_path, cube)
    actual = rest.read_windows(tmp_path)
    assert actual.shape == (2, 98, 192)
    np.testing.assert_array_equal(actual, cube[:, 51:149, :])


@pytest.mark.parametrize("name, shape", [
    ("other", (1, 201, 192)), (rest.VARIABLE, (0, 201, 192)),
    (rest.VARIABLE, (201, 192)), (rest.VARIABLE, (1, 192, 201)), (rest.VARIABLE, (1, 201, 32)),
])
def test_wrong_label_or_layout_stops(tmp_path, name, shape):
    fixture_file(tmp_path, np.zeros(shape), name)
    with pytest.raises(ValueError, match="cube"):
        rest.read_windows(tmp_path)


@pytest.mark.parametrize("bad", [np.nan, np.inf, -1, 0.5])
def test_bad_window_stops_whole_replay(tmp_path, bad):
    cube = np.zeros((2, 201, 192))
    cube[1, 148, -1] = bad
    fixture_file(tmp_path, cube)
    with pytest.raises(ValueError, match="counts"):
        rest.read_windows(tmp_path)


class Stub:
    def __init__(self, commit=False):
        self.commit = commit
        self.decoded = []
        self.seen = {"greedy": [], "lm": []}

    def decode_array(self, x, *, session):
        assert session == "t5.2019.05.08"
        self.decoded.append(x.copy())
        return SimpleNamespace(log_probs=np.full((98, 98), -x[0, 0], dtype=np.float32))

    def guard_input(self, stream):
        return stream.log_probs

    def guard(self, *, readout):
        def decide(lp):
            self.seen[readout].append(lp)
            action = "withhold"
            if readout == "lm" and lp[0, 0] == -1:
                action = "commit" if self.commit else "offer"
            return {"action": action, "text": "PRIVATE-FIXTURE"}

        return SimpleNamespace(guard_id=rest.GUARDS[readout], decide=decide)


def test_guard_ids_match_packaged_metadata():
    manifest = rest.pretrained.load_manifest(rest.MODEL).raw
    for name, cfg in (("greedy", manifest), ("lm", manifest["readouts"]["lm"])):
        trust = cfg["trust"]
        assert rest.GUARDS[name] == trust["config_id"] + "+" + offer_gate_id(trust["offer_gate"])


def test_missing_gate_stops_before_decode():
    model = Stub()
    model.guard = lambda readout: SimpleNamespace(guard_id="ungated")
    with pytest.raises(ValueError, match="gates"):
        rest.score(model, np.zeros((1, 98, 192)))
    assert not model.decoded


@pytest.mark.parametrize("commit", [False, True])
def test_cpu_entry_private_paired_cards(tmp_path, monkeypatch, capsys, commit):
    model = Stub(commit)
    cube = np.zeros((2, 201, 192))
    cube[1, 51, 0] = 1
    fixture_file(tmp_path, cube)

    def load(name, *, weights, cache_dir, verify, download):
        assert name == "willett-hw-v2" and verify and not download
        assert weights == tmp_path / "derived/p14-65/release"
        assert cache_dir == tmp_path / "pretrained"
        return model

    monkeypatch.setattr(rest.pretrained, "load", load)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for key, value in rest.CPU_ENV.items():
        monkeypatch.setenv(key, value)
    if commit:
        with pytest.raises(RuntimeError, match="committed"):
            rest.main(["--run"])
    else:
        rest.main(["--run"])
    assert capsys.readouterr().out == ""
    np.testing.assert_array_equal(model.decoded, cube[:, 51:149])
    assert len(model.seen["greedy"]) == len(model.seen["lm"]) == 2
    assert all(a is b for a, b in zip(model.seen["greedy"], model.seen["lm"]))
    dest = tmp_path / "derived" / rest.STUDY
    payload = (dest / "report.json").read_text(encoding="utf-8")
    assert "PRIVATE-FIXTURE" not in payload and str(tmp_path) not in payload
    report = json.loads(payload)
    assert report["unexpected_commit"] is commit
    for name, card in report["cards"].items():
        assert list(card["kinds"]) == ["rest_recorded"]
        assert not card["nontarget_complete"]
        kind = card["kinds"]["rest_recorded"]
        assert kind["source"] == "real" and kind["n"] == 2
        assert kind["offer_rate"]["k"] == int(name == "lm" and not commit)
        rate = kind["unintended_output_rate"]
        assert rate["k"] == int(name == "lm" and commit)
        if rate["k"] == 0:
            assert rate["cp95"] == [0, 0.8419]
            assert kind["verdict"] == card["nontarget_verdict"] == "insufficient evidence"
        else:
            assert rate["value"] == 0.5 and rate["cp95"] == [0.0126, 0.9874]
    with pytest.raises(FileExistsError):
        rest.main(["--run"])
    assert len(model.decoded) == 2


def test_no_implicit_run_or_unsafe_environment(monkeypatch):
    with pytest.raises(ValueError, match="private"):
        rest.run(Path(__file__).resolve().parent)
    monkeypatch.setattr(rest, "run", lambda root: pytest.fail("unexpected run"))
    with pytest.raises(SystemExit):
        rest.main([])
    monkeypatch.delenv("HIP_VISIBLE_DEVICES")
    with pytest.raises(SystemExit):
        rest.main(["--run"])
