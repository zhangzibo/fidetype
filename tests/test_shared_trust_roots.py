"""Check shared trust paths without importing runners or opening datasets."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
LOADER = EXPERIMENTS / "2026-11-17-trust-reruns-m4-13/common.py"


def declarations(path, names, scope):
    nodes = [node for node in ast.parse(path.read_bytes()).body
             if isinstance(node, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id in names for t in node.targets)]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)


@pytest.mark.parametrize("setting", [None, "", "custom root", "~/alternate"])
def test_shared_paths(setting, tmp_path, monkeypatch):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "custom root":
        setting = str(tmp_path / setting)
    env = {} if setting is None else {"FIDETYPE_BCI_DATA": setting}
    root = Path(setting).expanduser() if setting else home / "bci-data"
    derived = root / "derived"
    scope = {"Path": Path, "os": SimpleNamespace(environ=env)}
    declarations(LOADER, {"DATA_ROOT", "DER", "RUNS", "D_IN", "M413_RUN", "M413_DONE",
                          "M413_OWN", "LOGITS", "OWN_ROOTS", "FOREIGN", "SOURCES"}, scope)
    assert scope["DER"] == derived
    assert scope["RUNS"] == root / "runs"
    assert scope["M413_RUN"] == root / "runs/m4-13-long0"
    assert scope["M413_DONE"] == root / "runs/m4-13-queue.DONE"
    assert scope["D_IN"] == derived / "m4-01-02-lookahead"
    assert scope["M413_OWN"] == derived / "m4-13"
    assert scope["LOGITS"] == derived / "trust-reruns-m4-13"
    for path in scope["OWN_ROOTS"].values():
        assert derived in path.parents
        assert all(other != path and other not in path.parents for other in scope["FOREIGN"])
    assert all(path.parent == derived for path in scope["FOREIGN"])
    sources = scope["SOURCES"]
    assert sources["m4-12"]["cal"] == derived / "m2-19-trust-retune/logprobs-m2-19-m4-12-fixed0.npz"
    assert sources["m4-12"]["held"] == scope["D_IN"] / "logprobs-m4-12-fixed0.npz"
    assert sources["m4-13"]["cal"] == scope["LOGITS"] / "logprobs-m4-13-long0-val_select.npz"

    # P15-34 receives this same K via P15-26. Evaluate only path expressions.
    for folder, suffix in (("2026-11-19-p15-22-llm-learned", "p15-22"),
                           ("2026-11-20-p15-34-margin-guard", "p15-34")):
        consumer = {"K": SimpleNamespace(DER=scope["DER"])}
        declarations(EXPERIMENTS / folder / "run.py", {"DER", "OWN_ROOT"}, consumer)
        assert consumer["OWN_ROOT"] == derived / suffix

    # Only the generated marker below exists. Never open its contents.
    fn = next(node for node in ast.parse(LOADER.read_bytes()).body
              if isinstance(node, ast.FunctionDef) and node.name == "held_m413")
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(LOADER), "exec"), scope)
    logits = "logprobs-m4-13-long0-val_eval.npz"
    meta = "decode-m4-13-long0-val_eval.json"
    assert scope["held_m413"]() == (scope["LOGITS"] / logits, scope["LOGITS"] / meta)
    scope["M413_OWN"].mkdir(parents=True)
    (scope["M413_OWN"] / logits).touch()
    assert scope["held_m413"]() == (scope["M413_OWN"] / logits, scope["M413_OWN"] / meta)
