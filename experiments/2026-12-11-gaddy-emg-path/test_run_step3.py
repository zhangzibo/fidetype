"""CPU tests of the P19-09 step-3 adapter (run_step3.py). Synthetic data only.

Covers: ModelG loads an F1g best.pt (as gpu_frontend.py writes it) and gives the same log-probs as the network;
a wrong checkpoint is refused; the step-3 guard rule (never commit at risk 1.0; floor failure -> commit nothing);
the C1 margin; the floor-failure report; the frozen check before the test run; the refusal without a matching
pre-registration hash.
Run: OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 <torch-python> -I -m pytest -q test_run_step3.py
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
import run_step3 as S  # noqa: E402
from gpu_frontend import FrontEndG  # noqa: E402

CFG = {"d": 16, "stride": 4, "conv_dilations": [1, 2], "transformer_layers": 1, "heads": 2, "ff": 32, "dropout": 0.1}
SESS = ["g1/s1", "g1/s2"]


def _write_best(path: Path, epoch: int = 7) -> FrontEndG:
    torch.manual_seed(0)
    net = FrontEndG(SESS, **CFG)
    stats = {s: (np.full(112, 0.5, np.float32).tolist(), np.full(112, 2.0, np.float32).tolist()) for s in SESS}
    torch.save({"model": net.state_dict(), "sessions": SESS, "epoch": epoch, "dev_per": 0.42, "model_config": CFG,
                "norm_stats": stats}, path)
    return net.eval()


def test_modelg_matches_network(tmp_path):
    ref = _write_best(tmp_path / "best.pt")
    m = S.ModelG(tmp_path / "best.pt")
    assert (m.epoch, m.dev_per) == (7, 0.42)
    assert not m.net.training
    rng = np.random.default_rng(0)
    raw = rng.normal(size=(123, 112)).astype(np.float32)
    nf = m.norm(raw, "g1/s2")
    np.testing.assert_allclose(nf, (raw - 0.5) / 2.0, rtol=1e-6)
    lp = m.log_probs(nf, "g1/s2")
    with torch.no_grad():
        want, ol = ref(torch.from_numpy(nf)[None], torch.tensor([123]), torch.tensor([1]), torch.tensor([0]))
    assert lp.shape == (int(ol[0]), 41) == (31, 41)
    np.testing.assert_allclose(lp, want[0, : ol[0]].numpy(), atol=1e-5)
    np.testing.assert_allclose(np.exp(lp).sum(-1), 1.0, atol=1e-4)


def test_modelg_short_and_empty_input(tmp_path):
    _write_best(tmp_path / "best.pt")
    m = S.ModelG(tmp_path / "best.pt")
    for n in (0, 1, 4):
        lp = m.log_probs(np.zeros((n, 112), np.float32), "g1/s1")
        assert lp.shape[0] >= 1 and np.isfinite(lp).all()


def test_modelg_refuses_wrong_checkpoint(tmp_path):
    torch.save({"model": {}, "sessions": SESS, "epoch": 1, "dev_per": 0.5,
                "norm_stats": {}}, tmp_path / "f1c.pt")  # no model_config: an F1c-style best.pt
    with pytest.raises(ValueError, match="model_config"):
        S.ModelG(tmp_path / "f1c.pt")
    net = _write_best(tmp_path / "best.pt")
    st = torch.load(tmp_path / "best.pt", weights_only=False)
    st["model_config"] = {**CFG, "transformer_layers": 2}
    torch.save(st, tmp_path / "bad.pt")
    with pytest.raises(RuntimeError):
        S.ModelG(tmp_path / "bad.pt")
    assert net is not None


def test_decide_never_commits_at_risk_one():
    assert S.decide("a b", 0.3, 0.5) == "commit"
    assert S.decide("a b", 0.5, 0.5) == "commit"
    assert S.decide("a b", 0.6, 0.5) == "withhold"
    assert S.decide("a b", 1.0, 1.0) == "withhold"
    assert S.decide("", 0.1, 0.5) == "withhold"
    assert S.decide("a b", 0.1, None) == "withhold"


def test_fit_tau_smallest_risk_reaching_floor():
    risks = [0.1, 0.2, 0.3, 0.4, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0]
    tau, ff = S.fit_tau(risks, [True] * 10, floor=0.2)  # need 2 of 10
    assert (tau, ff) == (0.2, False)
    tau, ff = S.fit_tau(risks, [True] * 10, floor=0.5)  # need 5 of 10: 5 below 1.0
    assert (tau, ff) == (0.5, False)


def test_fit_tau_counts_all_recordings_and_skips_empty_text():
    risks = [0.1, 0.2, 0.3, 1.0, 1.0]
    nonempty = [False, True, True, True, True]  # the 0.1 item has an empty text: it never commits
    tau, ff = S.fit_tau(risks, nonempty, floor=0.4)  # need ceil(0.4 * 5) = 2 commits of 5
    assert (tau, ff) == (0.3, False)


def test_fit_tau_floor_failure_when_floor_needs_risk_one():
    risks = [0.2] + [1.0] * 9
    tau, ff = S.fit_tau(risks, [True] * 10, floor=0.2)  # need 2; only 1 below 1.0
    assert tau is None and ff is True
    assert all(S.decide("x", r, tau) == "withhold" for r in risks)
    # the step-2 rule would give tau = 1.0 here (degenerate): the step-3 rule refuses it
    tau, ff = S.fit_tau([1.0] * 10, [True] * 10)
    assert tau is None and ff is True


def test_commit_report_floor_failure():
    items = [{"ref": "a b", "hyp": "a b", "action": "withhold"}, {"ref": "c", "hyp": "d", "action": "withhold"}]
    cs = S.commit_report(items, floor_failure=True)
    assert cs["commits"] == 0 and cs["coverage"] == 0.0
    assert cs["sentence_precision"] is None and cs["no_commits"] is True and cs["floor_failure"] is True
    items[0]["action"] = "commit"
    cs = S.commit_report(items, floor_failure=False)
    assert cs["commits"] == 1 and cs["sentence_precision"] == 1.0 and cs["sentence_precision_lower95"] == 0.05
    assert cs["no_commits"] is False
    with pytest.raises(AssertionError):
        S.commit_report(items, floor_failure=True)  # a floor failure must never commit


def test_check_tau():
    S.check_tau(0.4, False)
    S.check_tau(None, True)
    with pytest.raises(AssertionError):
        S.check_tau(None, False)
    with pytest.raises(AssertionError):
        S.check_tau(0.4, True)


class _StubModel:
    def log_probs(self, nf, sess):
        return np.zeros((3, 41), np.float32)


def test_run_one_withholds_at_risk_one_with_stub_decoder():
    dec = lambda lp: [{"text": "a b", "score": 0.0}]  # noqa: E731
    one = lambda nb: 1.0  # noqa: E731
    low = lambda nb: 0.2  # noqa: E731
    r = S.run_one(dec, _StubModel(), np.zeros((10, 112)), "g1/s1", 1.0, risk_fn=one)
    assert r == {"text": "a b", "action": "withhold", "risk": 1.0}  # even with tau 1.0
    assert S.run_one(dec, _StubModel(), np.zeros((10, 112)), "g1/s1", 0.5, risk_fn=low)["action"] == "commit"
    assert S.run_one(dec, _StubModel(), np.zeros((10, 112)), "g1/s1", None, risk_fn=low)["action"] == "withhold"
    empty = S.run_one(lambda lp: [], _StubModel(), np.zeros((10, 112)), "g1/s1", 0.5, risk_fn=low)
    assert empty == {"text": "", "action": "withhold", "risk": 1.0}  # empty n-best: risk 1.0, no risk_fn call


def test_start_lock(tmp_path):
    code = {"run_step3.py": "a" * 64}
    rec = S.lock_check_and_write(tmp_path, "f" * 64, code, resume=False)
    lock = tmp_path / S.LOCK_NAME
    assert lock.exists() and rec["frozen_json_sha256"] == "f" * 64 and rec["code_sha256"] == code and rec["started"]
    with pytest.raises(SystemExit, match="scored once"):
        S.lock_check_and_write(tmp_path, "f" * 64, code, resume=False)
    with pytest.raises(SystemExit, match="changed"):
        S.lock_check_and_write(tmp_path, "e" * 64, code, resume=True)
    with pytest.raises(SystemExit, match="changed"):
        S.lock_check_and_write(tmp_path, "f" * 64, {"run_step3.py": "b" * 64}, resume=True)
    rec = S.lock_check_and_write(tmp_path, "f" * 64, code, resume=True)
    assert len(rec["resumed"]) == 1
    with pytest.raises(SystemExit, match="nothing to resume"):
        S.lock_check_and_write(tmp_path / "new", "f" * 64, code, resume=True)


def test_test_stage_writes_lock_before_any_decode(tmp_path, monkeypatch):
    """The lock exists before the data loader is called; a second start is refused."""
    _write_best(tmp_path / "best.pt")
    m = S.ModelG(tmp_path / "best.pt")
    sha = S.sha256_file(tmp_path / "best.pt")
    monkeypatch.setattr(S, "FROZEN_CODE", {"x.py": tmp_path / "best.pt"})
    monkeypatch.setattr(S, "LOCK_CODE", {"x.py": tmp_path / "best.pt"})
    fz = tmp_path / "frozen.json"
    fz.write_text(json.dumps({"front_end": "F1g", "front_end_epoch": 7, "best_pt_sha256": sha,
                              "preregistration_sha256": "p", "code_sha256": {"x.py": sha}, "tau": 0.4,
                              "floor_failure": False, "lm_weight": 1.0, "word_bonus": 0.0}), encoding="utf-8")
    import fidetype.data.gaddy_emg as G

    def boom(*a, **k):
        assert (tmp_path / "res" / S.LOCK_NAME).exists()
        raise RuntimeError("decode reached")

    monkeypatch.setattr(G, "discover", boom)
    a = type("A", (), {"root": "r", "split_file": "s"})()
    with pytest.raises(RuntimeError, match="decode reached"):
        S.stage_test(a, {}, m, [], sha, res_dir=tmp_path / "res", out=tmp_path / "out", prereg_sha="p",
                     frozen_path=fz)
    with pytest.raises(SystemExit, match="scored once"):
        S.stage_test(a, {}, m, [], sha, res_dir=tmp_path / "res", out=tmp_path / "out", prereg_sha="p",
                     frozen_path=fz)


def test_criteria_c1_margin_and_c5():
    text_ok = {"wer": 0.9, "wer_ci95": [0.85, 0.95]}
    w_ok = {"zeroed": 0.97, "noise": 1.0}
    c = S.criteria(0.40, 0.90, [0.051, 0.6], text_ok, 0.1, w_ok, False)
    assert c == {"C1_front_end_time_course": True, "C2_wer_below_1": True, "C3_lm_share_below_0_25": True,
                 "C4_guard_withholds_95pct_signal_free": True, "C5_commit_precision": "reported"}
    c = S.criteria(0.40, 0.90, [0.049, 0.6], {"wer": 0.98, "wer_ci95": [0.95, 1.01]}, 0.3,
                   {"zeroed": 0.94, "noise": 1.0}, True)
    assert c["C1_front_end_time_course"] is False  # step-2 rule (lower bound > 0) would pass
    assert c["C2_wer_below_1"] is False and c["C3_lm_share_below_0_25"] is False
    assert c["C4_guard_withholds_95pct_signal_free"] is False and c["C5_commit_precision"] == "floor failure"
    assert S.criteria(0.4, 0.9, [0.1, 0.2], text_ok, None, w_ok, False)["C3_lm_share_below_0_25"] is None


def test_check_frozen(tmp_path):
    _write_best(tmp_path / "best.pt")
    m = S.ModelG(tmp_path / "best.pt")
    sha = S.sha256_file(tmp_path / "best.pt")
    code = {"run_step3.py": "1" * 64, "src/fidetype/trust/": "2" * 64}
    ok = {"front_end": "F1g", "front_end_epoch": 7, "best_pt_sha256": sha, "preregistration_sha256": "p",
          "code_sha256": dict(code), "tau": 0.4, "floor_failure": False}
    S.check_frozen(ok, m, sha, "p", code)
    for change, msg in (({"front_end_epoch": 50}, "epoch"), ({"front_end": None}, "epoch"),
                        ({"best_pt_sha256": "0" * 64}, "best.pt changed"),
                        ({"preregistration_sha256": "q"}, "preregistration"),
                        ({"code_sha256": None}, "freeze-code"),
                        ({"code_sha256": {"run_step3.py": "1" * 64}}, "freeze-code"),
                        ({"code_sha256": {**code, "src/fidetype/trust/": "3" * 64}}, "trust")):
        with pytest.raises(SystemExit, match=msg):
            S.check_frozen({**ok, **change}, m, sha, "p", code)
    with pytest.raises(AssertionError):
        S.check_frozen({**ok, "tau": None}, m, sha, "p", code)


def test_code_hashes_tree(tmp_path):
    (tmp_path / "pkg" / "__pycache__").mkdir(parents=True)
    (tmp_path / "pkg" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "pkg" / "__pycache__" / "a.cpython.pyc").write_bytes(b"junk")
    h1 = S.code_hashes({"pkg/": tmp_path / "pkg", "a.py": tmp_path / "pkg" / "a.py"})
    (tmp_path / "pkg" / "__pycache__" / "a.cpython.pyc").write_bytes(b"other")
    assert S.code_hashes({"pkg/": tmp_path / "pkg", "a.py": tmp_path / "pkg" / "a.py"}) == h1
    (tmp_path / "pkg" / "b.py").write_text("y = 2\n", encoding="utf-8")
    assert S.code_hashes({"pkg/": tmp_path / "pkg"})["pkg/"] != h1["pkg/"]
    assert set(S.FROZEN_CODE) == {"run_step3.py", "run_pipeline.py", "src/fidetype/trust/",
                                  "src/fidetype/pretrained/textdec.py"}
    assert all(p.exists() for p in S.FROZEN_CODE.values()) and all(p.exists() for p in S.LOCK_CODE.values())


def test_freeze_code_adds_hashes_without_changing_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "FROZEN_CODE", {"a.py": tmp_path / "a.py"})
    (tmp_path / "a.py").write_text("x\n", encoding="utf-8")
    sel = {"front_end": "F1g", "tau": 0.44, "floor_failure": False, "lm_weight": 2.0, "settings": {"s": 1}}
    (tmp_path / "frozen.json").write_text(json.dumps(sel), encoding="utf-8")
    (tmp_path / "dev-selection.json").write_text(json.dumps({"frozen": {}, "grid": [1]}), encoding="utf-8")
    fz = S.stage_freeze_code(out=tmp_path, res_dir=tmp_path)
    assert {k: fz[k] for k in sel} == sel and fz["code_sha256"] == {"a.py": S.sha256_file(tmp_path / "a.py")}
    ds = json.loads((tmp_path / "dev-selection.json").read_text(encoding="utf-8"))
    assert ds["grid"] == [1] and ds["frozen"]["code_sha256"] == fz["code_sha256"] and "settings" not in ds["frozen"]
    (tmp_path / S.LOCK_NAME).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="no longer change"):
        S.stage_freeze_code(out=tmp_path, res_dir=tmp_path)


def test_test_stage_refuses_second_run(tmp_path):
    (tmp_path / "test-results.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="scored once"):
        S.stage_test(None, {}, None, [], "", split="test", res_dir=tmp_path, out=tmp_path)


def test_main_refuses_without_matching_prereg(monkeypatch):
    monkeypatch.setattr(S, "prereg_check", lambda: (False, "changed"))
    assert S.main(["--stage", "dev"]) == 2


def test_main_refuses_gpu_visible(monkeypatch):
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "0")
    assert S.main(["--stage", "dev"]) == 2


def test_preregistration_step3_is_frozen():
    ok, digest = S.prereg_check()
    assert ok, digest
    assert digest.startswith("cadb2a13") and digest.endswith("41ec")
