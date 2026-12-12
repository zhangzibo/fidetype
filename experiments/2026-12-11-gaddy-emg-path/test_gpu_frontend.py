"""CPU tests of the P19-09 GPU front-end runner (gpu_frontend.py) and its launcher checks. Synthetic data only.

Covers: the output length rule of F1g for each stride (CTC input lengths must equal the real output length);
the masking schedule (the stall-check fix: no time masking before ``mask_start_epoch``); the config values that
the stall check fixed; and the job contract on a tiny synthetic data set: pause -> exit 3 with a checkpoint,
resume -> DONE, the hard cap -> DONE with ``capped``, a changed config -> refuse, no GPU -> refuse, test rows
never loaded.
Run: OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 <torch-python> -I -m pytest -q test_gpu_frontend.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gpu_frontend as G  # noqa: E402
from frontend import SYMBOLS  # noqa: E402

CFG = json.loads((HERE / "config-gpu.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("stride", [1, 2, 4])
def test_out_len_matches_model_output(stride):
    torch.manual_seed(0)
    m = G.FrontEndG(["g/s"], d=16, stride=stride, conv_dilations=(1,), transformer_layers=1, heads=2, ff=32)
    m.eval()
    lens = torch.tensor([37, 20, 9])
    x = torch.randn(3, 37, 112)
    lp, ol = m(x, lens, torch.zeros(3, dtype=torch.long), torch.zeros(3, dtype=torch.long))
    assert lp.shape[1] == int(m.out_len(torch.tensor([37]))[0])
    for n, o in zip(lens.tolist(), ol.tolist()):
        want = n
        for _ in range({1: 0, 2: 1, 4: 2}[stride]):
            want = len(range(0, want, 2))  # conv k=5, pad 2, stride 2: ceil(n / 2)
        assert o == want
    assert torch.allclose(lp.exp().sum(-1), torch.ones(lp.shape[:2]), atol=1e-4)


@pytest.mark.parametrize("stride", [1, 2, 4])
@pytest.mark.parametrize("n", [29, 30, 31, 32, 100, 101])
def test_padding_does_not_change_valid_output(stride, n):
    torch.manual_seed(0)
    m = G.FrontEndG(["g/s"], d=16, stride=stride, conv_dilations=(1, 2), transformer_layers=1, heads=2, ff=32,
                    dropout=0.0)
    m.eval()
    z = torch.zeros(1, dtype=torch.long)
    x = torch.randn(1, n, 112)
    lp1, ol1 = m(x, torch.tensor([n]), z, z)
    xp = torch.cat([x, torch.randn(1, 40, 112)], 1)  # non-zero padding: the model must mask it
    lp2, ol2 = m(xp, torch.tensor([n]), z, z)
    k = int(ol1[0])
    # padded frames are zeroed before each strided conv and after it, the blocks mask, the attention ignores
    # padded keys: the valid output does not depend on the padding
    assert int(ol2[0]) == k
    assert torch.allclose(lp1[0, :k], lp2[0, :k], atol=1e-5)


def test_collate_pads_to_multiple_of_64():
    rng = np.random.default_rng(0)
    b = [{"id": "a", "n_frames": 70, "symbols": "ab", "group": "g", "session": "s", "mode": "silent"},
         {"id": "b", "n_frames": 65, "symbols": "c", "group": "g", "session": "s", "mode": "voiced"}]
    feats = {"a": rng.standard_normal((70, 112)).astype(np.float32), "b": rng.standard_normal((65, 112)).astype(np.float32)}
    x, lens, sess, mode, tg, tl = G.collate(b, feats, {"g/s": 0})
    assert x.shape == (2, 128, 112) and lens.tolist() == [70, 65]
    assert float(x[0, 70:].abs().sum()) == 0.0 and float(x[1, 65:].abs().sum()) == 0.0


def test_prereg_check(tmp_path):
    import hashlib

    p = tmp_path / "pre.md"
    p.write_bytes(b"line one\r\nline two\r\n")
    side = tmp_path / "pre.md.sha256"
    assert G.prereg_check(p)[0] is False  # no sidecar
    side.write_text(hashlib.sha256(b"line one\nline two\n").hexdigest() + "  pre.md\n# comment\n", encoding="utf-8")
    assert G.prereg_check(p) == (True, hashlib.sha256(b"line one\nline two\n").hexdigest())  # CRLF -> LF
    p.write_bytes(b"line one\nline 2\n")
    ok, why = G.prereg_check(p)
    assert not ok and "changed after the freeze" in why


def test_real_run_refuses_without_matching_prereg(tmp_path, monkeypatch):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    monkeypatch.setattr(G, "prereg_check", lambda *a: (False, "test mismatch"))
    assert G.main(["--config", str(c), "--out", str(tmp_path / "o"), "--run", str(tmp_path / "w"),
                   "--targets", str(t)]) == G.EXIT_REFUSED
    assert not (tmp_path / "o").exists()


def test_config_carries_the_stall_fix():
    t, m = CFG["train"], CFG["model"]
    assert m["dropout"] <= 0.1  # F1c used 0.2 in every block plus input and output (stall check)
    assert t["mask_start_epoch"] > 1  # no time masking in the first epochs
    assert m["stride"] == 4  # stall check: the 50 Hz variant stayed on the plateau (M3)
    assert CFG["budget"]["cap_hours"] == 5.5
    assert 0 < CFG["budget"]["ckpt_minutes"] <= 5
    assert t["curriculum_epochs"] >= 1 and t["curriculum_max_frames"] == 800  # stall check: <= 8 s first


def test_curriculum_items():
    rows = [{"n_frames": n} for n in (100, 800, 801, 5000)]
    assert [r["n_frames"] for r in G.curriculum_items(rows, 800)] == [100, 800]
    with pytest.raises(ValueError):
        G.curriculum_items(rows, 50)


def test_lr_schedule():
    assert G.lr_lambda(0, 10, 100) == pytest.approx(0.1, rel=1e-3)
    assert G.lr_lambda(9, 10, 100) == pytest.approx(0.5 * (1 + np.cos(np.pi * 0.09)), rel=1e-6)
    assert G.lr_lambda(100, 10, 100) == pytest.approx(0.0, abs=1e-12)


# --- end-to-end on synthetic data ---------------------------------------------------------------

def make_world(tmp: Path, n_train: int = 12, n_dev: int = 4) -> Path:
    rng = np.random.default_rng(0)
    rows = []
    letters = SYMBOLS[2:]
    for split, n in (("train", n_train), ("dev", n_dev), ("test", 3)):
        for i in range(n):
            T = int(rng.integers(60, 120))
            p = tmp / "feat" / f"{split}_{i}.npy"
            p.parent.mkdir(parents=True, exist_ok=True)
            np.save(p, rng.standard_normal((T, 112)).astype(np.float32))
            sym = "".join(letters[int(k)] for k in rng.integers(0, len(letters), 6)) + " " + "".join(
                letters[int(k)] for k in rng.integers(0, len(letters), 5))
            sess = "1-1_silent" if i % 2 else "1-2_silent"
            rows.append({"id": f"{split}_{i}", "split": split, "group": "silent_parallel", "session": sess,
                         "mode": "silent" if i % 3 else "voiced", "path": str(p), "n_frames": T, "symbols": sym})
    t = tmp / "targets.jsonl"
    t.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return t


def make_cfg(tmp: Path, **over) -> Path:
    cfg = json.loads(json.dumps(CFG))
    cfg["dry_run"].update({"n_train": 12, "n_dev": 4, "epochs": 3, "cap_hours": 1.0, "ckpt_minutes": 0.0})
    for k, v in over.items():
        cfg["dry_run"][k] = v
    p = tmp / "cfg.json"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return p


def run(tmp: Path, cfg: Path, targets: Path) -> int:
    return G.main(["--dry-run", "--config", str(cfg), "--out", str(tmp / "out"), "--run", str(tmp / "w"),
                   "--targets", str(targets)])


def metrics(tmp: Path) -> list[dict]:
    return [json.loads(l) for l in (tmp / "out" / "metrics.jsonl").read_text(encoding="utf-8").splitlines()]


def test_pause_resume_done(tmp_path):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "pause").write_text("", encoding="utf-8")
    assert run(tmp_path, c, t) == G.EXIT_PAUSED
    assert (tmp_path / "w" / "ckpt.pt").exists() and not (tmp_path / "out" / "DONE").exists()
    assert [m["epoch"] for m in metrics(tmp_path)] == [1]
    (tmp_path / "out" / "pause").unlink()
    assert run(tmp_path, c, t) == G.EXIT_DONE
    assert [m["epoch"] for m in metrics(tmp_path)] == [1, 2, 3]
    s = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert s["epochs"] == 3 and not s["capped"] and s["best_epoch"] >= 1 and "dev_per_timeshuffled" in s
    assert "resumed after epoch 1" in (tmp_path / "out" / "run.log").read_text(encoding="utf-8")
    assert run(tmp_path, c, t) == G.EXIT_REFUSED  # DONE exists


def test_resume_equals_uninterrupted(tmp_path):
    t = make_world(tmp_path)
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    ca, cb = make_cfg(a), make_cfg(b)
    assert run(a, ca, t) == G.EXIT_DONE
    (b / "out").mkdir()
    (b / "out" / "pause").write_text("", encoding="utf-8")
    assert run(b, cb, t) == G.EXIT_PAUSED
    (b / "out" / "pause").unlink()
    assert run(b, cb, t) == G.EXIT_DONE
    ma = [(m["epoch"], m["train_ctc"], m["dev_per_greedy"]) for m in metrics(a)]
    mb = [(m["epoch"], m["train_ctc"], m["dev_per_greedy"]) for m in metrics(b)]
    assert ma == mb


def test_cap_stops_with_done(tmp_path):
    t, c = make_world(tmp_path), make_cfg(tmp_path, cap_hours=0.0)
    assert run(tmp_path, c, t) == G.EXIT_DONE
    s = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert s["capped"] and s["epochs"] == 0


def test_changed_config_refuses_resume(tmp_path):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "pause").write_text("", encoding="utf-8")
    assert run(tmp_path, c, t) == G.EXIT_PAUSED
    (tmp_path / "out" / "pause").unlink()
    cfg = json.loads(c.read_text(encoding="utf-8"))
    cfg["dry_run"]["model"]["d"] = 48
    c.write_text(json.dumps(cfg), encoding="utf-8")
    assert run(tmp_path, c, t) == G.EXIT_REFUSED


def test_no_gpu_refuses_real_run(tmp_path):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    assert not torch.cuda.is_available()
    assert G.main(["--config", str(c), "--out", str(tmp_path / "o"), "--run", str(tmp_path / "w"),
                   "--targets", str(t)]) == G.EXIT_REFUSED
    assert not (tmp_path / "o").exists()


def test_masking_starts_at_configured_epoch(tmp_path, monkeypatch):
    t, c = make_world(tmp_path), make_cfg(tmp_path, mask_start_epoch=3)
    calls = []
    real = G.collate

    def spy(b, feats, idx, rng=None, *a, **k):
        if a:  # training calls pass the mask settings; evaluation calls do not
            calls.append(rng is not None)
        return real(b, feats, idx, rng, *a, **k)

    monkeypatch.setattr(G, "collate", spy)
    assert run(tmp_path, c, t) == G.EXIT_DONE
    per_epoch = len(calls) // 3
    assert per_epoch >= 1 and len(calls) == 3 * per_epoch
    assert calls == [False] * (2 * per_epoch) + [True] * per_epoch


def test_test_split_never_loaded(tmp_path, monkeypatch):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    seen = []
    real = np.load

    def spy(path, *a, **k):
        seen.append(str(path))
        return real(path, *a, **k)

    monkeypatch.setattr(G.np, "load", spy)
    assert run(tmp_path, c, t) == G.EXIT_DONE
    assert seen and not any("test_" in Path(p).name for p in seen)


def test_launcher_preflight(tmp_path):
    import launch_gpu as L

    assert L.OUT.name == "gpu-f1g"
    assert L.preflight(tmp_path) == (0, "") or "another GPU job" in L.preflight(tmp_path)[1]
    (tmp_path / "pause").write_text("", encoding="utf-8")
    assert L.preflight(tmp_path)[0] == 2
    (tmp_path / "pause").unlink()
    (tmp_path / "DONE").write_text("{}", encoding="utf-8")
    assert L.preflight(tmp_path)[0] == 2


def test_curriculum_uses_short_items_first(tmp_path, monkeypatch):
    t, c = make_world(tmp_path), make_cfg(tmp_path, curriculum_epochs=2, curriculum_max_frames=90)
    longest = []
    real = G.collate

    def spy(b, feats, idx, rng=None, *a, **k):
        if a:  # training call
            longest.append(max(r["n_frames"] for r in b))
        return real(b, feats, idx, rng, *a, **k)

    monkeypatch.setattr(G, "collate", spy)
    assert run(tmp_path, c, t) == G.EXIT_DONE
    log = (tmp_path / "out" / "run.log").read_text(encoding="utf-8")
    assert "curriculum: epochs 1-2" in log
    n_short = sum(1 for m in longest if m <= 90)
    assert longest[:n_short] == [m for m in longest if m <= 90][:n_short]
    assert max(longest) > 90  # epoch 3 adds the long recordings
    i_first_long = next(i for i, m in enumerate(longest) if m > 90)
    assert i_first_long >= 2  # at least one batch per curriculum epoch came first
    assert all(m <= 90 for m in longest[:i_first_long])


def test_resume_drops_metrics_after_checkpoint(tmp_path):
    t, c = make_world(tmp_path), make_cfg(tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "pause").write_text("", encoding="utf-8")
    assert run(tmp_path, c, t) == G.EXIT_PAUSED
    (tmp_path / "out" / "pause").unlink()
    with open(tmp_path / "out" / "metrics.jsonl", "a", encoding="utf-8") as fh:  # a line of lost work
        fh.write(json.dumps({"epoch": 2, "train_ctc": -1.0, "dev_per_greedy": -1.0}) + "\n")
    assert run(tmp_path, c, t) == G.EXIT_DONE
    m = metrics(tmp_path)
    assert [x["epoch"] for x in m] == [1, 2, 3] and all(x["train_ctc"] >= 0 for x in m)


def test_ckpt_written_with_every_best(tmp_path, monkeypatch):
    t, c = make_world(tmp_path), make_cfg(tmp_path, ckpt_minutes=999.0)
    saved = []
    real = G.Runner.save

    def spy(self, path, obj):
        saved.append((path.name, obj.get("epoch")))
        return real(self, path, obj)

    monkeypatch.setattr(G.Runner, "save", spy)
    assert run(tmp_path, c, t) == G.EXIT_DONE
    bests = [e for n, e in saved if n == "best.pt"]
    ckpts = {e for n, e in saved if n == "ckpt.pt"}
    assert bests and all(e in ckpts for e in bests)


def test_launcher_data_root_check(tmp_path):
    import launch_gpu as L

    assert L.data_root_check(tmp_path, tmp_path) == (0, "")
    other = tmp_path / "other"
    other.mkdir()
    assert L.data_root_check(other, tmp_path)[0] == 2


def test_pause_jobs_entry_matches_runner_log_lines():
    import re

    jobs = json.loads((HERE.parents[1] / "tools" / "gpu_queue" / "pause_jobs.json").read_text(encoding="utf-8"))["jobs"]
    j = next(x for x in jobs if x["id"] == "p19-09-gaddy-f1g")
    src = (HERE / "gpu_frontend.py").read_text(encoding="utf-8")
    assert re.search(re.escape(j["start_pattern"].strip()), 'device cuda, params 123, sessions 24')
    assert "device {self.dev}, params" in src
    assert re.search(j["paused_pattern"], "pause file found: checkpoint after epoch 3, exit 3")
    assert "file found: checkpoint after epoch" in src


def test_preregistration_is_frozen():
    ok, why = G.prereg_check()
    assert ok, why
