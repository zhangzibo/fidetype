"""Generated scorecards and private input folders only."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from preview_rules import preview
from test_compare_coverage import KEYS, PRIVATE, card, submission


def entry(tmp, name, keys=KEYS[:2], score=10, *, track="b2t25-t15", total=5,
          hits=None, use="train", streams=False, digest="a"):
    result = card(len(keys), total, track)
    result.update(entry_id=name, status="scored", controls={"passed": True}, metrics={"ewpm": {"value": score}})
    result["track_info"]["split_digest"] = digest * 64
    folder = submission(tmp / name, result, keys, streams=streams)
    path = folder / "submission.json"
    manifest = json.loads(path.read_text())
    count = max((hits or {}).values(), default=0)
    block = dict(version="overlap-check/1", n_scored_units=len(keys), n_overlapping_units=count,
                 declared="none", findings=[], unchecked=[], text_checked=True,
                 status="overlap" if count else "pass", passed=not count)
    manifest["training_data"] = "none"
    if hits is not None:
        block.update(declared="listed", by_kind=hits, by_use={use: count})
        mapped = "possible id" in hits
        decl = {}
        for kind, value in hits.items():
            source = "unit_ids" if kind == "id" else "text_hashes"
            if mapped:
                source = "b2t25-hdf5"
                decl["sources"] = [dict(dataset=source, use=use, partitions=["train"])]
            else:
                decl[source] = {use: ["f" * 16]}
            block["findings"].append(dict(source=source, partition="train" if mapped else None,
                                          use=use, kind=kind, n_units=value))
        manifest["training_data"] = decl
    result["overlap_check"] = block
    path.write_text(json.dumps(manifest))
    return result, folder


def test_rank_only_equal_groups(tmp_path):
    inputs = [entry(tmp_path, "a"), entry(tmp_path, "b", KEYS[1::-1], 11, streams=True),
              entry(tmp_path, "c", score=11), entry(tmp_path, "d", KEYS[1:3], 50),
              entry(tmp_path, "e", KEYS[:5], 15), entry(tmp_path, "f", KEYS[:5], 14),
              entry(tmp_path, "g", digest="b"), entry(tmp_path, "h", track="kt-semg")]
    rows = preview(inputs)["rows"]
    assert [r["rank"] for r in rows] == [3, 1, 1, None, 1, 2, None, None]
    assert rows[0]["group"] != rows[4]["group"]
    assert rows[0]["covered"] == 2 and rows[0]["total"] == 5
    assert rows[4]["reason"] == "full"


def test_prompt_and_target_identity(tmp_path):
    def prompt(name, index):
        return entry(tmp_path, name, [KEYS[0] + "#" + str(index)], track="emg2qwerty")

    a, b, c = prompt("a", 0), prompt("b", 1), prompt("c", 0)
    c[0]["target"] = {"name": "intended_text", "version": "intended-text/1"}
    path = c[1] / "submission.json"
    path.write_text(json.dumps(dict(json.loads(path.read_text()), target="intended_text")))
    assert all(r["rank"] is None for r in preview([a, b, c])["rows"])


@pytest.mark.parametrize("use", ["train", "tune", "calibration"])
def test_mapped_overlap_precedence_and_unseen(tmp_path, use):
    def mapped(name, same=0, possible=0):
        return entry(tmp_path, name, hits={"id": same, "possible id": possible, "text": 2}, use=use)

    inputs = [mapped("same", 1), mapped("possible", 0, 1), mapped("repeat"), entry(tmp_path, "clean")]
    rows = preview(inputs)["rows"]
    assert [r["overlap"] for r in rows] == ["same_trial", "possible_trial", "repeat_warning", "declared_none"]
    assert rows[2]["overlap_counts"]["text"] == 2
    assert [r["rank"] for r in rows] == [None, None, 1, 1]
    unseen = preview(inputs, unseen=True)
    assert unseen["variant"] == "unseen_text" and unseen["rows"][2]["overlap"] == "text_restricted"
    assert all(r["rank"] is None for r in unseen["rows"])


def test_missing_proof_and_other_tracks(tmp_path):
    entries = [entry(tmp_path, "text", hits={"text": 1}),
               entry(tmp_path, "other", track="b2t24-t12", hits={"text": 1, "id": 0}),
               entry(tmp_path, "untested", hits={"id": 0, "text": 1}),
               entry(tmp_path, "none"), entry(tmp_path, "controls"), entry(tmp_path, "unknown"),
               entry(tmp_path, "badscore", score=float("nan")), entry(tmp_path, "clean")]
    entries[2][0]["overlap_check"]["unchecked"] = [PRIVATE]
    entries[3] = entries[3][0], None
    entries[4][0]["controls"]["passed"] = False
    del entries[5][0]["overlap_check"]
    rows = preview(entries)["rows"]
    assert [r["overlap"] for r in rows[:3]] == ["unknown", "text_restricted", "unknown"]
    assert rows[3]["reason"] == "no_key_proof"
    assert all(r["rank"] is None for r in rows)


def test_conflicting_manifest_and_overlap_summary(tmp_path):
    a, b = entry(tmp_path, "a", hits={"id": 0, "text": 1}), entry(tmp_path, "b")
    assert preview([a, b])["rows"][0]["rank"] == 1
    path = a[1] / "submission.json"
    manifest = json.loads(path.read_text())
    manifest["training_data"]["unit_ids"]["train"] = [KEYS[0]]
    path.write_text(json.dumps(manifest))
    assert preview([a, b])["rows"][0]["reason"] == "training_unverified"
    a[0]["overlap_check"]["by_kind"]["id"] = 1
    with pytest.raises(ValueError):
        preview([a, b])


def test_multi_entry_conflicts(tmp_path):
    inputs = [entry(tmp_path, str(i), KEYS[i:i+1], total=2) for i in range(3)]
    with pytest.raises(ValueError):
        preview(inputs)
    with pytest.raises(ValueError):
        preview([inputs[0], inputs[0]])


def test_opt_in_cli_keeps_private_inputs_local(tmp_path):
    script = Path(__file__).with_name("preview_rules.py")
    args = []
    for name in (PRIVATE, PRIVATE + "-2"):
        score, folder = entry(tmp_path, name)
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(score))
        args.extend(["--future", path, folder])

    def run(*flags):
        proc = subprocess.run([sys.executable, "-I", "-B", str(script), *flags], cwd=tmp_path,
                              capture_output=True, text=True)
        assert all(x not in proc.stderr + proc.stdout for x in (PRIVATE, *KEYS, "a" * 64, str(tmp_path)))
        return proc

    assert run().returncode == 2
    result = json.loads(run(*args).stdout)
    assert result["proposal_only"] and result["rows"][0]["rank"] == 1
    path.write_text(PRIVATE)
    assert run(*args).returncode == 2
