"""Generated benchmark cards and submissions only."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from compare_coverage import compare


SCRIPT = Path(__file__).with_name("compare_coverage.py")
PRIVATE = "generated-private-sentinel"
KEYS = [f"{i:016x}" for i in range(6)]


def card(n=2, total=5, track="b2t25-t15"):
    cov = {"partial": n < total, "n_covered": n, "n_scored_units": total}
    if n < total:
        cov["subset"] = PRIVATE
    return {
        "schema": "fidetype.benchmark.result/0.2", "benchmark_version": "0.2", "scorer_version": "0.2",
        "track": track, "track_info": {"split_digest": "a" * 64},
        "entry_id": PRIVATE, "decoder": {"name": "generated"}, "policy": {"name": "example"},
        "coverage": cov, "n_trials": n, "check": {"n_rows": n},
    }


def submission(folder, score, keys, *, streams=False):
    folder.mkdir()
    manifest = {k: score[k] for k in ("track", "entry_id", "decoder", "policy", "benchmark_version")}
    manifest["schema"] = "fidetype.benchmark.submission/0.2"
    if score["coverage"]["partial"]:
        manifest["coverage"] = {"subset": score["coverage"]["subset"]}
    (folder / "submission.json").write_text(json.dumps(manifest), encoding="utf-8")
    if streams:
        (folder / "streams").mkdir()
        for key in keys:
            (folder / "streams" / f"{key}.npz").touch()
    else:
        rows = [{"schema": "fidetype.benchmark.units/0.2", "track": score["track"], "kind": "real"}]
        rows.extend({"unit": k, "action": "commit", "nbest": [{"text": PRIVATE, "score": 0}]} for k in keys)
        (folder / "units.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return folder


def test_card_counts_never_establish_id_equality():
    assert compare(card(5), card(5)) == {
        "status": "full_full", "total": 5, "left_covered": 5, "right_covered": 5,
        "common": None, "keys_compared": False,
    }
    assert compare(card(5), card())["status"] == "partial_different"
    assert compare(card(3), card())["status"] == "partial_different"
    left = card()
    left["training_data"] = {"unit_ids": KEYS[:2]}
    assert compare(left, left)["status"] == "partial_unknown"
    del left["coverage"]
    assert compare(left, card())["status"] == "unknown"


@pytest.mark.parametrize("change,status", [
    ({"track": "kt-semg"}, "mismatched_track"),
    ({"schema": "fidetype.benchmark.result/0.1"}, "mismatched_version"),
    ({"benchmark_version": "0.1"}, "mismatched_version"),
    ({"scorer_version": "0.3"}, "mismatched_version"),
    ({"track_info": {"split_digest": "b" * 64}}, "mismatched_split"),
    ({"track_info": {}}, "unknown"),
    ({"coverage": {"partial": True, "n_covered": 2, "n_scored_units": 6}}, "mismatched_universe"),
])
def test_context(change, status):
    assert compare(card(), card() | change) == {"status": status}


@pytest.mark.parametrize("change", [
    {"rerun": {"scorer": {"scorer_version": "0.3"}}},
    {"rerun": {"versions": {"benchmark": "0.1"}}},
    {"rerun": {"track": {"digest_kind": "file-sha256"}}},
    {"rerun": {"scorer": {"target": "intended-text/1"}}},
    {"normalizer": "keycodes_intended"},
    {"target": {"name": "raw_keys", "version": "raw-keys/1", "normalizer": "keycodes_intended"}},
])
def test_conflicting_context_rejected_before_opening_folders(tmp_path, change):
    for n in (2, 5):
        left = card(n, track="emg2qwerty")
        with pytest.raises(ValueError):
            compare(left, left | change, tmp_path, tmp_path)


@pytest.mark.parametrize("n", [2, 5])
def test_unknown_track_never_assumes_parent_keys(tmp_path, n):
    score = card(n, track="invented")
    assert compare(score, score) == {"status": "unknown"}
    assert compare(score, score, tmp_path, tmp_path) == {"status": "unknown"}


@pytest.mark.parametrize("parents,covered", [
    (1, 2), (5, 1), (5, 3), (5, 2.0), (5.0, 2), (5, True), (4, 2),
])
def test_invalid_parent_counts(parents, covered):
    for total in (2, 5):
        left = card(total=total)
        right = left | {"check": {"n_parent_units": parents, "n_parent_covered": covered}}
        with pytest.raises(ValueError):
            compare(left, right)


@pytest.mark.parametrize("field", ["n_parent_units", "n_parent_covered"])
def test_boolean_parent_count_is_not_one(field):
    score = card(1, 1)
    with pytest.raises(ValueError):
        compare(score, score | {"check": {field: True}})


def test_distinct_prompts_must_fit_the_shared_parent_population(tmp_path):
    score = card(track="emg2qwerty")
    score["check"].update(n_parent_units=1, n_parent_covered=1)
    a, b = [submission(tmp_path / str(i), score, [key + "#1", key + "#2"])
            for i, key in enumerate(KEYS[:2])]
    with pytest.raises(ValueError):
        compare(score, score, a, b)


def test_prompt_parents_and_explicit_target_recipe(tmp_path):
    score = card(track="emg2qwerty")
    score["check"].update(n_parent_units=2, n_parent_covered=1)
    score["rerun"] = {"scorer": {"target": "raw-keys/1", "scorer_version": "0.2"},
                      "versions": {"benchmark": "0.2"}, "track": {"digest_kind": "entries"}}
    folder = submission(tmp_path / "one", score, [KEYS[0] + "#1", KEYS[0] + "#2"])
    assert compare(score, score, folder, folder)["status"] == "identical_subset"
    other = submission(tmp_path / "two", score, [KEYS[0] + "#1", KEYS[1] + "#1"])
    with pytest.raises(ValueError):
        compare(score, score, folder, other)
    score["check"] = {"n_parent_units": 1}
    with pytest.raises(ValueError):
        compare(score, score, other, other)


def test_prompt_ids_and_scoring_targets(tmp_path):
    left = card(track="emg2qwerty")
    right = left | {"target": {"name": "raw_keys", "version": "raw-keys/1"}}
    assert compare(left, right)["status"] == "partial_unknown"
    right["target"] = {"name": "intended_text", "version": "intended-text/1"}
    assert compare(left, right)["status"] == "mismatched_target"
    a = submission(tmp_path / "a", left, [KEYS[0] + "#1", KEYS[0] + "#2"])
    b = submission(tmp_path / "b", left, [KEYS[0] + "#2", KEYS[0] + "#3"])
    assert compare(left, left, a, b)["common"] == 1


@pytest.mark.parametrize("indices,status,common", [
    ([1, 0], "identical_subset", 2), ([1, 2], "partial_different", 1),
    ([2, 3], "disjoint", 0), ([0, 1, 2], "partial_different", 2),
])
def test_compare_original_outputs(tmp_path, indices, status, common):
    left, right = card(), card(len(indices))
    a = submission(tmp_path / "a", left, KEYS[:2])
    b = submission(tmp_path / "b", right, [KEYS[i] for i in indices], streams=True)
    report = compare(left, right, a, b)
    assert report["status"] == status and report["common"] == common and report["keys_compared"]
    assert compare(right, left, b, a)["status"] == status


@pytest.mark.parametrize("bad", [[KEYS[0]] * 2, KEYS[:1], KEYS[:3], ["invalid", KEYS[1]], [KEYS[0] + "#1", KEYS[1]]])
def test_unusable_keys_fail_closed(tmp_path, bad):
    folder = submission(tmp_path / "bad", card(), bad)
    with pytest.raises(ValueError):
        compare(card(), card(), folder, folder)


def test_contradictions_and_wrong_manifest(tmp_path):
    a = submission(tmp_path / "a", card(), KEYS[:2])
    b = submission(tmp_path / "b", card(), KEYS[2:4])
    for left in [card() | {"entry_id": "another"}, card() | {"n_trials": True},
                 card() | {"rerun": {"track": {"digest": "b" * 64}}}, card(total=3)]:
        with pytest.raises(ValueError):
            compare(left, card(total=left["coverage"]["n_scored_units"]), a, b)
    with pytest.raises(ValueError):
        compare(card(), card(), a)


def test_unnamed_policy_and_headerless_outputs(tmp_path):
    score = card() | {"policy": {}, "entry_id": "b2t25-t15/generated/policy"}
    folder = submission(tmp_path / "submission", score, KEYS[:2])
    path = folder / "submission.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    del manifest["entry_id"], manifest["policy"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    rows = folder / "units.jsonl"
    rows.write_text(rows.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    assert compare(score, score, folder, folder)["status"] == "identical_subset"


def test_conflicting_sources_and_control_rows(tmp_path):
    folder = submission(tmp_path / "submission", card(), KEYS[:2])
    rows = folder / "units.jsonl"
    rows.write_text(rows.read_text(encoding="utf-8").replace('"real"', '"zeros"'), encoding="utf-8")
    with pytest.raises(ValueError):
        compare(card(), card(), folder, folder)
    stream = submission(tmp_path / "stream", card(), KEYS[:2], streams=True)
    (stream / "units.jsonl").touch()
    with pytest.raises(ValueError):
        compare(card(), card(), stream, stream)


def test_cli_aggregate_only_even_on_error(tmp_path):
    path = tmp_path / (PRIVATE + ".json")
    path.write_text(json.dumps(card()), encoding="utf-8")
    a = submission(tmp_path / "a", card(), KEYS[:2])
    b = submission(tmp_path / "b", card(), KEYS[1::-1])

    def run(*args):
        result = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args],
                                capture_output=True, text=True, cwd=tmp_path)
        assert all(s not in result.stdout + result.stderr for s in [PRIVATE, *KEYS, str(tmp_path), "Traceback"])
        return result

    assert "partial_unknown" in run(path, path).stdout
    args = [path, path, "--left-submission", a, "--right-submission", b, "--json"]
    result = run(*args)
    assert result.returncode == 0 and json.loads(result.stdout)["status"] == "identical_subset"
    (a / "units.jsonl").write_text(PRIVATE, encoding="utf-8")
    assert run(*args).returncode == 2
    assert run(path, tmp_path / PRIVATE).returncode == 2
    assert run(path, path, "--" + PRIVATE).returncode == 2
