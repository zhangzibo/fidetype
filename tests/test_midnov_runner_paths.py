"""Check historical path declarations without importing experiment runners."""

import ast
import os
from pathlib import Path

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
PATHS = {
    "2026-11-12-paper1-r1-analyses/leakage/build_lms.py": {
        "LM_DIR": "lm",
        "CORPUS": "corpora/tatoeba/eng_sentences.tsv.bz2",
    },
    "2026-11-13-m2-18-empty-commits/t15_eval.py": {
        "CACHE": "cache/m2-18",
        "R4_MAIN": "cache/paper1-r4/decode-b2t-words-main.pkl",
    },
    "2026-11-13-p12-intent-events/shuffle_control.py": {"OUT": "runs/p12-intent"},
    "2026-11-14-m3-01-02-ablations/abl.py": {"CACHE5": "cache/m3-02-ablations"},
    "2026-11-14-m3-01-02-ablations/run_meg.py": {"STREAMS": "streams"},
    "2026-11-14-trust-v5-candidate/run_meg.py": {"STREAMS": "streams"},
    "2026-11-14-trust-v5-candidate/v5x.py": {"CACHE6": "cache/trust-v5"},
}


@pytest.mark.parametrize("script", PATHS)
def test_runner_paths(script, monkeypatch):
    path = EXPERIMENTS / script
    names = {"DATA_ROOT", *PATHS[script]}
    body = [
        node for node in ast.parse(path.read_bytes()).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id in names for t in node.targets)
    ]
    code = compile(ast.Module(body=body, type_ignores=[]), str(path), "exec")
    home = EXPERIMENTS.parent / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    for setting in (None, "", str(home.parent / "custom root"), "~/alternate"):
        if setting is None:
            monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
        else:
            monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
        root = Path(setting).expanduser() if setting else home / "bci-data"
        scope = {"os": os, "Path": Path}
        exec(code, scope)
        for name, suffix in PATHS[script].items():
            assert scope[name] == root / suffix
