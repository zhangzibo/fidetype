"""Synthetic Windows process and thread inventories. Never launch a job."""
import importlib.util
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location("smoke_idle", Path(__file__).with_name("idle.py"))
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


@pytest.fixture(autouse=True)
def redirectors(monkeypatch):
    monkeypatch.setattr(gate, "_redirector", lambda pid: pid in (4, 6))


def view(count=0, owner=False):
    rows = {7: (6, 2, "python.exe"), 6: (5, 1, "python.exe"),
            5: (4, 2, "python.exe"), 4: (3, 1, "python.exe"),
            8: (2, count, "pythonw.exe")}
    return rows, {4, 5, 6, 7} | ({8} if owner else set())


def test_two_redirectors_and_stale_entry():
    assert gate.inactive(view(), 7, 5, True) == {(8, 2, "pythonw.exe")}


@pytest.mark.parametrize("shim", [4, 6])
def test_never_allow_other_interpreters_in_ancestry(shim):
    sample = view()
    with patch.object(gate, "_redirector", side_effect=lambda pid: pid != shim):
        with pytest.raises(ValueError):
            gate.inactive(sample, 7, 5, True)
    sample[0][shim] = (shim - 1, 8, "pypy.exe")
    with pytest.raises(ValueError):
        gate.inactive(sample, 7, 5, True)


@pytest.mark.parametrize("count,owner", [(0, True), (1, False), (1, True), (None, False)])
def test_never_ignore_an_active_or_uncertain_worker(count, owner):
    with pytest.raises(ValueError):
        gate.inactive(view(count, owner), 7, 5, True)


@pytest.mark.parametrize("pid,parent,redirected", [(9, 5, True), (7, 4, True), (7, 7, True),
                                                   (7, None, True), (7, 5, False)])
def test_reject_unverified_tree(pid, parent, redirected):
    with pytest.raises(ValueError):
        gate.inactive(view(), pid, parent, redirected)


def test_ordinary_interpreter_does_not_exempt_a_python_parent():
    sample = {1: (2, 1, "python.exe"), 2: (3, 1, "pypy.exe")}, {1, 2}
    with pytest.raises(ValueError):
        gate.inactive(sample, 1, None, False)


@pytest.mark.parametrize("mode", ["changed", "worker", "missing", "denied", "stable"])
def test_both_snapshots_required(mode):
    second = view()
    if mode == "changed":
        second[0][8] = (3, 0, "pythonw.exe")
    elif mode == "worker":
        second = view(1, True)
    elif mode == "missing":
        second[1].remove(7)
    elif mode == "denied":
        second = PermissionError()
    with patch.object(gate, "snapshot", side_effect=[view(), second]), \
            patch.object(gate.os, "getpid", return_value=7), patch.object(gate.time, "sleep"), \
            patch.object(gate.sys, "executable", "venv/python.exe"), \
            patch.object(gate.sys, "_base_executable", "base/python.exe"):
        if mode == "stable":
            assert gate.no_python(5) == 1
        else:
            with pytest.raises((ValueError, OSError)):
                gate.no_python(5)
