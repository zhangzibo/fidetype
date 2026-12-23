import runpy
from pathlib import Path

import numpy as np
import pytest

study = runpy.run_path(str(Path(__file__).with_name("run.py")))
metrics, analyse = study["metrics"], study["analyse"]


def test_date_order_and_bad_roster(tmp_path):
    roster = [f"{c}{i}" for c in "ab" for i in range(8)]
    for name in roster:
        for stamp in ("20201102", "20201201", "20201203"):
            (tmp_path / f"{name}_{stamp}").mkdir()
    assert np.all(study["dates"](tmp_path, roster) == [30, 60])
    with pytest.raises(ValueError):
        study["dates"](tmp_path, roster[::-1])


def test_boundaries_and_bias():
    y = np.array([0, 1, 1, 0])
    p = np.array([.099, .1, 1., .9])
    ece, loss, bias = metrics(y, p)
    assert ece == pytest.approx((.099 + .9 + .9) / 4)
    assert loss == pytest.approx(((p-y)**2).mean())
    assert bias == pytest.approx((p-y).mean())
    for bad in (-.01, 1.01, float("nan")):
        with pytest.raises(ValueError):
            metrics(y, np.full(4, bad))
    with pytest.raises(ValueError):
        metrics(y * 0, p)


def example():
    days = np.column_stack((np.arange(16) + 25, np.arange(16) * 2 + 40))
    scores = np.zeros((16, 2, 3))
    scores[:, 1, 0] = .02 + (days[:, 1] - days[:, 0]) / 1000
    scores[:, :, 1] = .15
    return days, scores


def test_curve_paired_units_and_null():
    days, scores = example()
    r = analyse(days, scores)
    assert [x["people"] for x in r["curve"]] == [5, 5, 6] * 2
    assert r["curve"][0]["days"] == 27 and r["curve"][-1]["days"] == 65
    assert np.allclose(r["statistics"]["ece"]["per_30_days"]["ci95"], .03)
    assert r["increase"] and r["null"]["upper_tail"] == .0001
    assert r["statistics"]["brier"]["per_30_days"]["mean"] == 0
    assert r == analyse(days, scores)
    assert all(set(group) == {"visit","group","people","days","ece","brier","bias"}
               for group in r["curve"])
    scores[:, :, 0] = .04
    r = analyse(days, scores)
    assert not r["increase"] and r["null"]["upper_tail"] == 1
    with pytest.raises(ValueError):
        analyse(days, scores[:-1])
    days[:, 1] = days[:, 0] + 10
    with pytest.raises(ValueError):
        analyse(days, scores)


def test_rows_are_not_weights():
    f = study["extract"]
    import io
    files, ref = {}, {"primary": {}}
    for s, n, start in (("S2", 3840, 0), ("S3", 3483, 3840)):
        g = np.arange(n) % 16
        g[-100:] = 0
        y = (np.arange(n) // 16) % 2
        p = np.where(g == 0, 1-y, y).astype(float)
        b = io.BytesIO()
        np.savez(b, person=g, index=np.arange(start, start+n), y=y, M0__p=p,
                 M0__abstain=np.zeros(n, dtype=bool))
        files[f"per_trial_primary_{s}.npz"] = b.getvalue()
        ref["primary"][s] = dict(maps=dict(M0=dict(brier=float((g == 0).mean()), abstain_rate=0)))
    scores = f(files, ref)
    assert scores[:, 0, 1].mean() == 1/16
    ref["primary"]["S3"]["maps"]["M0"]["brier"] = .5
    with pytest.raises(ValueError):
        f(files, ref)
