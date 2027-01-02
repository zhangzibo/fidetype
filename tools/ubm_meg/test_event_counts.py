"""Generated inputs only."""
from dataclasses import replace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import event_counts as ec
from tools.ubm_meg.test_reconcile import packet, run


def fixture():
    index, blocks = packet()
    blocks[0].mat["pr_trials"]["kp"][1] = {}
    return index, blocks


def test_empty_scipy_struct():
    index, blocks = fixture()
    stub = ec.mat_struct()
    stub._fieldnames = []
    blocks[0].mat["pr_trials"]["kp"][1] = stub
    pair = index["blocks"][0], blocks[0]
    out = ec.audit([pair], expected_blocks=1)
    assert out["fieldless_without_trigger"] == 1 and out["gap_matching_sdk_blocks"] == 1
    stub._fieldnames = ["Keycode"]
    stub.Keycode = 1
    with pytest.raises(ValueError):
        ec.audit([pair], expected_blocks=1)


def test_count_without_modifying_or_admitting():
    index, blocks = fixture()
    row = index["blocks"][0]
    out = ec.audit([(row, blocks[0])], expected_blocks=1)
    assert out["fieldless_without_trigger"] == out["gap_matching_sdk_blocks"] == 1
    assert out["scheduled"] == 7 and out["cached"] == out["sdk_rows"] == 4
    assert out["no_press_trials"] == out["no_trigger_trials"] == 1
    assert blocks[0].mat["pr_trials"]["kp"][1] == {}
    with pytest.raises(ValueError):
        run(index, blocks)  # Strict full-inventory policy is unchanged.


@pytest.mark.parametrize("bad", ["paired", "nested", "fields", "swapped", "extra", "missing", "reassigned"])
def test_refuse_ambiguous_evidence(bad):
    index, blocks = fixture()
    block = blocks[0]
    row = index["blocks"][0]
    p = block.mat["pr_trials"]["kp"]
    if bad == "paired":
        p[0] = {}
    if bad == "nested":
        p[1] = [{}]
    if bad == "fields":
        p[1] = {"Keycode": 0}
    if bad == "swapped":
        block = replace(block, sidecar_name=blocks[1].sidecar_name)
    if bad == "reassigned":
        row["qc"]["log_reassigned"] = True
    pairs = [(row, block)] * (2 if bad == "extra" else 1)
    with pytest.raises(ValueError, match="incomplete event count evidence") as err:
        ec.audit(pairs, expected_blocks=2 if bad == "missing" else 1)
    assert err.value.__context__ is None


def test_aggregates_do_not_hide_position_and_key_errors():
    index, blocks = fixture()
    segments = blocks[0].sidecar["segments"]
    segments.reverse()
    for field in ("key_samples", "key_chars", "key_target_chars"):
        segments[0][field] *= 2
    out = ec.audit([(index["blocks"][0], blocks[0])], expected_blocks=1)
    assert out["reordered_blocks"] == out["key_count_mismatches"] == 1
    assert out["gap_matching_sdk_blocks"] == 0
