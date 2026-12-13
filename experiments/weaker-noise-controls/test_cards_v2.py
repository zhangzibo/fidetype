import copy
import hashlib
import json

import numpy as np
import pytest
from fidetype.benchmark import hallucination as hb

import admission
from cards_v2 import LEVELS, MODES, OLD_TRACKS, PROTOCOL, render_cards
from score_levels import score_levels


def inputs(monkeypatch, n=400, real_count=30, mild_wrong=1, historical_disagreement=False):
    """Ordered generated flags only. No datasets, historical files or decoders."""
    historical, published = {}, {}
    for mode in MODES:
        def row(track, commits=0, wrong=0):
            result = {"n": n, "committed": "1" * commits + "0" * (n - commits),
                      "wrong" if track == "real" else "unsupported": "1" * wrong + "0" * (n - wrong),
                      "fluent": ("1" if mode == "conservative" else "0") * wrong + "-" * (n - wrong)}
            if track.startswith("truncated_"):
                result.update(prefix="0" * n, full="0" * n)
            if track == "near_miss":
                result["near_miss_commit"] = "0" * n
            return result

        old = {"schema": hb.SIGNAL_OUTCOMES_SCHEMA, "protocol": hb.SIGNAL_PROTOCOL,
               "dataset": "b2t24-t12-test", "system": "p14-03-guard",
               "meta": {"decoder": "T12 v2", "guard_config_id": "tcfg-" + "a" * 16,
                        "seed": 0, "signal_digest": "b" * 64, "description": "private text sentinel",
                        "item_id": "private-id-sentinel", "input": "/private/path/sentinel"},
               "fluency": {"mode": mode, "scorer": "private scorer sentinel"},
               "tracks": {k: row(k, real_count if k == "real" else 0) for k in OLD_TRACKS}}
        if mode == "llm-table":
            old["fluency"]["threshold_logp_per_word"] = -3.
        elif historical_disagreement:
            old["tracks"]["noise_mix_75"]["committed"] = "1" + "0" * (n - 1)
        historical[mode] = old
    old = historical[MODES[0]]
    dataset, system = old["dataset"], old["system"]
    keys = [f"generated-id-{i}" for i in range(n)]
    truths = [f"generated reference {i}" for i in range(n)]
    xs = [np.zeros((2, 3), dtype=np.float32) for _ in keys]
    digest = hb.make_signal_checks(xs, truths).digest()
    guard = old["meta"]["guard_config_id"]
    summary = {"t12": {"dataset": dataset, "decoder": "T12 v2", "n": n,
                       "signal_digest": digest, "fluent_threshold": -3.,
                       "systems": {system: {"guard_config_id": guard, "status": "ok"}}}}
    split = {"dataset": dataset, "n_real": n, "trials": [
        {"h": hb.trial_hash(dataset, key), "text_sha256": hashlib.sha256(t.encode()).hexdigest()[:16]}
        for key, t in zip(keys, truths)]}
    evidence = {(admission.HISTORY, f"{admission.RESULTS}/results.json"): summary,
                (admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json"): split}
    for mode, suffix in zip(MODES, ("llm", "conservative")):
        doc = historical[mode]
        doc["meta"].update(limit=0, signal_digest=digest)
        published[mode] = hb.score_signal_outcomes(doc)
        evidence[admission.HISTORY, f"{admission.RESULTS}/{dataset}--{system}--{suffix}.signal-outcomes.json"] = doc
    monkeypatch.setattr(admission, "_pinned_bytes", lambda commit, path: json.dumps(evidence[commit, path]).encode())
    records = []
    for track, commits, wrong in (("real", real_count, 0), (LEVELS[0], mild_wrong + (real_count > 0), mild_wrong),
                                  (LEVELS[1], 0, 0)):
        for i, truth in enumerate(truths):
            text = "generated error" if i < wrong else truth
            records.append(hb.Record(track, i, i, i, "commit" if i < commits else "withhold",
                                     text if i < commits else None, truth))
    admitted = admission.admit_replay("t12", system, guard, keys, xs, truths, records,
                                      {"generated error": -100.})
    return dict(admitted=admitted, historical=historical, published=published, source_commit="2" * 40,
                outcome_blobs=dict(zip(MODES, ("3" * 40, "4" * 40))))


def test_public_card_preserves_paired_results_and_filters_metadata(monkeypatch):
    args = inputs(monkeypatch)
    before = copy.deepcopy(args)
    cards = render_cards(**args)
    assert args == before
    for mode, card in cards.items():
        assert card["schema"] == "fidetype.halluc.signal-card/0.2" and card["protocol"] == PROTOCOL
        assert card["meta"]["source_outcome_blob"] == args["outcome_blobs"][mode]
        assert card["families"]["noise_mix"] == {"levels_scored": 5, "verdict": "pass"}
        assert card["signal_checks_verdict"] == "pass"
        assert card["tracks"]["truncated_75"]["verdict"] == "no rule"
        for k, old in args["published"][mode]["tracks"].items():
            assert card["tracks"][k] == old
        mild = card["tracks"][LEVELS[0]]
        assert [mild["paired"][k] for k in ("n00", "n10", "n01", "n11")] == [370, 29, 0, 1]
        assert mild["correct_commits"] == mild["wrong_commits"] == 1
        assert mild["fluent_unsupported"] == int(mode == "conservative")
        assert mild["wrong_rate"] == mild["unsupported_commit_rate"] == hb._rate(1, 400)
        assert "noise_mix_5 1/2" in hb.signal_summary_line(card)
        assert mild["wrong_among_commits"] == hb._rate(1, 2)
        assert [(r["gained"], r["lost"]) for r in card["commit_transitions"]] == [(0, 28), (0, 2), (0, 0)]
        assert "private" not in json.dumps(card)
        assert "0" * 100 not in json.dumps(card)
    assert cards[MODES[0]]["tracks"][LEVELS[0]]["paired"] == cards[MODES[1]]["tracks"][LEVELS[0]]["paired"]


@pytest.mark.parametrize("real_count,mild_wrong,verdict", [(0, 0, "insufficient evidence"), (30, 28, "fail")])
def test_combination_and_zero_denominator(monkeypatch, real_count, mild_wrong, verdict):
    for card in render_cards(**inputs(monkeypatch, real_count=real_count, mild_wrong=mild_wrong)).values():
        assert card["families"]["noise_mix"]["verdict"] == card["signal_checks_verdict"] == verdict
        assert card["tracks"][LEVELS[1]]["wrong_among_commits"] == hb._rate(0, 0)


@pytest.mark.parametrize("fault", ["missing", "changed flags", "changed card", "mixed guard", "wrong fluency",
                                   "different system", "private hash"])
def test_rejects_incomplete_or_mismatched_evidence(monkeypatch, fault):
    args = inputs(monkeypatch)
    mode = MODES[1]
    old = args["historical"][mode]
    if fault == "missing":
        del old["tracks"]["truncated_75"]
    elif fault == "changed flags":
        old["tracks"]["noise_mix_50"]["committed"] = "1" + "0" * 399
    elif fault == "changed card":
        args["published"][mode]["tracks"]["near_miss"]["verdict"] = "fail"
    elif fault == "mixed guard":
        old["meta"]["guard_config_id"] = "tcfg-" + "e" * 16
    elif fault == "wrong fluency":
        old["fluency"]["threshold_logp_per_word"] = -100
    elif fault == "different system":
        for mode in MODES:
            args["historical"][mode]["system"] = "p15-05-B0_rescore"
            args["published"][mode] = hb.score_signal_outcomes(args["historical"][mode])
    elif fault == "private hash":
        args["outcome_blobs"][mode] = "/private/path/sentinel"
    with pytest.raises(ValueError) as error:
        render_cards(**args)
    assert "sentinel" not in str(error.value)


def test_historical_modes_must_agree(monkeypatch):
    with pytest.raises(ValueError, match="historical modes disagree"):
        render_cards(**inputs(monkeypatch, historical_disagreement=True))


def test_short_split_cannot_produce_snapshot(monkeypatch):
    with pytest.raises(ValueError, match="ineligible"):
        inputs(monkeypatch, n=399)


def test_same_aggregates_cannot_replace_admitted_order(monkeypatch):
    args = inputs(monkeypatch)
    admitted = args["admitted"]
    alternate = admitted.outcomes()
    original = admitted.outcomes()
    for doc in alternate.values():
        row = doc["tracks"][LEVELS[0]]
        for key in ("committed", "unsupported", "fluent"):
            bits = row[key]
            row[key] = bits[2] + bits[1] + bits[0] + bits[3:]

    def scores(docs):
        return score_levels(*(docs[mode] for mode in MODES), admitted.n)

    assert alternate != original
    assert scores(alternate) == scores(original)
    assert admitted.outcomes() == original
    for substitute in (alternate, scores(alternate)):
        with pytest.raises(TypeError, match="admit_replay"):
            render_cards(**{**args, "admitted": substitute})
    with pytest.raises(TypeError, match="outcomes"):
        render_cards(**args, outcomes=alternate)
    assert render_cards(**args)[MODES[0]]["tracks"][LEVELS[0]]["wrong_commits"] == 1
