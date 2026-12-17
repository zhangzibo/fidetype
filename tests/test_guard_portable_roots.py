"""Evaluate historical path expressions without importing the experiment runners."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"


def declarations(script, env, checkout):
    source = EXPERIMENTS / ("2026-11-21-p5-" + script)
    tree = ast.parse(source.read_bytes())
    names = {"DATA_ROOT", "DER", "OWN", "P1116", "PRE", "LM_PATH", "HERE", "REPO", "RES"}
    filename = checkout / source.relative_to(EXPERIMENTS.parent)
    scope = dict(os=SimpleNamespace(environ=env), Path=Path, __file__=str(filename))
    body = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) in names:
            body.append(node)
        elif isinstance(node, (ast.If, ast.Expr)) and "FIDETYPE_PRETRAINED_DIR" in ast.unparse(node):
            body.append(node)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), scope)
    for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        if ast.unparse(call.func) == "Bd._kt_runs":
            scope["raw"] = eval(compile(ast.Expression(call.args[0]), str(source), "eval"), scope)
    return SimpleNamespace(**scope)


@pytest.mark.parametrize("setting", [None, "", "~/alternate", "absolute"])
@pytest.mark.parametrize("override", [None, "~/separate models"])
def test_guard_roots(monkeypatch, setting, override):
    home = EXPERIMENTS / "generated home"
    checkout = home / "other checkout"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    def fallback(cls):
        assert not setting, "configured data root must skip home lookup"
        return home

    monkeypatch.setattr(Path, "home", classmethod(fallback))
    env = {}
    if setting is not None:
        env["FIDETYPE_BCI_DATA"] = str(home / "custom data") if setting == "absolute" else setting
    if override:
        env["FIDETYPE_PRETRAINED_DIR"] = override
    root = Path(env["FIDETYPE_BCI_DATA"]).expanduser() if setting else home / "bci-data"
    for script in ("31-offer-control/recheck_t15.py", "33-withhold/run.py"):
        local = env.copy()
        paths = declarations(script, local, checkout)
        assert paths.REPO == checkout
        assert local["FIDETYPE_PRETRAINED_DIR"] == (override or str(root / "pretrained"))
        if script.startswith("31"):
            assert paths.HERE == checkout / "experiments/2026-11-21-p5-31-offer-control/results"
        else:
            assert paths.OWN == root / "derived/p5-33"
            assert paths.raw == str(root / "raw/kt-semg")
            models = home / "separate models" if override else root / "pretrained"
            assert paths.LM_PATH == models / "text/eng_tatoeba_6gram_mkn.npz"
            assert paths.RES == checkout / "experiments/2026-11-21-p5-33-withhold/results"

    external = declarations("35-external-prefix-score/run.py", env, checkout)
    assert external.P1116 == root / "derived/p11-16"
    assert external.OWN == root / "derived/p5-35"
