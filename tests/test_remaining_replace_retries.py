"""P2-24: the last library and runner writers retry a held ``os.replace`` on Windows.

Each test makes the first replace attempts fail with ``PermissionError`` (what Windows
raises while another process holds the target open), then lets the rename pass. The
give-up tests move the clock past the retry limit. No study, dataset or GPU is used.
"""

from __future__ import annotations

import ast
import io
import json
import logging
import os
import threading
import time
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
PUB = run_path(str(EXP / "_publication.py"))

#: Experiment writers changed for P2-24 (R-111). Pinned or self-hashing runners, and the preprint 1 audit folder (kept as run), are left out on purpose.
EDITED = [
    "2026-11-18-p5-27-streaming-prefix/run.py",
    "2026-11-19-p5-28-hybrid-prefix/run.py",
    "2026-12-10-self-teaching-harm/run.py",
    "2026-12-11-multi-person-decoder/make_drop_score.py",
    "2026-12-11-multi-person-decoder/score.py",
    "2026-12-11-per-person-input-layer/pil.py",
]


@pytest.fixture
def held(monkeypatch):
    """Fail the first ``n`` replace attempts of each target with PermissionError, then rename."""
    real = os.replace
    state = {"n": 2, "attempts": [], "sleeps": []}

    def replace(src, dst):
        state["attempts"].append((Path(src), Path(dst)))
        if sum(1 for _, d in state["attempts"] if d == Path(dst)) <= state["n"]:
            raise PermissionError(13, "Access is denied: private detail")
        real(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", state["sleeps"].append)
    return state


@pytest.fixture
def never_free(monkeypatch):
    """Every attempt fails; each sleep moves the clock past the 60 s limit."""
    clock = [0.0]
    calls = []

    def replace(src, dst):
        calls.append(dst)
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda _s: clock.__setitem__(0, clock[0] + 61))
    return calls


# --- shared experiment helper ---------------------------------------------------------------------


def test_publication_replace_retries_without_private_text(tmp_path, held, capsys):
    target = tmp_path / "secret-name.json"
    target.write_text("old", encoding="utf-8")
    tmp = tmp_path / "secret-name.json.tmp"
    tmp.write_text("new", encoding="utf-8")
    held["n"] = 3
    assert PUB["replace"](tmp, target) == 3
    assert target.read_text(encoding="utf-8") == "new" and not tmp.exists()
    assert held["sleeps"] == [0.05, 0.1, 0.2]
    err = capsys.readouterr().err
    assert err.splitlines() == [f"[atomic] replace retry {i}" for i in (1, 2, 3)]
    assert "secret" not in err and "private" not in err


def test_publication_replace_gives_up_and_keeps_both_files(tmp_path, never_free, capsys):
    target = tmp_path / "out.json"
    target.write_text("old", encoding="utf-8")
    tmp = tmp_path / "out.json.tmp"
    tmp.write_text("new", encoding="utf-8")
    with pytest.raises(PermissionError):
        PUB["replace"](tmp, target)
    assert len(never_free) == 2  # one retry, then the limit
    assert target.read_text(encoding="utf-8") == "old" and tmp.read_text(encoding="utf-8") == "new"
    assert capsys.readouterr().err.count("retry") == 1


def test_publication_replace_raises_other_errors_at_once(tmp_path, monkeypatch):
    calls = []

    def broken(src, dst):
        calls.append(dst)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError):
        PUB["replace"](tmp_path / "a.tmp", tmp_path / "a")
    assert len(calls) == 1


@pytest.mark.parametrize("rel", EDITED)
def test_edited_runners_use_the_shared_helper(rel):
    """Static check: the runner binds ``_replace`` from _publication.py and keeps no bare rename."""
    tree = ast.parse((EXP / rel).read_bytes())
    binds = [n for n in tree.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "_replace"]
    assert len(binds) == 1 and "'_publication.py'" in ast.unparse(binds[0].value)
    depth = len(Path(rel).parts) - 1
    assert f"parents[{depth}]" in ast.unparse(binds[0].value)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "replace":
            owner = ast.unparse(node.func.value)
            assert owner != "os", f"{rel}:{node.lineno} os.replace"
            assert not (len(node.args) == 1 and "tmp" in owner), f"{rel}:{node.lineno} Path.replace"
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "_replace":
            assert len(node.args) == 2


def test_self_teaching_harm_save_json_survives_a_reader(tmp_path, held, capsys):
    path = EXP / "2026-12-10-self-teaching-harm/run.py"
    tree = ast.parse(path.read_bytes())
    tree.body = [n for n in tree.body
                 if (isinstance(n, ast.ImportFrom) and n.module in ("__future__", "pathlib", "runpy"))
                 or (isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "_replace")
                 or (isinstance(n, ast.FunctionDef) and n.name == "save_json")]
    env = {"__file__": str(path), "json": json}
    exec(compile(tree, str(path), "exec"), env)
    out = tmp_path / "cells" / "cell.json"
    env["save_json"]({"x": 1}, out)
    assert json.loads(out.read_text(encoding="utf-8")) == {"x": 1}
    assert sorted(p.name for p in out.parent.iterdir()) == ["cell.json"]
    assert capsys.readouterr().err.count("[atomic] replace retry") == 2


# --- library writers ------------------------------------------------------------------------------


def test_demo_state_write_retries(tmp_path, held):
    from fidetype.demo.live.server import DemoServer

    stub = SimpleNamespace(lock=threading.Lock(), state_dir=tmp_path, state=lambda: {"schema": "s", "n": 1})
    (tmp_path / "state.json").write_text("{}", encoding="utf-8")
    DemoServer.write_state(stub)
    assert json.loads((tmp_path / "state.json").read_text(encoding="utf-8")) == {"schema": "s", "n": 1}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["state.json"] and len(held["sleeps"]) == 2


