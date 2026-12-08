import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

import fidetype.trust as ft

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tests"))
import replay
from test_trust_dropin import nbest_data, noise_nbest


def test_projection_matches_deployed_learned_guard(tmp_path):
    xs, ys = nbest_data(300, 0)
    rng = np.random.default_rng(1)
    guard = ft.calibrate(xs, ys, null_inputs=[noise_nbest(rng) for _ in range(60)],
                         confidence="learned", decoder_name="generated")
    path = guard.save(tmp_path / "guard.json")
    head = guard.commit_score.to_dict()
    sheet = guard.sheet.to_dict()
    xs, ys = nbest_data(90, 11)
    rows = []
    threshold = guard.commit_score.threshold
    assert math.isfinite(threshold)
    fallback = ft.load(path).online("bandit", lam_init=2.0, seed=0)
    for i, (x, y) in enumerate(zip(xs, ys)):
        d = guard.decide(x)
        alternative, t = fallback.decide(x)
        assert not t.commit
        top = t.top1
        fallback.feedback(t, y if t.shown else None)
        rows.append(dict(ordinal=i, item_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
                         score=d.commit_score if d.action == "commit" else None,
                         fallback_offer=alternative.action == "offer", exact=top == y, top_words=len(top.split()),
                         truth_words=len(y.split()), truth_chars=len(y), neural_bins=50+i))
    assert 0 < sum(r["score"] is not None for r in rows) < len(rows)
    baseline = [r["score"] is not None for r in rows]
    reference = {**replay.metrics(rows, baseline, sheet, "0.1"),
                 "n_top1_exact": sum(r["exact"] for r in rows)}
    result = replay.compare(rows, sheet, reference)
    for method in replay.METHODS:
        online = ft.load(path).online(method, seed=0)
        actions = []
        for x, y in zip(xs, ys):
            d, ticket = online.decide(x)
            actions.append(d.action == "commit")
            online.feedback(ticket, y if method != "bandit" or ticket.shown else None)
        cm, cert = replay.online(rows, method, threshold)
        assert cm == actions
        ref = online.report()["certificate"]
        assert cert["bound"] == (ref if math.isfinite(ref) else None)
        assert online.guard.commit_score.to_dict() == head
        block = result["arms_v02"][method]
        read = sum(0.5 + 0.3*r["top_words"] for r,c in zip(rows,cm) if c)
        assert block["minutes_reading"] == pytest.approx(read/60)
        assert block["n_wrong_commits"] == sum(c and not r["exact"] for r,c in zip(rows,cm))
        assert block["minutes_neural"] == pytest.approx(sum(r["neural_bins"] for r in rows)*0.02/60)
    with pytest.raises(ValueError, match="order"):
        replay.compare(list(reversed(rows)), sheet, reference)
    with pytest.raises(ValueError, match="reproduction"):
        replay.compare(rows, sheet, {**reference, "n_commits": 0})


def test_normal_entry_rejects_wrong_digest_and_cohort(tmp_path, monkeypatch):
    path = tmp_path / "generated.json"
    path.write_text(json.dumps({"dataset": "t12", "config_id": "generated", "rows": []}))
    argv = ["replay.py", "--dataset", "t12", "--projection", str(path), "--sha256", "0"*64]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit):
        replay.main()
    argv[-1] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(SystemExit):
        replay.main()
