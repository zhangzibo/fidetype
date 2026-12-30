"""Generated schedules and cached segment counts only."""
from copy import deepcopy
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import reconcile as r
from tools.ubm_meg.test_study import roster


def cells(values):
    out = np.empty(len(values), object)
    out[:] = values
    return out


def events(pairs):
    presses, triggers = [], []
    for p, t in pairs:
        # Include backspace and return. Neither is a decoder class.
        records = [dict(Keycode=c, CookedKey=c, Time=j+.25)
                   for j, c in enumerate((65, 8, 13)[:p])]
        presses.append(records[0] if p == 1 else cells(records))
        triggers.append(np.arange(t, dtype=float))
    seq = cells(["generated"] * len(pairs))
    return dict(ntrials=len(pairs)-2, sequences=seq, sequences_tr=seq[:2],
                pr_trials=dict(sequence=seq, kp=cells(presses), keyTrig=cells(triggers),
                               rsvp=cells([[] for _ in pairs]), blockTrig=1.))


MIXED = [(3, 3), (0, 0), (1, 0), (0, 2), (3, 1), (1, 3), (1, 1)]


def packet():
    index, _ = roster()
    blocks = []
    for i, row in enumerate(index["blocks"]):
        pairs = MIXED if not i else [(1, 1)] * 7
        side = {k: row[k] for k in ("subject", "participant", "session", "block")}
        log = f"MEG/logs/{row['subject']}-session{row['session'][-1]}_{row['block']}_list1.mat"
        rows = []
        for j, (p, t) in enumerate(pairs):
            if p and t:
                rows.append(dict(trial_idx=j, is_training=j < 2, key_samples=list(range(min(p, t))),
                                 key_chars=[None]*min(p, t), key_target_chars=[None]*min(p, t)))
        qc = dict(log_used=log, log_reassigned=False)
        row.update(n_segments=len(rows), n_test_trials=sum(not x["is_training"] for x in rows),
                   qc=qc, split_counts=dict(train=len(rows), val=0, test=0))
        side.update(segments=rows, schema=1, source=dict(log=log), qc=qc.copy())
        blocks.append(r.Block(log, row["sidecar"], events(pairs), side))
    return index, blocks


def run(index, blocks):
    return r.reconcile(index, blocks, expected_index_sha256=r.release._digest(index))


@pytest.mark.parametrize("pairs", [MIXED, [(p, t) for p in range(4) for t in range(4)]])
def test_real_sdk_in_memory(pairs):
    sio = pytest.importorskip("scipy.io")
    buf = BytesIO()
    sio.savemat(buf, dict(events(pairs), ntrials=float(len(pairs)-2)))
    buf.seek(0)
    mat = sio.loadmat(buf, simplify_cells=True)
    with patch.object(sio, "loadmat", return_value=mat) as read:
        log = r.sb.parse_log("generated")
        read.assert_called_once_with("generated", simplify_cells=True)
    samples = {tr.idx: 100 + np.arange(len(tr.keys)) for tr in log.trials}
    segments = r.pp.build_segments(log, samples, 100., 100., 500)
    counts = r.Counter()
    n, expected = r._schedule(mat, counts)
    assert n == len(pairs)
    assert list(expected.items()) == [(s["trial_idx"], len(s["key_samples"])) for s in segments]
    assert sum(expected.values()) == sum(len(t.keys) for t in log.trials)
    assert counts["presses"] == sum(p for p, _ in pairs)
    assert counts["triggers"] == sum(t for _, t in pairs)
    index, blocks = packet()
    row = index["blocks"][0]
    row.update(n_segments=len(segments), n_test_trials=sum(not s["is_training"] for s in segments))
    blocks[0] = replace(blocks[0], mat=mat)
    blocks[0].sidecar["segments"] = segments
    out = run(index, blocks)
    assert out["row_mismatch_blocks"] == out["index_practice_mismatch_blocks"] == 0
    assert out["sdk_rows"] == out["cached"] == 79*7 + len(segments)


def test_omissions_and_truncation():
    out = run(*packet())
    assert all(type(n) is int for n in out.values())
    assert out["blocks"] == 80 and out["scheduled"] == 560
    assert out["sdk_rows"] == out["indexed"] == out["cached"] == 557
    assert out["sdk_keys"] == out["cached_keys"] == 559
    assert out["unpaired_presses"] == 3 and out["unpaired_triggers"] == 4
    for name in ("zero_event_trials", "no_trigger_trials", "no_press_trials", "press_excess_trials",
                 "trigger_excess_trials", "schedule_exceeds_index_blocks", "gap_matching_sdk_blocks",
                 "unpaired_event_blocks", "gap_unpaired_blocks"):
        assert out[name] == 1
    assert out["missing_cached_rows"] == out["reordered_blocks"] == 0


