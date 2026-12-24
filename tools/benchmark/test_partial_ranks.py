"""Generated units, private records and official leaderboard row shapes only."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from fidetype.benchmark import leaderboard, pr, scorecard as sc
from fidetype.benchmark.scoring import to_jsonable
from partial_ranks import ScorerIndex, build_rows, public_ranks, tables

TRACK = "kt-semg"
IDS = [f"{i:016x}" for i in range(4)]
SECRET = "generated-private-marker"


def card(name, score, n=3, *, track=TRACK):
    st = sc.scoring_track(track)
    return dict(
        schema=sc.RESULT_SCHEMA_V02, benchmark_version="0.2", scorer_version=sc.SCORER_VERSION,
        track=track, entry_id=name, decoder=dict(name=name), policy=dict(name="guard"),
        track_info=dict(split_digest="c" * 64, rate_source="fixed"),
        coverage=dict(n_covered=n, n_scored_units=4, partial=n < 4, **({"subset": SECRET} if n < 4 else {})),
        n_trials=n, check=dict(n_rows=n, n_parent_units=4, n_parent_covered=n),
        status="scored", controls=dict(passed=True, shuffled=dict(status="pass"),
                                      zeros=dict(status="pass"), null_commit=dict(status="pass")),
        metrics=dict(ewpm=dict(value=score)), user_model=dict(name=st.user_model.name, config=st.user_model.config),
        ci=dict(unit="group", B=20, seed=0), timing="measured per unit (truth neural_s)",
        rerun=dict(scorer=dict(metrics={}, scorer_version="0.2")),
        overlap_check=dict(version="overlap-check/1", status="pass", n_overlapping_units=0,
                           passed=True, n_scored_units=n, declared="none", findings=[], unchecked=[]))


def record(index, entry, keys=None, *, universe=IDS, rules="rule-a", eligible=True):
    index.record(entry, universe=universe, scored=universe[:entry["n_trials"]] if keys is None else keys,
                 rules=rules, eligible=eligible)


def test_migration_preserves_snapshot_and_separates_future_lists():
    old = [card("old-part", 6), card("old-full", 3, 4), card("old-part2", 7)]
    snapshot = leaderboard.build_rows(old)
    frozen = deepcopy(snapshot)
    future = [card("new-full", 4, 4), card("fast", 31), card("new-full2", 2, 4),
              card("slow", 8), card("other", 40), card("missing", 80), card("tie", 31)]
    before = deepcopy(future)
    index = ScorerIndex()
    for c in future:
        if c["entry_id"] != "missing":
            keys = {"other": IDS[1:], "slow": IDS[2::-1]}.get(c["entry_id"])
            record(index, c, keys)
    rows = build_rows(snapshot, future, index)
    assert snapshot == frozen and future == before
    for row, prior in zip(rows[TRACK][:3], frozen[TRACK], strict=True):
        assert row == dict(prior, rank_period="prior", rank_group=None)
    assert [r["rank"] for r in rows[TRACK]] == [1, 1, 2, 1, 1, 2, 3, None, None, 1]
    assert [r["rank_group"] for r in rows[TRACK][3:]] == [1, 2, 1, 2, None, None, 2]
    assert [[r["entry_id"] for r in t] for t in tables(rows[TRACK])] == [
        ["old-full"], ["old-part2", "old-part"], ["new-full", "new-full2"],
        ["fast", "tie", "slow"], ["other", "missing"]]
    with pytest.raises(ValueError):
        build_rows(rows, [], index)
    for row in rows[TRACK]:
        assert len(leaderboard.cells(row)) == len(leaderboard.COLUMNS)
    summary = public_ranks(rows)
    assert [(r["n_covered"], r["n_scored_units"]) for r in summary] == [
        (r["n_trials"], 4) for r in rows[TRACK]]
    assert all(key not in json.dumps(summary) for key in [*IDS, SECRET, "c" * 64, "rule-a", "fast"])


def test_same_counts_can_form_two_separate_partial_tables():
    cards = [card(str(i), i) for i in range(4)]
    index = ScorerIndex()
    for i, c in enumerate(cards):
        record(index, c, IDS[:3] if i % 2 else IDS[1:])
    board = build_rows({}, cards, index)
    assert [[r["ewpm"] for r in group] for group in tables(board[TRACK])] == [[2, 0], [3, 1]]
    assert all([r["rank"] for r in group] == [1, 2] for group in tables(board[TRACK]))


def test_legacy_row_without_coverage_retains_score_and_rank():
    old = card("archive", 9, n=4)
    del old["coverage"]
    old["schema"] = "fidetype.benchmark.result/0.1"
    rows = build_rows(leaderboard.build_rows([old]), [card("later", 20, n=4)], ScorerIndex())
    old_row, new_row = public_ranks(rows)
    assert old_row["n_covered"] is old_row["n_scored_units"] is None
    assert (old_row["ewpm"], old_row["rank"], new_row["rank"]) == (9, 1, None)


@pytest.mark.parametrize("period", ["prior", "future"])
def test_scorer_output_roundtrip_with_generated_truth_and_private_ids(period):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        case = pr.make_fake_case(root)
        truth = {r["unit"]: r for r in case["rows"]}
        units = list(truth)[:-1]
        index = ScorerIndex()
        cards = []
        invalid = {"list-id": [SECRET], "dict-id": {"key": SECRET}}
        for name in ("first", "second", *invalid):
            man = sc.manifest_dict(TRACK, decoder=dict(name=name, weights_licence="MIT"), policy=dict(name="offer"),
                                   regime="cross-session", coverage=dict(subset=SECRET), training_data="none")
            if name in invalid:
                man["entry_id"] = invalid[name]
            real = [sc.unit_row(k, [truth[k]["text"]], action="offer") for k in units]
            null = [sc.unit_row(k, ["KeyQ"], action="abstain") for k in units]
            folder = sc.write_submission(root / name, man, real, dict(shuffled=null, zeros=null))
            entry = to_jsonable(sc.score(TRACK, folder, truth, split=case["split"], B=8))
            record(index, entry, units, universe=list(truth))
            cards.append(dict(json.loads(json.dumps(entry)), _file=f"{name}.json"))
            units.reverse()
        assert [entry["entry_id"] for entry in cards[2:]] == list(invalid.values())
        prior = leaderboard.build_rows(cards[2:] if period == "prior" else [])
        frozen = deepcopy(prior)
        rows = build_rows(prior, cards[:2] if period == "prior" else cards, index)
        assert prior == frozen
        valid = [r for r in rows[TRACK] if isinstance(r["entry_id"], str)]
        assert [r["rank"] for r in valid] == [1, 1]
        if period == "prior":
            assert rows[TRACK][:2] == [dict(r, rank_period="prior", rank_group=None) for r in frozen[TRACK]]
        else:
            assert [r["entry_id"] for r in rows[TRACK][2:]] == list(invalid.values())
            assert all(r["rank"] is r["rank_group"] is None and r["rank_reason"] == "ambiguous_entry"
                       for r in rows[TRACK][2:])
        public = json.dumps(public_ranks(rows))
        assert all(k not in public for k in [*truth, SECRET, case["split"]["digest"]])


@pytest.mark.parametrize("difference", [
    "score_after_record", "track", "split", "rules", "universe", "model", "timing", "metric", "seed",
    "ineligible", "failed", "contradiction", "missing_control", "no_score", "overlap", "no_proof",
])
def test_incompatible_peer_leaves_both_unranked(difference):
    index = ScorerIndex()
    a, b = card("a", 1), card("b", 5, track="willett-hw" if difference == "track" else TRACK)
    record(index, a)
    if difference == "split":
        b["track_info"]["split_digest"] = "e" * 64
    elif difference == "model":
        b["user_model"]["name"] = "different"
    elif difference == "timing":
        b["timing"] = "rate model"
    elif difference == "metric":
        b["rerun"]["scorer"]["metrics"] = {"ewpm": "next"}
    elif difference == "seed":
        b["ci"]["seed"] = 2
    elif difference == "failed":
        b["status"] = "scored: controls failed"
    elif difference == "contradiction":
        b["controls"]["null_commit"]["status"] = "fail"
    elif difference == "missing_control":
        del b["controls"]["zeros"]
    elif difference == "no_score":
        b["metrics"].clear()
    elif difference == "overlap":
        del b["overlap_check"]
    elif difference == "no_proof":
        b["proof"] = {"units": IDS[:3], "eligible": True}
    if difference != "no_proof":
        record(index, b, rules="rule-b" if difference == "rules" else "rule-a",
               universe=IDS[:3] + ["a" * 16] if difference == "universe" else IDS,
               eligible=difference != "ineligible")
    if difference == "score_after_record":
        b["metrics"]["ewpm"]["value"] = 999
    rows = public_ranks(build_rows({}, [a, b], index))
    assert len(rows) == 2 and all(r["rank"] is r["rank_group"] is None for r in rows)


def test_prompt_indices_and_target_default():
    universe = [IDS[0] + f"#{i}" for i in range(4)]
    index = ScorerIndex()
    cards = [card(str(i), i, track="emg2qwerty") for i in range(4)]
    cards[1]["target"] = sc.target_block("raw_keys")
    cards[2]["target"] = sc.target_block("intended_text")
    for i, c in enumerate(cards):
        c["check"].update(n_parent_units=1, n_parent_covered=1)
        record(index, c, universe[1:] if i == 3 else universe[:3], universe=universe)
    rows = public_ranks(build_rows({}, cards, index))
    assert [r["rank"] for r in rows] == [2, 1, None, None]


def test_no_duplicated_entry_or_prior_replay_can_create_a_peer():
    a, b = card("a", 1), card("b", 2)
    index = ScorerIndex()
    record(index, a)
    record(index, b)
    with pytest.raises(ValueError):
        record(index, a)
    assert all(r["rank"] is None for r in build_rows({}, [a, a, b], index)[TRACK])
    rows = build_rows(leaderboard.build_rows([a]), [a, b], index)[TRACK]
    assert [r["rank"] for r in rows] == [1, None, None]


@pytest.mark.parametrize("keys", [IDS[:2], IDS[:2] + [IDS[0]], IDS[:2] + ["f" * 16], IDS[:2] + [SECRET]])
def test_invalid_capture_rejected_without_keys(keys):
    with pytest.raises(ValueError, match="invalid coverage evidence") as exc:
        record(ScorerIndex(), card("a", 1), keys)
    assert all(k not in str(exc.value) for k in keys)
