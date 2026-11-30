"""fidetype.utils.atomic: os.replace retry while another handle holds the target open."""

from __future__ import annotations

import os
import sys
import threading
import time

import pytest

from fidetype.utils import atomic


def test_replace_succeeds_after_reader_closes(tmp_path):
    target = tmp_path / "latest.json"
    target.write_text("old", encoding="utf-8")
    tmp = tmp_path / "latest.json.tmp"
    tmp.write_text("new", encoding="utf-8")
    fh = open(target, "rb")  # a reader holds the target open (on Windows this blocks os.replace)
    timer = threading.Timer(0.4, fh.close)
    timer.start()
    lines: list[str] = []
    try:
        retries = atomic.replace_retry(tmp, target, timeout_s=10, log=lines.append)
    finally:
        timer.join()
        fh.close()
    assert target.read_text(encoding="utf-8") == "new"
    assert not tmp.exists()
    if sys.platform == "win32":
        assert retries >= 1
        assert len(lines) == retries + 1  # one line per retry + the final "ok" line
        assert ": retry 1 " in lines[0] and ": ok after" in lines[-1]


def test_retry_then_success_logs_each_retry(tmp_path, monkeypatch):
    real = os.replace
    calls = {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] <= 3:
            raise PermissionError(13, "Access is denied")
        real(src, dst)

    monkeypatch.setattr(atomic.os, "replace", flaky)
    (tmp_path / "a.tmp").write_text("x")
    lines: list[str] = []
    n = atomic.replace_retry(tmp_path / "a.tmp", tmp_path / "a", first_delay_s=0.001, log=lines.append)
    assert n == 3 and calls["n"] == 4
    assert sum(": retry " in s for s in lines) == 3
    assert (tmp_path / "a").read_text() == "x"


def test_timeout_raises_last_error(tmp_path, monkeypatch):
    def always(src, dst):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(atomic.os, "replace", always)
    t0 = time.monotonic()
    with pytest.raises(PermissionError):
        atomic.replace_retry(tmp_path / "a.tmp", tmp_path / "a", timeout_s=0.2, first_delay_s=0.01, log=None)
    assert time.monotonic() - t0 < 5


def test_other_errors_are_not_retried(tmp_path):
    with pytest.raises(FileNotFoundError):
        atomic.replace_retry(tmp_path / "missing.tmp", tmp_path / "a", log=None)


def test_write_text_atomic(tmp_path):
    p = tmp_path / "state.json"
    atomic.write_text_atomic(p, '{"a": 1}', log=None)
    atomic.write_text_atomic(p, '{"a": 2}', log=None)
    assert p.read_text(encoding="utf-8") == '{"a": 2}'
    assert list(tmp_path.iterdir()) == [p]
