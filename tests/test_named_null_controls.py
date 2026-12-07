"""Caller-labelled controls through the public n-best calibration API."""
import numpy as np
import pytest

import fidetype.trust as ft
from test_trust_dropin import nbest_data, noise_nbest


def test_named_lag_control_in_guarantee_and_recheck(tmp_path):
    xs, texts = nbest_data(300, 0)
    rng = np.random.default_rng(1)
    lag = [noise_nbest(rng) for _ in range(60)]
    named = {"lag": lag, "sequence_shuffle": lag[:17]}
    plain = ft.calibrate(xs, texts, null_inputs=lag, null_trials=20)
    guard = ft.calibrate(xs, texts, null_inputs=named, null_trials=20)
    assert guard.config_id == plain.config_id
    assert guard.sheet.commit_threshold == plain.sheet.commit_threshold
    assert [(d.raw_action, d.text, d.choices) for d in guard.decide_many(xs[:10])] == [
        (d.raw_action, d.text, d.choices) for d in plain.decide_many(xs[:10])]
    assert plain.sheet.controls[-1].name == "shuffled"
    assert [c.name for c in guard.sheet.controls] == ["uniform", "lag", "sequence_shuffle"]
    assert guard.sheet.controls[1].to_dict() == dict(plain.sheet.controls[-1].to_dict(), name="lag")
    assert [(c["name"], c["n"]) for c in guard.sheet.offers["controls"]] == [
        ("uniform", 20), ("lag", 60), ("sequence_shuffle", 17)]
    restored = ft.load(guard.save(tmp_path / "guard.json"))
    assert restored.sheet.controls == guard.sheet.controls
    report = ft.recheck_offer_control(restored, xs, null_inputs=dict(reversed(named.items())))
    assert report["commits_match_sheet"]


def test_lag_refusal_uses_its_own_denominator():
    xs, texts = nbest_data(300, 0)
    rng = np.random.default_rng(1)
    noise = [noise_nbest(rng) for _ in range(60)]
    with pytest.raises(ft.NullControlError, match="lag:") as caught:
        ft.calibrate(xs, texts, null_inputs={"sequence_shuffle": noise, "lag": xs[:20]}, null_trials=20)
    controls = {c.name: c for c in caught.value.report}
    assert controls["sequence_shuffle"].passed
    assert controls["lag"].n == 20 and controls["lag"].allowed == 1
    assert controls["lag"].n_commit > controls["lag"].allowed


def test_offer_refusal_preserves_lag_label():
    xs, texts = nbest_data(240, 0)
    rng = np.random.default_rng(1)
    lag = [noise_nbest(rng) for _ in range(40)]
    with pytest.raises(ft.NullControlError, match="offer_control='refuse'") as caught:
        ft.calibrate(xs, texts, null_inputs={"lag": lag}, null_trials=40, offer_control="refuse")
    control = caught.value.report[-1]
    assert control.name == "lag" and control.n == 40 and control.n_offer > 0
