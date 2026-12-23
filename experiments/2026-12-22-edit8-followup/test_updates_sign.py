"""Generated sign blocks, published aggregates and synthetic CLI runs only."""
import math
from pathlib import Path
import sys
import tempfile

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare
import control
import inputs
import recipes
import updates_sign as sign
from fidetype.trust.adaptive import GuardedUpdateLoop


def loop(u):
    return u.GuardedUpdateLoop(alpha=.05, delta=.1, n_check=48, ledger=None, ledger_chain="generated")


def proposal(u, worse, better, both, kind):
    g = loop(u)
    g.set_champion("original")
    g.start_session("generated")
    g.new_version("candidate", kind=kind)
    for i in range(48):
        # Unobserved references are wrong on both sides, including distinct predictions.
        truth = u.UNKNOWN if i < both else "a"
        ct = "x" if i < both + worse else "a"
        pt = "y" if i < both or both + worse <= i < both + worse + better else "a"
        g.add_check_item(i, .9, float(ct != truth), truth=truth, text=ct, guard_risk=0.,
                         champion=(.9, float(pt != truth), 0., pt))
    g.recalibrate()
    null = [(-math.inf, "x", 0.)] * 100
    g.check_null_controls(uniform=null, shuffled=null)
    return g.finish_update()


def test_historical_pairs_both_kinds_and_live_default():
    u = sign.original().updates
    assert GuardedUpdateLoop().challenger_test == "noninferiority"
    assert recipes.original().updates.GuardedUpdateLoop is GuardedUpdateLoop
    assert loop(u).challenger_test == "sign" and loop(u).commit_gate.max_guard_risk == 1
    published = compare._published("updates")
    sign.verify_sign(published)
    for run in published.values():
        for row in run["rows"]:
            t = row["challenger_test"]
            w, b = t["worse_only"], t["better_only"]
            kind = "recalibration" if row["kind"] == "recal" else "decoder"
            rec = proposal(u, w, b, t["challenger_wrong"] - w, kind)
            assert rec.challenger_test.to_dict() == t
            p = sum(math.comb(w + b, i) for i in range(w, w + b + 1)) / 2 ** (w + b)
            assert t["p_value"] == pytest.approx(p, abs=1e-12, rel=0)
    for kind in ("decoder", "recalibration"):
        assert proposal(u, 0, 0, 48, kind).challenger_test.p_value == 1
        assert proposal(u, 4, 0, 44, kind).accepted
        assert not proposal(u, 5, 0, 43, kind).accepted
    assert GuardedUpdateLoop().challenger_test == "noninferiority"


@pytest.mark.parametrize("change", [
    dict(method="noninferiority"), dict(p_value=.5), dict(level=.1), dict(worse_only=5),
    dict(n=47), dict(refused=True),
])
def test_reports_must_be_sign(change):
    rows = compare._published("updates")
    rows["s0-oracle"]["rows"][0]["challenger_test"].update(change)
    with pytest.raises(ValueError):
        sign.verify_sign(rows)


@pytest.mark.parametrize("path", [*sign.AMENDMENT, *sign.PINS])
def test_binding(monkeypatch, path):
    before = sign.binding()
    real = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: real(p) + (b" " if p == path else b""))
    if path in sign.PINS:
        with pytest.raises(ValueError, match="registered method"):
            sign.binding()
    else:
        assert sign.binding() != before


