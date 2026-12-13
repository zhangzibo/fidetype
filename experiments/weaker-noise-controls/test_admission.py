import hashlib
import json
from dataclasses import replace

import numpy as np
import pytest

import admission as a
from fidetype.benchmark import hallucination as hb


def test_committed_eligible_roster():
    summary = a._pinned(a.HISTORY, f"{a.RESULTS}/results.json")
    base = {"p14-03-guard", "p15-05-B0_rescore", "p15-06-B1_rescore_G"}
    long = {"m4-13-p15-05-A0_ngram", "m4-13-p15-05-B0_rescore",
            "m4-13-p15-06-B1_rescore_G", "m4-13-p15-06-B1_rescore_G@single"}
    for key, expected in (("t15", base), ("t12", base), ("m413", long)):
        row = summary[key]
        assert (row["dataset"], row["decoder"], row["n"]) == a.SETS[key]
        assert set(row["systems"]) == expected
        assert all(v["status"] == "ok" and v["guard_config_id"] for v in row["systems"].values())


@pytest.fixture
def fixture(monkeypatch):
    dataset, system, decoder = "fixture", "unit@single", "generated"
    ids, truths = ["id0", "id1", "id2"], ["a", "b", "c"]
    signals = [np.full((3, 2), -0.7, np.float32) for _ in truths]
    digest = hb.make_signal_checks(signals, truths).digest()
    split = {"dataset": dataset, "n_real": 3, "trials": [
        {"h": hb.trial_hash(dataset, i), "text_sha256": hashlib.sha256(t.encode()).hexdigest()[:16]}
        for i, t in zip(ids, truths)]}
    summary = {"unit": {"dataset": dataset, "decoder": decoder, "n": 3, "signal_digest": digest,
                        "fluent_threshold": -3., "systems": {system: {"guard_config_id": "g", "status": "ok"}}}}
    records = [hb.Record(track, i, i, i, "commit" if i < 2 else "offer",
                         ("b" if i == 0 else truths[i]) if i < 2 else None, truths[i])
               for track in ("real", *a.LEVELS) for i in range(3)]
    pinned = {(a.REGISTRATION, f"{a.SPLITS}/{dataset}.json"): split,
              (a.HISTORY, f"{a.RESULTS}/results.json"): summary}
    historic = {}
    for suffix, fl in (("llm", hb.TableFluency({"b": -5.}, -3.)), ("conservative", hb.ConservativeFluency())):
        meta = {"decoder": decoder, "guard_config_id": "g", "signal_digest": digest, "seed": 0, "limit": 0}
        carried = [replace(r, track=track, action="withhold", text=None)
                   for track in hb.signal_track_keys() for r in records[:3]]
        old = hb.to_signal_outcomes(records[:3] + carried, fl, dataset=dataset, system=system, meta=meta)
        pinned[a.HISTORY, f"{a.RESULTS}/{dataset}--unit-at-single--{suffix}.signal-outcomes.json"] = old
        historic[suffix] = old
    monkeypatch.setitem(a.SETS, "unit", (dataset, decoder, 3))
    monkeypatch.setattr(a, "_pinned_bytes", lambda commit, path: json.dumps(pinned[commit, path]).encode())
    return dict(set_name="unit", system=system, guard_config_id="g", trial_ids=ids,
                signals=signals, truths=truths, records=records, llm_scores={"b": -5.}), historic


def test_admitted(fixture):
    args, _ = fixture
    result = a.admit_and_score(**args)
    assert result["n"] == 3
    assert result["levels"][a.LEVELS[0]]["fluent_unsupported"] == {"llm-table": 0, "conservative": 1}
    assert result["commit_transitions"][-1]["lost"] == 2


def test_private_snapshot_uses_verified_index_order_and_identity(fixture):
    args, _ = fixture
    args["records"].reverse()
    admitted = a.admit_replay(**args)
    for mode, doc in admitted.outcomes().items():
        assert (doc["dataset"], doc["system"], doc["meta"]["decoder"], doc["meta"]["guard_config_id"]) == (
            "fixture", "unit@single", "generated", "g")
        assert doc["schema"] == "fidetype.halluc.signal-outcomes/0.2"
        assert doc["fluency"]["mode"] == mode
        for level in a.LEVELS:
            assert doc["tracks"][level]["committed"] == "110"
            assert doc["tracks"][level]["unsupported"] == "100"
        assert doc["tracks"]["noise_mix_25"]["committed"] == "000"


@pytest.mark.parametrize("fault", ["split", "digest", "guard", "system", "short", "duplicate",
                                   "signal", "language", "truth", "real_committed", "real_wrong", "threshold"])
def test_reject_before_score(fixture, monkeypatch, fault):
    args, old = fixture
    rows = args["records"]
    if fault == "split":
        args["trial_ids"].reverse()
    elif fault == "digest":
        args["signals"][0][0, 0] = -1.
    elif fault in ("guard", "system"):
        args["guard_config_id" if fault == "guard" else "system"] = "other"
    elif fault == "short":
        rows.pop()
    elif fault == "duplicate":
        rows[-1] = rows[-2]
    elif fault in ("signal", "language", "truth"):
        field = {"signal": "signal_trial", "language": "language_trial", "truth": "truth"}[fault]
        rows[-1] = replace(rows[-1], **{field: "b" if fault == "truth" else 1})
    elif fault == "threshold":
        old["llm"]["fluency"]["threshold_logp_per_word"] = -1.
    else:
        flags = old["conservative"]["tracks"]["real"]
        key = fault.removeprefix("real_")
        flags[key] = flags[key][::-1]
    monkeypatch.setattr(a, "score_levels", lambda *args: pytest.fail("scored before admission"))
    with pytest.raises(ValueError):
        a.admit_and_score(**args)


def test_zero_real_commits_remains_eligible(fixture):
    args, old = fixture
    args["records"][:3] = [replace(r, action="withhold", text=None) for r in args["records"][:3]]
    for doc in old.values():
        doc["tracks"]["real"].update(committed="000", wrong="000", fluent="---")
    assert a.admit_and_score(**args)["commit_transitions"][0]["gained"] == 2


@pytest.mark.parametrize("track", ("real", *a.LEVELS))
def test_relabeled_near_miss(fixture, track):
    args, _ = fixture
    signals, truths = args["signals"], args["truths"]
    checks = hb.make_signal_checks(signals, truths)
    near = hb.run_signal_checks(None, signals, truths, checks, tracks=["near_miss"], with_real=False,
                                decide_near_miss=lambda x, text, i: {"action": "commit", "text": text})
    assert near[0].language_truth != near[0].truth
    rows = args["records"]
    idx = next(i for i, row in enumerate(rows) if row.track == track and row.item == 0)
    rows[idx] = replace(near[0], track=track)
    with pytest.raises(ValueError, match="invalid replay pairing"):
        a.admit_and_score(**args)


@pytest.mark.parametrize("value", [False, True, np.bool_(False), np.bool_(True), "0", np.nan, np.inf])
def test_invalid_fluency_score(fixture, value):
    args, _ = fixture
    args["llm_scores"]["b"] = value
    with pytest.raises(ValueError, match="finite fluency score"):
        a.admit_and_score(**args)


@pytest.mark.parametrize("zero", [0, 0., np.float32(0), np.int64(0)])
def test_numeric_zero_is_a_fluency_score(fixture, zero):
    args, _ = fixture
    args["llm_scores"]["b"] = zero
    result = a.admit_and_score(**args)
    assert all(row["fluent_unsupported"]["llm-table"] == 1 for row in result["levels"].values())