def test_gap_totals_separate_sdk_omissions_from_lost_cache_rows():
    index, blocks = packet()
    # Three SDK omissions in the first block, then twelve missing cached
    # rows across seven more. Equal totals alone cannot distinguish them.
    for i in range(1, 8):
        lost = 2 if i <= 5 else 1
        del blocks[i].sidecar["segments"][-lost:]
        row = index["blocks"][i]
        row["n_segments"] -= lost
        row["n_test_trials"] -= lost
        row["split_counts"]["train"] -= lost
    blocks[8].sidecar["segments"].pop()
    out = run(index, blocks)
    assert out["schedule_exceeds_index_blocks"] == 8
    assert out["scheduled"] - out["indexed"] == 15
    assert out["gap_matching_sdk_blocks"] == 1
    assert out["gap_zero_event_trials"] == out["gap_no_trigger_trials"] == out["gap_no_press_trials"] == 1
    assert out["gap_missing_cached_rows"] == 12 and out["missing_cached_rows"] == 13
    assert out["gap_unexpected_cached_rows"] == 0


def test_same_counts_can_hide_wrong_rows():
    index, blocks = packet()
    rows = blocks[0].sidecar["segments"]
    rows[1]["trial_idx"] = 2
    rows[-1]["is_training"] = True
    rows.reverse()
    # A different block also has a lost row and a changed key count.
    rows = blocks[1].sidecar["segments"]
    rows.pop(2)
    for k in ("key_samples", "key_chars", "key_target_chars"):
        rows[-1][k] *= 2
    out = run(index, blocks)
    assert out["missing_cached_rows"] == out["row_mismatch_blocks"] == 2
    assert out["unexpected_cached_rows"] == out["key_count_mismatches"] == 1
    assert out["practice_mismatches"] == out["reordered_blocks"] == 1
    assert out["index_count_mismatch_blocks"] == out["sdk_count_mismatch_blocks"] == 1
    assert not out["gap_matching_sdk_blocks"]


def test_index_pin_and_complete_membership():
    index, blocks = packet()
    pin = r.release._digest(index)
    for bad in (blocks[:-1], blocks + blocks[:1], blocks[::-1], [blocks[0], *blocks[:-1]],
                [replace(blocks[0], log_name=blocks[1].log_name), *blocks[1:]]):
        with pytest.raises(ValueError):
            r.reconcile(index, bad, expected_index_sha256=pin)
    index["blocks"][0]["n_segments"] += 1
    with pytest.raises(ValueError):
        r.reconcile(index, blocks, expected_index_sha256=pin)


@pytest.mark.parametrize("issue", ["identity", "log", "reassigned", "count", "fraction", "schedule", "missing",
                                    "trailing", "nested", "boolean", "infinite", "masked", "empty",
                                    "index", "duplicate", "practice", "ambiguous"])
def test_malformed_rejected_privately(issue):
    index, blocks = packet()
    b = blocks[-1]
    pr = b.mat["pr_trials"]
    rows = b.sidecar["segments"]
    if issue == "identity":
        b.sidecar["participant"] = "private-marker"
    elif issue == "log":
        b.sidecar["source"]["log"] = "private-marker"
    elif issue == "reassigned":
        b.sidecar["qc"]["log_reassigned"] = True
    elif issue == "count":
        b.mat["ntrials"] = True
    elif issue == "fraction":
        b.mat["ntrials"] = 5.5
    elif issue == "schedule":
        pr["sequence"] = pr["sequence"][:-1]
    elif issue == "missing":
        pr["kp"] = pr["kp"][:-1]
    elif issue == "trailing":
        pr["kp"][0] = [pr["kp"][0], dict(Keycode=1)]
    elif issue == "nested":
        pr["kp"][0] = [pr["kp"][0], "private-marker"]
    elif issue == "boolean":
        pr["kp"][0]["Keycode"] = True
    elif issue == "infinite":
        pr["keyTrig"][0] = [1., np.inf]
    elif issue == "masked":
        pr["keyTrig"][0] = np.ma.array([1.], mask=True)
    elif issue == "empty":
        rows[0]["key_samples"] = []
    elif issue == "index":
        rows[0]["trial_idx"] = False
    elif issue == "duplicate":
        rows.append(deepcopy(rows[0]))
    elif issue == "practice":
        rows[0]["is_training"] = 1
    else:
        rows[0]["key_chars"] *= 2
    with pytest.raises(ValueError) as exc:
        run(index, blocks)
    assert "private-marker" not in repr(exc.value) and exc.value.__context__ is None
