"""Check historical path declarations without importing or running the scripts."""

import ast
import os
from pathlib import Path

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
RETUNE = "2026-11-15-m2-19-trust-retune"
PILOT = "2026-11-16-f1-e2-selfimprove-pilot"
PATHS = {
    f"{RETUNE}/decode.py": {"OWN": "derived/m2-19-trust-retune"},
    f"{RETUNE}/run.py": {"OWN": "derived/m2-19-trust-retune"},
    f"{PILOT}/common.py": {
        "FEAT": "derived/2026-11-13-confirmatory-t12-v2",
        "OWN": "derived/f1-e2-pilot",
        "WORD_CACHE": "lm/eng_tatoeba_word3_kn.pkl",
        "CMUDICT": "lexicon/cmudict/cmudict.dict",
    },
    f"{PILOT}/replay_gated.py": {"GATED_OWN": "derived/f1-e2-pilot-gated"},
}
EXAMPLES = {
    "2026-11-14-m3-01-02-ablations/run_b2t.py": "cache/m3-02-ablations",
    "2026-11-14-p12-03-control/convert_mc_rtt.py": "derived/nlb-mc-rtt/",
    "2026-11-14-p12-03-control/run_control.py": "derived/nlb-mc-rtt/mc_rtt_20ms.npz",
    "2026-11-14-trust-v5-candidate/run_splits.py": "cache/trust-v5/splits/",
}


@pytest.mark.parametrize("script,suffix", EXAMPLES.items())
def test_examples(script, suffix):
    tree = ast.parse((EXPERIMENTS / script).read_bytes())
    assert f"<bci-data>/{suffix}" in ast.get_docstring(tree)


@pytest.mark.parametrize("setting", [None, "", "absolute", "~/alternate root"])
@pytest.mark.parametrize("script,expected", PATHS.items())
def test_portable_roots(script, expected, setting, monkeypatch):
    home = EXPERIMENTS.parent / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(home.parent / "custom root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = Path(setting).expanduser() if setting else home / "bci-data"
    path = EXPERIMENTS / script
    tree = ast.parse(path.read_bytes())
    names = {"DATA_ROOT", *expected}
    statements = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "data_path":
            statements.append(node)
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names):
            statements.append(node)
    scope = {"Path": Path, "os": os}
    if "FEAT" in expected:
        archive = "/".join(("X:", "Users", "generated", "bci-data", ""))
        scope["CONFIG"] = {"derived_dir": archive + expected["OWN"]}
        scope["V2CFG"] = {
            "derived_dir": (archive + expected["FEAT"]).replace("/", "\\"),
            "word_lm": {"cache": archive + expected["WORD_CACHE"]},
            "cmudict": archive + expected["CMUDICT"],
        }
    exec(compile(ast.Module(body=statements, type_ignores=[]), str(path), "exec"), scope)
    assert scope["DATA_ROOT"] == root
    for name, suffix in expected.items():
        assert scope[name] == root / suffix
    if "FEAT" in expected:
        custom = home / "private" / "bci-data" / "custom"
        assert scope["data_path"](str(custom)) == custom
    if "GATED_OWN" in expected:
        # The gated path must be set before replay imports its defaults.
        before_replay = []
        for node in tree.body:
            if isinstance(node, ast.Import) and any(a.name == "replay" for a in node.names):
                break
            if isinstance(node, ast.Expr):
                before_replay.append(ast.unparse(node))
        else:
            pytest.fail("missing replay import")
        assert "os.environ.setdefault('F1E2_ROOT', str(GATED_OWN / 'replay'))" in before_replay
