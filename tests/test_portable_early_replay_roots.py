"""Check path declarations only. Never import or launch a historical runner."""

import ast
from pathlib import Path
import re
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
SOAK = {"SOAK_DONE": "soak/m6-13/DONE"}
WILLETT = {
    "RAW": "raw/willett-handwriting/extracted/handwritingBCIData/Datasets",
    "P15": "derived/p15-08",
}
PATHS = {
    "2026-11-13-m4-01-02-lookahead/run.py": SOAK,
    "2026-11-14-m4-12-decoder-retrain/run.py": SOAK,
    "2026-11-15-m2-19-trust-retune/run.py": {"OWN": "derived/m2-19-trust-retune"},
    "2026-11-16-p15-06-halluc-bound/run.py": {
        "DER": "derived",
        "SRC_ROOT": "derived/f2-e3-llm-grounding",
        "OWN_ROOT": "derived/p15-06-halluc-bound",
    },
    "2026-11-17-p14-18-19-followups/run.py": {
        "DER": "derived/p14-18-19",
        "DER1415": "derived/p14-15-retune",
        "M4CACHE": {
            "m412": "derived/m4-12-decoder-retrain/word-decode-cache.pkl",
            "m402": "derived/m4-01-02-lookahead/word-decode-cache.pkl",
        },
    },
    "2026-11-17-p14-21-edit8-rows/run.py": {"DER": "derived/p14-21"},
    "2026-11-17-trust-reruns-m4-13/decode_cpu.py": {
        "D_IN": "derived/m4-01-02-lookahead",
        "RUNS": "runs",
        "OUT": "derived/trust-reruns-m4-13",
    },
    "2026-11-19-p14-33-willett-hw/run.py": {
        **WILLETT, "RUN": "derived/p15-08/runs/R-ball-s0", "OWN": "derived/p14-33-willett-hw",
    },
    "2026-11-20-p14-41-willett-guard/run.py": {**WILLETT, "OWN": "derived/p14-41"},
    "2026-11-20-p14-48-willett-lm-readout/run.py": {
        **WILLETT, "P1441": "derived/p14-41", "P1525": "derived/p15-25", "OWN": "derived/p14-48",
    },
}
DOC_ONLY = "2026-11-19-p15-22-llm-learned/run.py"


@pytest.mark.parametrize("script", [*PATHS, DOC_ONLY])
def test_no_personal_home(script):
    source = (EXPERIMENTS / script).read_text(encoding="utf-8")
    assert not re.search(r"(?i)[a-z]:[\\/]+users[\\/]", source)
    if script == DOC_ONLY:
        # This runner inherits its derived directory from another module.
        assert "<bci-data>/derived/p15-22/" in ast.get_docstring(ast.parse(source))


def path_declaration(node, names):
    if isinstance(node, ast.Assign):
        return any(isinstance(t, ast.Name) and t.id in names for t in node.targets)
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        call = node.value
        return (ast.unparse(call.func) == "os.environ.setdefault" and call.args
                and isinstance(call.args[0], ast.Constant) and call.args[0].value == "FIDETYPE_PRETRAINED_DIR")
    return False


@pytest.mark.parametrize("script", PATHS)
@pytest.mark.parametrize("setting", [None, "", "custom root", "~/alternate"])
def test_data_paths(script, setting, monkeypatch):
    path = EXPERIMENTS / script
    tree = ast.parse(path.read_bytes())
    expected = PATHS[script]
    names = {"DATA_ROOT", "DATA", *expected}
    body = [node for node in tree.body if path_declaration(node, names)]
    code = compile(ast.Module(body=body, type_ignores=[]), str(path), "exec")
    home = EXPERIMENTS.parent / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "custom root":
        setting = str(home.parent / setting)
    root = Path(setting).expanduser() if setting else home / "bci-data"
    if "SOAK_DONE" in expected:
        check = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "soak_finished")
        assert ast.unparse(check.body[-1]) == "return SOAK_DONE.exists()"
    for override in (None, str(home / "separate weights")):
        env = {} if setting is None else {"FIDETYPE_BCI_DATA": setting}
        if override is not None:
            env["FIDETYPE_PRETRAINED_DIR"] = override
        scope = {"Path": Path, "os": SimpleNamespace(environ=env)}
        exec(code, scope)
        for name, suffix in expected.items():
            if isinstance(suffix, dict):
                assert scope[name] == {key: root / value for key, value in suffix.items()}
            else:
                assert scope[name] == root / suffix
        if "RAW" in expected:
            assert env["FIDETYPE_PRETRAINED_DIR"] == (override or str(root / "pretrained"))
