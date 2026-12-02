"""Tests for fidetype.utils.isolation (CPU classes for latency measurements)."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from fidetype.utils import isolation as iso

SMT8 = [[2 * i, 2 * i + 1] for i in range(8)]  # 8 cores, 16 logical CPUs (Ryzen-style numbering)


def test_plan_reserves_top_cores_and_idles_siblings():
    p = iso.plan_classes(SMT8, 4)
    assert p.timing == (8, 10, 12, 14)
    assert p.idle == (9, 11, 13, 15)
    assert p.background == tuple(range(8))
    assert p.smt
    assert not set(p.timing) & set(p.background)


def test_plan_without_smt_and_caps():
    p = iso.plan_classes([[i] for i in range(4)], 2)
    assert p.timing == (2, 3) and p.background == (0, 1) and p.idle == () and not p.smt
    assert iso.plan_classes([[i] for i in range(4)], 99).background == (0,)  # background keeps one core
    with pytest.raises(ValueError):
        iso.plan_classes([[0, 1]], 1)


def test_plan_env_override(monkeypatch):
    monkeypatch.setenv("FIDETYPE_TIMING_CORES", "2")
    assert iso.plan_classes(SMT8).timing == (12, 14)


def test_masks_and_cpu_list():
    assert iso.mask_of([0, 2, 3]) == 0b1101
    assert iso.cpus_of(0b1101) == [0, 2, 3]
    assert iso._parse_cpu_list("0-2,5") == [0, 1, 2, 5]


def test_thread_env():
    env = iso.thread_env(3)
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
              iso.TORCH_THREADS_ENV):
        assert env[k] == "3"


def test_load_pct():
    before = [(0.0, 0.0), (0.0, 0.0)]
    after = [(1.0, 2.0), (0.0, 2.0)]
    assert iso.load_pct(before, after, [0]) == 50.0
    assert iso.load_pct(before, after, [0, 1]) == 25.0
    assert iso.load_pct(None, after, [0]) is None


def test_topology_is_consistent():
    cores = iso.physical_cores()
    flat = sorted(c for core in cores for c in core)
    assert len(flat) == len(set(flat))
    assert len(flat) <= (os.cpu_count() or 1)


def test_timing_lock_excludes_second_holder(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_ISOLATION_DIR", str(tmp_path))
    a, b = iso.TimingLock(), iso.TimingLock()
    a.acquire(label="first")
    try:
        assert a.owner()["label"] == "first"
        with pytest.raises(iso.TimingBusy, match="busy"):
            b.acquire(wait_s=0)
    finally:
        a.release()
    b.acquire(wait_s=0)  # free again
    b.release()
    assert a.owner() is None


def test_record_flags_dirty_runs():
    p = iso.plan_classes(SMT8, 4)
    n = 16
    s0 = [(0.0, 0.0)] * n
    s1 = [(0.0, 10.0)] * n
    clean = iso.build_record("timing", p, True, True, 10.0, 0.0, s0, s1, lock_held=True)
    assert clean["clean"] and clean["foreign_load_pct"] == 0.0
    busy = [(5.0, 10.0)] * n
    dirty = iso.build_record("timing", p, True, True, 10.0, 0.0, s0, busy, lock_held=False)
    assert not dirty["clean"]
    assert any("lock" in r for r in dirty["clean_reasons"])
    assert any("other load" in r for r in dirty["clean_reasons"])
    assert dirty["schema"] == "fidetype.isolation/0.1"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows affinity API")
def test_isolated_pins_and_restores(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_ISOLATION_DIR", str(tmp_path))
    before_aff, before_prio = iso.get_affinity(), iso.get_priority()
    with iso.isolated("background") as h:
        assert iso.get_affinity() == list(h.plan.background)
        assert iso.get_priority() == "below_normal"
        assert os.environ["OMP_NUM_THREADS"] == str(len(h.plan.background))
        t_end = time.perf_counter() + 0.1
        while time.perf_counter() < t_end:  # let the load counters move
            pass
    assert iso.get_affinity() == before_aff
    assert iso.get_priority() == before_prio
    rec = h.record
    assert rec["class"] == "background" and rec["affinity_set"] and rec["cpu_model"]
    assert rec["class_cpu_load_pct"] is not None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job object")
def test_cli_child_inherits_class(tmp_path):
    env = dict(os.environ, FIDETYPE_ISOLATION_DIR=str(tmp_path))
    out = tmp_path / "env.json"
    code = ("import os; from fidetype.utils.isolation import get_affinity, get_priority; "
            "print(get_affinity(), get_priority(), os.environ['OMP_NUM_THREADS'])")
    r = subprocess.run([sys.executable, "-m", "fidetype.utils.isolation", "run", "--class", "background",
                        "--env-json", str(out), "--", sys.executable, "-c", code],
                       env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    plan = iso.plan_classes(iso.physical_cores())
    assert str(list(plan.background)) in r.stdout
    assert "below_normal" in r.stdout
    assert out.exists()


def test_gpu_class_uses_background_cpus_at_normal_priority(monkeypatch):
    p = iso.plan_classes(SMT8, 4)
    assert "gpu" in iso.CLASSES
    assert p.cpus("gpu") == p.background
    assert iso._CLASS_PRIORITY["gpu"] == iso.NORMAL_PRIORITY_CLASS and iso._CLASS_NICE["gpu"] == 0
    monkeypatch.delenv(iso.CLASS_ENV, raising=False)
    assert not iso.is_gpu_class()
    monkeypatch.setenv(iso.CLASS_ENV, "background")
    assert not iso.is_gpu_class()
    monkeypatch.setenv(iso.CLASS_ENV, "gpu")
    assert iso.is_gpu_class()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows affinity API")
def test_isolated_gpu_class_keeps_normal_priority(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_ISOLATION_DIR", str(tmp_path))
    orig = iso._get_priority_raw()
    iso._set_priority_raw(iso.BELOW_NORMAL_PRIORITY_CLASS)  # start low: the class must raise it to Normal
    try:
        before_aff = iso.get_affinity()
        assert iso.get_priority() == "below_normal"
        with iso.isolated("gpu") as h:
            assert iso.get_affinity() == list(h.plan.background)
            assert iso.get_priority() == "normal"
            assert iso.is_gpu_class()
            assert os.environ["OMP_NUM_THREADS"] == str(iso.default_threads("gpu", h.plan.background))
        assert iso.get_affinity() == before_aff and iso.get_priority() == "below_normal"
        assert h.record["class"] == "gpu" and not h.record["timing_lock_held"]
    finally:
        iso._set_priority_raw(orig)


def test_gpu_default_threads():
    assert iso.default_threads("gpu", tuple(range(8))) == iso.DEFAULT_GPU_THREADS == 2
    assert iso.default_threads("gpu", (0,)) == 1
    assert iso.default_threads("background", tuple(range(8))) == 8


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job object")
def test_cli_gpu_class_threads_and_slots(tmp_path):
    env = dict(os.environ, FIDETYPE_ISOLATION_DIR=str(tmp_path), HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    code = ("import json, os, time; from fidetype.utils.isolation import get_priority, isolation_dir; "
            "t = time.monotonic()\n"
            "while not list((isolation_dir() / 'jobs').glob('*.json')) and time.monotonic() - t < 10: time.sleep(0.05)\n"
            "jobs = [json.loads(p.read_text()) for p in (isolation_dir() / 'jobs').glob('*.json')]; "
            "print(get_priority(), os.environ['OMP_NUM_THREADS'], [(j['class'], j.get('slots')) for j in jobs])")
    r = subprocess.run([sys.executable, "-m", "fidetype.utils.isolation", "run", "--class", "gpu", "--",
                        sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    n = iso.default_threads("gpu", iso.plan_classes(iso.physical_cores()).background)
    assert r.stdout.split()[0] == "normal" and r.stdout.split()[1] == str(n)
    assert f"('gpu', {n})" in r.stdout


@pytest.mark.skipif(sys.platform != "win32", reason="Windows priority classes")
@pytest.mark.parametrize("cls,expected", [(None, "below_normal"), ("background", "below_normal"), ("gpu", "normal")])
def test_t15_priority_skips_gpu_class(cls, expected):
    """The M4-13 trainer module lowers its priority at import, except in the gpu class (child process, CPU only)."""
    from pathlib import Path

    m413 = Path(__file__).resolve().parents[1] / "experiments" / "2026-11-15-m4-13-long-train"
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import t15; "
            "from fidetype.utils import isolation as iso; "
            "iso._set_priority_raw(iso.NORMAL_PRIORITY_CLASS); t15.below_normal_priority(); print(iso.get_priority())")
    env = {k: v for k, v in os.environ.items() if k != iso.CLASS_ENV}
    env.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
    if cls:
        env[iso.CLASS_ENV] = cls
    r = subprocess.run([sys.executable, "-c", code, str(m413)], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines()[-1] == expected
