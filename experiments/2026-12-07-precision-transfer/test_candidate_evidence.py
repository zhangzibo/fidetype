import json
from pathlib import Path
import sys
import traceback

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from candidate_evidence import checkpoint_counts, sentence_exact, write_arm
from fit_counterbalanced import BETAS, fit_pair
from prepare_selector_inputs import prepare
from produce_counterbalanced import fingerprint, roster_hash


def scores(tokens):
    matrix = np.full((len(tokens), 41), -np.inf)
    for time, token in enumerate(tokens):
        matrix[time, token] = 0
    return matrix


def test_greedy_valid_frames_and_raw_edit_count():
    matrix = scores([2, 2, 0, 2, 40, 3, 1])
    matrix[5, 1] = 0  # Tied with 3: historical argmax takes the first column.
    matrix[-1] = np.nan  # Padding outside the model's output length.
    assert checkpoint_counts(matrix, 6, [2, 2, 40, 1]) == {"edits": 0, "phones": 4}
    assert checkpoint_counts(matrix, 6, [2]) == {"edits": 3, "phones": 1}
    assert checkpoint_counts(matrix, 0, [40]) == {"edits": 1, "phones": 1}


@pytest.mark.parametrize("nbest,ref,expected", [
    ([], "", True), ([], "x", False), (["other", "x"], "x", False),
    ([" a"], "a", False), (["A"], "a", False), (["é"], "e\u0301", False), (["a b"], "a b", True),
])
def test_literal_top_one(nbest, ref, expected):
    assert sentence_exact(nbest, ref) == {"exact": expected}


def test_single_arm_lookup_and_frozen_selector_round_trip(tmp_path):
    roles = {}
    for role in ("x", "y", "untouched"):
        ids = [fingerprint([role, i]) for i in range(2)]
        roles[role] = [dict(block=fingerprint("block"), ids=ids, roster=roster_hash(ids))]
    epochs = [dict(checkpoint=fingerprint(i), artifacts={b: fingerprint([i, b]) for b in BETAS})
              for i in range(21)]
    candidates = dict(checkpoint=[e["checkpoint"] for e in epochs], artifact=list(epochs[0]["artifacts"].values()))
    packets, roots = {}, {}
    for arm in ("a", "b"):
        packet = packets[arm] = prepare(roles, arm)
        root = roots[arm] = tmp_path / arm
        reads = []
        winner = epochs[0]["artifacts"]["0" if arm == "a" else "2"]

        def lookup(kind, item, candidate):
            reads.append((item, candidate))
            assert item in packet["visible_ids"][0]
            row = dict(item=item, candidate=candidate)
            if kind == "checkpoint":
                return dict(row, log_probs=scores([1, 0, 1]), frames=3, reference=[1, 1])
            return dict(row, texts=["generated-private" if candidate == winner else ""], reference="generated-private")

        write_arm(packet, candidates, lookup, root)
        expected = [(i, c) for i in packet["visible_ids"][0] for group in candidates.values() for c in group]
        assert reads == expected
        assert set(root.rglob("*.json")) == {root / i / (c + ".json") for i, c in expected}
        for item, candidate in expected:
            data = json.loads((root / item / (candidate + ".json")).read_bytes())
            stats = {"edits": 0, "phones": 2} if candidate in candidates["checkpoint"] else {"exact": candidate == winner}
            assert data == dict(item=item, candidate=candidate, **stats)
    result = fit_pair(dict(training=fingerprint("training"), epochs=epochs), packets, roots)
    assert result["a"]["artifact"] == epochs[0]["artifacts"]["0"]
    assert result["b"]["artifact"] == epochs[0]["artifacts"]["2"]


def test_no_partial_output_or_private_error(tmp_path):
    ids = [fingerprint(0), fingerprint(1)]
    packet = dict(visible_ids=[ids], visible_rosters=[roster_hash(ids)])
    candidates = dict(checkpoint=[], artifact=[fingerprint("candidate")])

    def lookup(kind, item, candidate):
        if item == ids[1]:
            raise RuntimeError("generated-private")
        return dict(item=item, candidate=candidate, texts=[], reference="")

    with pytest.raises(ValueError, match="^Candidate evidence unavailable or invalid.$"):
        write_arm(packet, candidates, lookup, tmp_path / "arm")
    assert not list(tmp_path.iterdir())
    packet["visible_rosters"] = [fingerprint("wrong order")]
    with pytest.raises(ValueError, match="invalid exposure"):
        write_arm(packet, candidates, lambda *_: pytest.fail("read before roster validation"), tmp_path / "arm")


@pytest.mark.parametrize("field", ["candidate", "item"])
def test_reader_cannot_substitute_identity(field, tmp_path):
    ids = [fingerprint(0)]
    packet = dict(visible_ids=[ids], visible_rosters=[roster_hash(ids)])
    candidates = dict(checkpoint=[], artifact=[fingerprint("pipeline")])

    def swapped(kind, item, candidate):
        row = dict(item=item, candidate=candidate, texts=[], reference="")
        row[field] = fingerprint("other")
        return row

    with pytest.raises(ValueError, match="Candidate evidence unavailable or invalid"):
        write_arm(packet, candidates, swapped, tmp_path / "arm")
    assert not list(tmp_path.iterdir())


def test_record_write_failure_is_private_and_cleans_staging(tmp_path, monkeypatch):
    ids = [fingerprint(0), fingerprint(1)]
    packet = dict(visible_ids=[ids], visible_rosters=[roster_hash(ids)])
    candidate = fingerprint("candidate")
    dump = json.dump
    written = []

    def fail_second(row, stream, **kwargs):
        dump(row, stream, **kwargs)
        written.append(row["item"])
        if len(written) == 2:
            raise OSError(28, "generated filesystem failure", stream.name)

    def lookup(kind, item, candidate):
        return dict(item=item, candidate=candidate, texts=[], reference="")

    monkeypatch.setattr(json, "dump", fail_second)
    with pytest.raises(OSError) as caught:
        write_arm(packet, dict(checkpoint=[], artifact=[candidate]), lookup, tmp_path / "arm")
    assert written == ids
    assert not list(tmp_path.iterdir())
    assert str(caught.value) == "Candidate evidence filesystem operation failed."
    diagnostic = "".join(traceback.format_exception(caught.value))
    for private in (str(tmp_path), *ids, candidate, "generated filesystem failure"):
        assert private not in diagnostic
