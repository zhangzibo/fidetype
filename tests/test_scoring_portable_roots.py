"""Evaluate only path expressions and parser declarations from the scoring scripts."""

import argparse
import ast
import os
from pathlib import Path

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"


def declarations(script, *names):
    tree = ast.parse((EXPERIMENTS / script).read_bytes())
    scope = {"Path": Path, "os": os, "argparse": argparse}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("DATA_ROOT", *names):
                scope[name] = eval(compile(ast.Expression(node.value), script, "eval"), scope)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            if "ap" in names and ast.unparse(node.value.func) == "ap.add_argument":
                eval(compile(ast.Expression(node.value), script, "eval"), scope)
    return scope, tree


@pytest.mark.parametrize("setting", [None, "", "~/custom data", "absolute"])
def test_scoring_roots(monkeypatch, setting):
    home = EXPERIMENTS / "generated home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(EXPERIMENTS / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)

    def fallback(cls):
        assert not setting, "an explicit root must skip the home lookup"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    root = Path(setting).expanduser() if setting else home / "bci-data"
    overlap, _ = declarations("2026-11-21-p6-10-overlap-check/build_map.py", "PKL", "H5")
    assert overlap["PKL"] == root / "brain-to-text-25/t15_copyTask.pkl"
    assert overlap["H5"] == root / "brain-to-text-25/neural/extracted/hdf5_data_final"

    cards, tree = declarations("2026-11-21-p13-13-refreeze-cards/run.py", "ap", "ENTRIES", "SUBS")
    args = ["--repo", "repo", "--out", "out", "generated"]
    parser = cards["ap"]
    assert Path(parser.parse_args(args).derived) == root / "derived/p13-13"
    override = parser.parse_args(["--derived", "custom/p13-13", *args])
    assert (override.repo, override.out, override.derived) == ("repo", "out", "custom/p13-13")
    entries = root / "derived/p6-02b-v02-entries"
    assert cards["SUBS"] == entries / "submissions"
    truth, = (n.args[0] for n in ast.walk(tree)
              if isinstance(n, ast.Call) and ast.unparse(n.func) == "SC.read_truth")
    assert eval(compile(ast.Expression(truth), "truth", "eval"), cards, {"track": "demo"}) == (
        entries / "truth/demo.jsonl"
    )

    null, _ = declarations("2026-11-25-p5-42-per-user-null/run_e2q.py", "DER", "OWN")
    assert null["OWN"] == root / "derived/p5-42"
