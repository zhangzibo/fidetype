"""The quick start of docs/getting-started.md runs as written (sections 2 to 4).

The test reads the code blocks from the page, so a change of the page that
breaks the quick start fails here. It runs, in page order:

- the Python stream writer example and every ``fidetype ...`` line of the
  ``sh`` blocks (CI installs the package);
- every ``python`` block, in one shared namespace, except the
  ``fidetype.calibrate(streams, texts, decode_fn)`` line, which needs the
  user's own labelled data.

Synthetic data only. No network, no GPU.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "getting-started.md"

if not PAGE.exists():  # pragma: no cover - only in a stripped sdist
    pytest.skip("docs not in this checkout", allow_module_level=True)

#: A python block with this text needs user data (it is a pattern, not a runnable example).
USER_DATA_BLOCK = "calibrate(streams, texts, decode_fn)"


def _blocks() -> list[tuple[str, str]]:
    text = PAGE.read_text(encoding="utf-8")
    return [(m.group(1), m.group(2)) for m in re.finditer(r"```(sh|python)\n(.*?)```", text, re.S)]


def _commands(block: str) -> list[str]:
    out = []
    for line in block.splitlines():
        line = line.split(" #", 1)[0].strip()
        if line.startswith(("fidetype ", "python examples/emit_ctc_stream.py ")):
            out.append(line)
    return out


def test_page_has_the_quick_start_blocks():
    kinds = [k for k, _ in _blocks()]
    assert kinds.count("python") >= 3 and kinds.count("sh") >= 4
    cmds = [c for k, b in _blocks() if k == "sh" for c in _commands(b)]
    assert "fidetype demo --fast --write-streams demo-streams" in cmds


def test_quick_start_runs_as_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    ns: dict = {"__name__": "__getting_started__"}
    ran_cmds = ran_py = 0
    for kind, block in _blocks():
        if kind == "sh":
            for cmd in _commands(block):
                program, *args = shlex.split(cmd)
                if program == "python":
                    argv = [sys.executable, "-I", str(ROOT / args[0]), *args[1:]]
                else:
                    argv = [sys.executable, "-I", "-m", "fidetype", *args]
                r = subprocess.run(argv, cwd=tmp_path, env=env, capture_output=True, encoding="utf-8", timeout=300)
                assert r.returncode == 0, f"{cmd!r} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}"
                ran_cmds += 1
        elif USER_DATA_BLOCK not in block:
            exec(compile(block, f"{PAGE.name} python block", "exec"), ns)  # noqa: S102 - our own docs page
            ran_py += 1
    assert ran_cmds >= 5 and ran_py >= 2
    assert (tmp_path / "demo-streams" / "trust-config-demo.json").exists()
    assert (tmp_path / "demo.html").exists()
    import fidetype

    assert fidetype.validate(str(tmp_path / "utt.jsonl")).level == "trust-ready"