def test_demo_state_write_gives_up(tmp_path, never_free):
    from fidetype.demo.live.server import DemoServer

    stub = SimpleNamespace(lock=threading.Lock(), state_dir=tmp_path, state=lambda: {"n": 1})
    with pytest.raises(PermissionError):
        DemoServer.write_state(stub)
    assert len(never_free) == 2


def test_word3_save_retries(tmp_path, held):
    from fidetype.pretrained import _word3

    p = _word3.save_word3({"a": np.arange(3)}, tmp_path / "w3.npz")
    with np.load(p) as z:
        assert z["a"].tolist() == [0, 1, 2]
    assert sorted(q.name for q in tmp_path.iterdir()) == ["w3.npz"] and len(held["sleeps"]) == 2


def test_pretrained_download_retries(tmp_path, held, monkeypatch):
    import fidetype.pretrained as P

    f = SimpleNamespace(name="w.bin", role="weights", url="https://example.invalid/w.bin")
    monkeypatch.setattr(P, "load_manifest", lambda _n: SimpleNamespace(name="m", files=[f]))
    monkeypatch.setattr(P, "_gate", lambda *a: None)
    monkeypatch.setattr(P, "_check", lambda *a: None)
    monkeypatch.setattr(P.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"weights"))
    out = P.download("m", cache_dir=tmp_path)
    assert out["w.bin"].read_bytes() == b"weights"
    assert sorted(q.name for q in (tmp_path / "m").iterdir()) == ["w.bin"] and len(held["sleeps"]) == 2


def test_erasure_rewrite_retries_with_a_quiet_log(tmp_path, held, caplog):
    from fidetype.trust import erasure

    p = tmp_path / "subject-1234.jsonl"
    p.write_text("a\nb\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="fidetype.trust.erasure"):
        erasure._rewrite(p, ["b\n"])
    assert p.read_text(encoding="utf-8") == "b\n" and sorted(q.name for q in tmp_path.iterdir()) == [p.name]
    msgs = [r.getMessage() for r in caplog.records]
    assert msgs == ["Retrying erasure save after file contention"] * 2
    assert not any("subject" in m or "private" in m for m in msgs)


def test_erasure_rewrite_gives_up_and_cleans_up(tmp_path, never_free):
    from fidetype.trust import erasure

    p = tmp_path / "log.jsonl"
    p.write_text("a\n", encoding="utf-8")
    with pytest.raises(PermissionError):
        erasure._rewrite(p, ["b\n"])
    assert p.read_text(encoding="utf-8") == "a\n" and sorted(q.name for q in tmp_path.iterdir()) == ["log.jsonl"]


def test_ledger_rewrite_retries(tmp_path, held, caplog):
    from fidetype.trust.provenance import ProvenanceLedger, canonical_json

    p = tmp_path / "ledger.jsonl"
    p.write_text("{}\n", encoding="utf-8")
    entries = [{"seq": 0, "kind": "genesis"}, {"seq": 1, "kind": "note"}]
    with caplog.at_level(logging.WARNING, logger="fidetype.trust.provenance"):
        ProvenanceLedger._rewrite(SimpleNamespace(path=p, entries=entries))
    assert p.read_text(encoding="utf-8") == "".join(canonical_json(e) + "\n" for e in entries)
    assert sorted(q.name for q in tmp_path.iterdir()) == ["ledger.jsonl"]
    assert [r.getMessage() for r in caplog.records] == ["Retrying ledger save after file contention"] * 2


def test_ledger_rewrite_gives_up_and_cleans_up(tmp_path, never_free):
    from fidetype.trust.provenance import ProvenanceLedger

    p = tmp_path / "ledger.jsonl"
    p.write_text("old\n", encoding="utf-8")
    with pytest.raises(PermissionError):
        ProvenanceLedger._rewrite(SimpleNamespace(path=p, entries=[{"seq": 0}]))
    assert p.read_text(encoding="utf-8") == "old\n" and sorted(q.name for q in tmp_path.iterdir()) == ["ledger.jsonl"]


def test_auto_anchor_write_retries(tmp_path, held, caplog):
    from fidetype.trust import anchor as A
    from fidetype.trust.provenance import ProvenanceLedger

    if not A.signing_available():
        pytest.skip('needs cryptography (pip install "fidetype[sign]")')
    priv, pub = A.generate_key()
    led = ProvenanceLedger(tmp_path / "l.jsonl", text_mode="store")
    led.record_context({"decoder": {"name": "dec", "version": "1"}, "calibration": {"id": "cal-1"},
                        "policy": {"version": "p1"}})
    auto = A.AutoAnchor(led, priv, tmp_path / "anchors", on_stop=False)
    with caplog.at_level(logging.WARNING, logger="fidetype.trust.anchor"):
        f = auto.write()
    assert f is not None and A.verify_anchored(led.entries, json.loads(f.read_text(encoding="utf-8")), pub).ok
    assert [q.name for q in (tmp_path / "anchors").iterdir()] == [f.name]
    assert [r.getMessage() for r in caplog.records] == ["Retrying anchor save after file contention"] * 2


def test_no_bare_replace_left_in_the_library():
    """Every rename onto a final path in src/fidetype goes through fidetype.utils.atomic."""
    left = []
    for p in (ROOT / "src/fidetype").rglob("*.py"):
        if p.as_posix().endswith("utils/atomic.py"):
            continue
        for node in ast.walk(ast.parse(p.read_bytes())):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "replace"
                    and ast.unparse(node.func.value) == "os"):
                left.append(f"{p.relative_to(ROOT)}:{node.lineno}")
    assert left == []