@pytest.fixture
def cli(monkeypatch):
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        parent = Path(d)
        previous = parent / "failed"
        previous.mkdir()
        (previous / "runner.lock").touch()
        (previous / "updates-12.json").write_bytes(b"keep the failure")
        (previous / "updates-8.json").write_bytes(b"never read")
        out = parent / sign.OUTPUT
        for name in ("preprint1-audit", "p15-49"):
            marker = parent / "derived" / name / "DONE"
            marker.parent.mkdir(parents=True)
            marker.touch()
        monkeypatch.setattr(control, "output", lambda: previous)
        monkeypatch.setattr(inputs, "ROOT", parent)
        monkeypatch.setattr(control, "available", lambda: (6.5, 32))
        monkeypatch.setattr(control, "set_class_priority", lambda mode: mode == "background")
        monkeypatch.setattr(control.shutil, "disk_usage", lambda _: type("Disk", (), {"free": 3 * control.GIB}))
        calls = []
        monkeypatch.setattr(inputs, "project", lambda *a: (None, None, None, "generated"))
        monkeypatch.setattr(recipes, "decoder", lambda bt, edit: edit)
        original = recipes.original
        rows = compare._published("updates")

        def methods():
            r = original()
            r.k.sha256_file = lambda path: "22" * 32
            r.k.private_mb = lambda: 2047
            r.updates.load_decoders = lambda: {}
            r.replay.make_decode_fn = lambda dec: dec

            def run_one(seed, user, data, edit):
                assert loop(r.updates).challenger_test == "sign"
                calls.append((edit, seed, user))
                return rows[f"s{seed}-{user}"]

            r.updates.run_one = run_one
            return r

        monkeypatch.setattr(recipes, "original", methods)
        yield previous, out, calls, rows
        assert (previous / "updates-12.json").read_bytes() == b"keep the failure"
        assert (previous / "updates-8.json").read_bytes() == b"never read"
        assert set(p.name for p in previous.iterdir()) == {"updates-12.json", "updates-8.json", "runner.lock"}


@pytest.mark.skipif(sys.platform != "win32", reason="registered Windows byte locks")
def test_cli_clean_pair_and_resume(cli, monkeypatch):
    previous, out, calls, _ = cli
    with control.exclusive(previous), pytest.raises(OSError):
        sign.main(["run"])
    assert not out.exists()
    sign.main(["run"])
    assert [x[0] for x in calls] == [12] * 4 + [8] * 4
    report = inputs.read(out / "updates-comparison.json")["payload"][2]
    assert report["reference_passed"] and report["n_decided"] == 16
    sign.main(["run"])
    assert len(calls) == 8
    assert inputs.read(out / "status.json")["state"] == "complete"
    monkeypatch.setattr(sign, "AMENDMENT", sign.AMENDMENT[:-1])
    with pytest.raises(ValueError, match="checkpoint mismatch"):
        sign.main(["run"])
    assert len(calls) == 8


@pytest.mark.skipif(sys.platform != "win32", reason="registered Windows byte locks")
def test_reference_failure_never_opens_edit8(cli):
    _, out, calls, rows = cli
    rows["s0-oracle"]["rows"][0]["check_truth_known"] -= 1
    with pytest.raises(ValueError, match="reference"):
        sign.main(["run"])
    assert [x[0] for x in calls] == [12] * 4
    assert not list(out.glob("updates-8*"))
    (out / "updates-8.json").write_bytes(b"no access allowed")
    with pytest.raises(ValueError, match="reference"):
        sign.main(["run"])
    assert len(calls) == 4 and not (out / "updates-comparison.json").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="registered Windows byte locks")
def test_reject_cached_modern_method_on_edit8(cli):
    _, out, calls, _ = cli
    sign.main(["run"])
    path = out / "updates-8.json"
    payload = inputs.read(path)["payload"]
    payload[2]["s1-oracle"]["rows"][0]["challenger_test"]["method"] = "noninferiority"
    digest = sign.hashlib.sha256(control.encode(payload)).hexdigest()
    control.save(path, dict(payload=payload, sha256=digest))
    with pytest.raises(ValueError, match="sign report"):
        sign.main(["run"])
    assert len(calls) == 8


@pytest.mark.skipif(sys.platform != "win32", reason="registered Windows byte locks")
def test_admission_and_prior_work_before_projection(cli, monkeypatch):
    _, out, calls, _ = cli
    monkeypatch.setattr(inputs, "project", lambda *a: pytest.fail("premature projection"))
    monkeypatch.setattr(control, "available", lambda: (6.49, 32))
    with pytest.raises(ValueError, match="admission"):
        sign.main(["run"])
    assert inputs.read(out / "status.json")["state"] == "low-memory"
    monkeypatch.setattr(control, "available", lambda: (6.5, 32))
    monkeypatch.setattr(inputs, "ROOT", out)
    with pytest.raises(ValueError, match="prior work"):
        sign.main(["run"])
    assert not calls
