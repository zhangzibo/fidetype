"""Generated fixtures and a read-only historical SDK. No real calibration draws."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("esrank", Path(__file__).with_name("run.py"))
es = importlib.util.module_from_spec(spec)
spec.loader.exec_module(es)


def test_rank_ties_and_required_repeats():
    groups = [[0]*20 for _ in range(500)]
    groups[:3] = [[1]*20, [2]*20, [0, 2]*10]
    out = es.rank([1]*20, groups)
    assert out["ties"] == 2 and out["above"] == 1 and out["p"] == 4/501 and out["identity"]
    assert es.rank([0]*20, groups)["p"] == 1
    groups[-1].pop()
    with pytest.raises(ValueError):
        es.rank([1]*20, groups)


def test_random_groups_fixed_across_draws():
    api = es.definitions()
    users = np.repeat(np.arange(8), 9)
    truth = [f"x{i}" for i in range(len(users))]
    comm = np.arange(len(users)) % 4 != 0
    right = comm & (np.arange(len(users)) % 2 == 1)
    base = dict(comm=comm, right=right, top1=[s if b else "no" for s, b in zip(truth, right)])
    data = SimpleNamespace(users=users, truths=truth)
    rng = np.random.default_rng([20261201, 19, 2, 2])
    ug = api.shuffled_groups(users, comm, rng)
    result = list(es.draws(api, data, base, "SL", "NWr", 19, 20))
    for texts, y in result:
        expected = api.null_labels("NW", right, comm, ug, rng)
        assert np.array_equal(y, expected)
        assert texts == api.build_texts(truth, base["top1"], comm, right, expected, users, rng)
        assert np.array_equal(np.bincount(ug[y]), np.bincount(ug[right]))
    assert len(result) == 20 and len({y.tobytes() for _, y in result}) > 1


def checkpoint_row(draw, refused=False):
    flags = {name: "-"*300 for name in ("uniform", "shuffled", "user")}
    evidence = dict(ltt_flags="W" + "O-"*229, ltt_commits=1, ltt_wrong=1, n_ltt=459)
    record = dict(draw=draw, flags=flags, controls={k: [0, 300] for k in flags})
    if refused:
        flags["user"] = "C"*16 + "-"*284
        record["controls"]["user"] = [16, 300]
        return dict(**record, status="refused", certified=False, ltt_commits=0, pre_refusal=evidence)
    return dict(**record, status="guard", **evidence)


def test_reject_damaged_control_record():
    record = checkpoint_row(1)
    es.validate(record)
    record["flags"]["user"] = "C"*300
    with pytest.raises(ValueError):
        es.validate(record)


def reload_rows(tmp_path, rows):
    f = tmp_path / "S-21.json"
    es.write(f, dict(key=["stamp", "S", "NWr", 21], rows=rows))
    return es.checked(f, "stamp", "S", "NWr", 21, 20)


@pytest.mark.parametrize("change", [
    {"ltt_commits": 459}, {"ltt_wrong": 0}, {"ltt_flags": "C" + "-"*458},
    {"ltt_flags": "W"*458}, {"ltt_flags": "?" + "-"*458}, {"draw": 2},
])
def test_resume_rejects_altered_rank_inputs(tmp_path, change):
    rows = [checkpoint_row(i) for i in es.SEEDS]
    assert sum(row["ltt_commits"] for row in reload_rows(tmp_path, rows)) == 20
    rows[0].update(change)
    with pytest.raises(ValueError):
        reload_rows(tmp_path, rows)


def test_missing_or_duplicated_draw(tmp_path):
    rows = [checkpoint_row(i) for i in es.SEEDS]
    for damaged in (rows[:-1], rows[:-1] + [rows[0]], rows[::-1]):
        with pytest.raises(ValueError):
            reload_rows(tmp_path, damaged)


def test_refusal_recovery_and_boundary(tmp_path):
    rows = [checkpoint_row(i, refused=i == 3) for i in es.SEEDS]
    recovered = reload_rows(tmp_path, rows)
    assert sum(row["ltt_commits"] for row in recovered) == 19
    assert recovered[2]["pre_refusal"]["ltt_wrong"] == 1
    rows[2]["pre_refusal"]["ltt_wrong"] = 0
    with pytest.raises(ValueError, match="LTT counts"):
        reload_rows(tmp_path, rows)
    rows[2] = checkpoint_row(3, refused=True)
    rows[2]["ltt_commits"] = 1
    with pytest.raises(ValueError, match="refusal rank"):
        reload_rows(tmp_path, rows)
    rows[2] = checkpoint_row(3, refused=True)
    rows[2]["flags"]["user"] = "C"*15 + "-"*285
    rows[2]["controls"]["user"] = [15, 300]
    with pytest.raises(ValueError, match="control verdict"):
        reload_rows(tmp_path, rows)


@pytest.fixture(scope="module")
def sdk():
    es.snapshot()
    import fidetype.trust as ft
    return ft


def test_post_gate_flags_survive_refusal(sdk, monkeypatch):
    from fidetype.trust import dropin as d

    inputs = [object() for _ in range(1224)]
    data = SimpleNamespace(cal=range(1224), W=SimpleNamespace(get=inputs.__getitem__))
    cache = SimpleNamespace()
    guard = object.__new__(d.TrustGuard)
    actions = iter([("commit", "a"), ("commit", "b"), ("offer", None)] + [("withhold", None)]*456)

    def quiet(self, x):
        action, text = next(actions)
        return SimpleNamespace(action=action, text=text, commit_unit="sentence")

    monkeypatch.setattr(d.TrustGuard, "_decide_quiet", quiet)
    monkeypatch.setattr(d, "GuaranteeSheet", SimpleNamespace)

    def refuse(data, arm, texts, labels):
        for i in es.LTT:
            guard._decide_quiet(inputs[i])
        d.GuaranteeSheet(n_ltt=459, ltt_commits=2, ltt_wrong_commits=1)
        cache.flags = checkpoint_row(1, refused=True)["flags"]
        report = [SimpleNamespace(name=k, n_commit=v.count("C"), n=300) for k, v in cache.flags.items()]
        raise sdk.NullControlError("generated refusal", report)

    rec = es.recalibrate(SimpleNamespace(calibrate=refuse), data, cache, "SL", ["a"]*1224, None)
    assert rec["pre_refusal"]["ltt_flags"] == "CWO" + "-"*456
    assert es.validate(rec) == 0


def test_sdk_calibration_matches_unmodified_grid_and_controls(sdk):
    ft = sdk

    rng = np.random.default_rng(1)
    xs = [np.log(rng.dirichlet([1, 1, 1], size=3)) for _ in range(20)]
    truths = ["a" if i % 3 else "b" for i in range(len(xs))]

    def decoder(x):
        if x[0, 0] < -3:
            return []
        return [("a", float(x[0, 0])), ("b", float(x[0, 0] - 2)), ("a b", -9.)]

    def run(learned):
        return ft.calibrate(xs, truths, input_kind="logits", vocab=["<blank>", "a", "b"],
                            blank=0, input_scale="log_probs", frame_period=.01, seed=0,
                            decode_fn=decoder, null_inputs=xs*15, audit_text=False,
                            **({"confidence": "learned"} if learned else {}))

    cache = es.Invariants()
    for learned in (False, True):
        original = run(learned)
        order = np.random.default_rng(0).permutation(len(xs))[-original.sheet.n_ltt:]
        with cache.installed(), es.capture_ltt(xs, truths, order) as evidence:
            fast = run(learned)
        assert es.counts(evidence["ltt_flags"], len(order)) == (
            original.sheet.ltt_commits, original.sheet.ltt_wrong_commits)
        assert original.config_id == fast.config_id
        assert original.sheet.controls == fast.sheet.controls
        assert original.sheet.ltt_commits == fast.sheet.ltt_commits
        assert original.sheet.ltt_wrong_commits == fast.sheet.ltt_wrong_commits
        assert all(len(flags) == 300 for flags in cache.flags.values())
