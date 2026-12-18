"""Generated metadata and counts only."""
import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

tools = runpy.run_path(str(Path(__file__).with_name("controls.py")))


def cli(mode, data, tmp_path, monkeypatch, capsys):
    source = tmp_path / "generated.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["controls.py", mode, str(source)])
    tools["main"]()
    return json.loads(capsys.readouterr().out)


def test_route(tmp_path, monkeypatch, capsys):
    rows = [dict(library_id=i, arm=arm, align="forced", lag=lag)
            for i, (arm, lag) in enumerate(zip("RRSS", [0, 1, 98, 99]))]
    out = cli("route", dict(min_lag=1, max_lag=98, libraries=rows), tmp_path, monkeypatch, capsys)
    assert [r["align"] for r in out] == ["uniform", "forced", "forced", "uniform"]
    assert [r["forced_lag"] for r in out] == [0, 1, 98, 99]
    for row, decision in zip(rows, out):
        calls = []

        def load(mode):
            calls.append(mode)
            return SimpleNamespace(stats=row if mode == "forced" else {"align": mode})

        lib, lag = tools["select_library"](load, min_lag=1, max_lag=98)
        assert lib.stats["align"] == decision["align"] and lag == row["lag"]
        assert calls == (["forced"] if lag in (1, 98) else ["forced", "uniform"])


@pytest.mark.parametrize("change", [{"lag": None}, {"lag": -1}, {"lag": True},
                                    {"align": "uniform"}, {"arm": "E"}])
def test_bad_library(change):
    row = dict(library_id="a", arm="R", align="forced", lag=3)
    with pytest.raises(ValueError):
        tools["route"](dict(min_lag=0, max_lag=8, libraries=[row | change]))


def generated():
    return dict(seeds=[3, 4], derangements=["a", "b"], bootstrap_n=311, bootstrap_seed=7,
                runs=[dict(seed=s, run=name, sentence_ids=[11, 12, 13],
                           test_ref=[2, 2, 6], test_edits_final=counts)
                      for s in (3, 4)
                      for name, counts in zip(("normal", "a", "b"),
                                              ([[0, 2, 1], [3, 0, 2], [2, 2, 5]] if s == 3
                                               else [[1, 2, 3], [0, 3, 2], [2, 1, 4]]))])


def test_paired_cli(tmp_path, monkeypatch, capsys):
    data = generated()
    data["runs"].reverse()
    a, b = cli("c2", data, tmp_path, monkeypatch, capsys)["per_seed"]
    assert a["seed"] == 3 and a["deranged_cers"] == [0.5, 0.9]
    assert a["normal_cer"] == 0.3 and a["gap"] == 0.4
    idx = np.random.default_rng(7).integers(0, 3, size=(311, 3))
    gaps = [sum([2.5, -1, 2.5][i] for i in row) / sum([2, 2, 6][i] for i in row)
            for row in idx]
    np.testing.assert_allclose(a["ci95"], np.percentile(gaps, [2.5, 97.5]))
    assert b["seed"] == 4 and b["gap"] == 0 and b["ci95"] == [0, 0]


@pytest.mark.parametrize("change", [{"run": "a"}, {"seed": 5}, {"test_ref": [2, 2, 5]},
                                    {"sentence_ids": [12, 11, 13]}, {"sentence_ids": [11, 11, 13]},
                                    {"test_edits_final": [1]}, {"test_edits_final": [0, -1, 2]},
                                    {"test_edits_final": [0, True, 2]}])
def test_bad_pair(change):
    data = generated()
    data["runs"][-1].update(change)
    with pytest.raises(ValueError):
        tools["c2"](data)


def test_incomplete():
    data = generated()
    data["runs"].pop()
    with pytest.raises(ValueError, match="missing"):
        tools["c2"](data)
    data["derangements"] = ["a"]
    with pytest.raises(ValueError, match="multiple"):
        tools["c2"](data)
