"""Synthetic P11-09 export shapes, with repeated collector ordinals across users."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p11_precision import compare, emg, id_hash, split_digest
from fidetype.benchmark.scorecard import unit_row
from fidetype.utils.binomial import clopper_pearson


@pytest.fixture
def bundle():
    sessions, prompts, offline, runs = [], [], [], {}
    units = {"val": [], "test": []}
    for i in range(8):
        for j, split in enumerate(("val", "test")):
            name = f"generated-{split}-{i}"
            sessions.append(dict(i=i, j=j, session=name, user=f"user-{i}", split=split))
            if split == "test":
                sessions[-1]["weights_sha256"] = f"{i:064x}"
            selected, finals = [], []
            for k in range(3):
                unit = f"{id_hash('emg2qwerty', name)}#{k}"
                units[split].append(unit)
                codes = "KeyA Space KeyB"
                prompts.append(dict(unit=unit, i=i, session=name, split=split, prompt_index=k, codes=codes))
                if split == "test":
                    action = ("abstain", "commit", "commit")[k]
                    offline.append(unit_row(unit, [codes], [0.9], action=action, score_semantics="calibrated_prob"))
                    if k in (0, 2):
                        selected.append(unit)
                        finals.append(dict(type="trust_decision", is_final=True, config_id="frozen",
                                           session="bench", utterance=len(finals),
                                           action="COMMIT" if k == 0 else "OFFER", shown=["b_a"]))
            if split == "test":
                header = {"type": "header", "meta": {"decoder.weights_sha256": f"{i:064x}"},
                          "vocab": emg.key_ctc_vocab()}
                runs[name] = dict(i=i, session=name, collector_session="bench", header=header,
                                  units=selected, finals=finals)
    status = dict(arm="P", status="guard", config_id="frozen", n_cal=24, n_eval=24,
                  cal_digest=split_digest(units["val"]), eval_digest=split_digest(units["test"]))
    manifest = dict(track="emg2qwerty", regime="personalised",
                    guarantee=dict(method="ltt", config_id="frozen", calibration_split="val"))
    summary = dict(runs=8, prompts=16, decisions=16, committed=8, wrong_commits=8,
                   commit_agreement_with_offline=dict(same=0, of=16), guard=dict(config_id="frozen", online="aci"))
    return dict(sessions=sessions, prompts=prompts, guard_rows=offline[::-1], guard_status=status,
                manifest=manifest, replay_summary=summary, runs=runs, replay_prompts=16, letter_unit=emg.KEY_VOCAB_ID)


def test_matched_prompt_denominators(bundle):
    report = compare(**bundle)
    assert report["paired_counts"] == {"abstain_to_wrong": 8, "right_to_offer": 8}
    a, b = report["offline"], report["online"]
    assert a["prompts"] == b["prompts"] == 16
    assert a["commits"] == a["abstentions"] == b["wrong"] == b["offers"] == 8
    assert a["precision_cp95"] == clopper_pearson(8, 8, 0.95)
    assert b["precision"] == 0 and b["wrong_commit_rate"] == 0.5
    assert b["wrong_commit_cp95"] == clopper_pearson(8, 16, 0.95)
    assert report["precision_ltt"] == "insufficient evidence"
    assert "generated-" not in str(report) and "KeyA" not in str(report)


def test_zero_observed_commits(bundle):
    bundle["replay_summary"].update(committed=0, wrong_commits=0, commit_agreement_with_offline=dict(same=8, of=16))
    for run in bundle["runs"].values():
        for event in run["finals"]:
            event.update(action="ABSTAIN", shown=[])
    row = compare(**bundle)["online"]
    assert row["precision_status"] == "insufficient evidence"
    assert row["precision"] is row["precision_cp95"] is None
    assert row["commit_rate"] == row["wrong_commit_rate"] == 0
    assert row["abstentions"] == row["prompts"] == 16


@pytest.mark.parametrize("fault", ["wrong", "agreement", "paired total", "offline partial", "one key", "two keys"])
def test_reject_count_preserving_changes(bundle, fault):
    run = next(iter(bundle["runs"].values()))
    if fault == "wrong":
        run["finals"][0]["shown"] = ["a_b"]
    elif fault == "agreement":
        rows = {r["unit"]: r for r in bundle["guard_rows"]}
        first, last = (rows[u] for u in run["units"])
        first["action"], last["action"] = last["action"], first["action"]
    elif fault == "paired total":
        bundle["replay_summary"]["commit_agreement_with_offline"]["of"] -= 1
    elif fault == "offline partial":
        row = next(r for r in bundle["guard_rows"] if r["unit"] == run["units"][1])
        row.update(complete=False, commit_events=["KeyA"])
    else:
        # Even the middle prompt omitted by pick_even must be track-eligible.
        row = next(r for r in bundle["prompts"] if r["session"] == run["session"] and r["prompt_index"] == 1)
        row["codes"] = "KeyA" if fault == "one key" else "KeyA Space"
    with pytest.raises(ValueError, match="Incomplete or incompatible"):
        compare(**bundle)


@pytest.mark.parametrize("fault", [
    "letter", "score", "user", "split", "offline", "calibration", "replay", "order", "ordinal",
    "partial", "config", "missing final", "wrong session", "missing commit text", "peer header",
])
def test_refuse_mismatched_or_incomplete_evidence(bundle, fault):
    run = next(iter(bundle["runs"].values()))
    event = run["finals"][0]
    if fault == "letter":
        bundle["letter_unit"] = "per frame"
    elif fault == "score":
        bundle["guard_rows"][0]["score_semantics"] = "logprob"
    elif fault == "user":
        run["i"] += 1
    elif fault == "split":
        bundle["manifest"]["guarantee"]["calibration_split"] = "test"
    elif fault == "offline":
        bundle["guard_rows"][0] = bundle["guard_rows"][1]
    elif fault == "calibration":
        bundle["prompts"].pop(0)
    elif fault == "replay":
        del bundle["runs"][run["session"]]
    elif fault == "order":
        run["units"].reverse()
    elif fault == "ordinal":
        run["finals"][1]["utterance"] = 0
    elif fault == "partial":
        event["complete"] = False
    elif fault == "config":
        event["config_id"] = "other"
    elif fault == "missing final":
        run["finals"].pop()
    elif fault == "wrong session":
        event["session"] = "other"
    elif fault == "peer header":
        run["header"] = list(bundle["runs"].values())[1]["header"]
    else:
        event["shown"] = []
    with pytest.raises(ValueError, match="^Incomplete or incompatible P11 comparison inputs"):
        compare(**bundle)
