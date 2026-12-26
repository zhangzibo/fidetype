"""In-memory writing-only cuts. Use public role counts with generated SDK identities."""
from dataclasses import replace
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pytest
from fidetype.benchmark.tracks import LocalUnit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import cuts, prepare, word_guard  # noqa: E402


@pytest.fixture
def roster(monkeypatch):
    entries, sessions, manifest, pins = [], [], [], {}
    for k, (_, group) in enumerate(groupby(prepare._entries(), key=lambda e: e["g"])):
        roles = [e["s"] for e in group]
        name = f"generated{k}"
        skip = [2, 4, 5, 8] if k < 3 else [2, 4, 5]
        n = len(roles) + len(skip)
        flags = np.isin(np.arange(n), skip)
        go = np.arange(n) * 10 + 3
        extent = int(go[-1]) + 4
        fields = dict(goCueOnsetTimeBin=go, sentenceEndTimeBin=go + 4,
                      numTimeBinsPerSentence=np.full((n, 1), 4.0),
                      sentenceBlockNums=np.ones(n), delayCueOnsetTimeBin=go - 2,
                      blockNumsTimeSeries=np.ones(extent), excludedSentences=flags)
        sessions.append(cuts.Session(name, (extent, 192), fields))
        for role, i in zip(roles, np.flatnonzero(~flags).tolist(), strict=True):
            unit = LocalUnit("trial", f"{name}|{i}", name, "generated|4", role)
            entry = unit.entry("willett-hw")
            entries.append(entry)
            if role == "train":
                pins[entry["h"]] = sha256(np.full((4, 192), k, np.uint8).tobytes()).hexdigest()
            trial = prepare.VerifiedTrial(**entry, session_index=k, n_write=4, frames=4,
                                          sha256=pins.get(entry["h"]))
            manifest.append(cuts.Cut(i, 10 * i + 2, trial))
    monkeypatch.setattr(prepare, "_entries", lambda: entries)
    return tuple(sessions), tuple(manifest), pins


def reject(sessions, manifest, pins, reason):
    loader = Mock()
    with pytest.raises(ValueError, match=reason):
        cuts.prepare_training(sessions, manifest, pins, loader)
    loader.assert_not_called()


def test_complete_zero_tail_preparation(roster):
    sessions, manifest, pins = roster
    # Excluded delay begins exactly at the first unconsumed bin of trial 1.
    sessions[0].fields["delayCueOnsetTimeBin"][2] = 17
    rows = cuts.verify(*roster)
    assert rows == tuple(c.trial for c in manifest)
    assert sum(s.fields["excludedSentences"].sum() for s in sessions) == 33
    store = {r.h: (r.h, np.full((4, 192), r.session_index, np.uint8))
             for r in rows if r.s == "train"}
    seen = []

    def load(key):
        seen.append(key)
        return store[key]

    out = cuts.prepare_training(sessions, manifest, pins, load)
    assert [len(out.roles[s]) for s in ("train", "val", "cal", "test")] == [527, 62, 124, 254]
    assert seen == list(pins) == list(out.roles["train"])
    assert word_guard._roster(tuple(r for r in rows if r.s == "cal")) == out.roles["cal"]
    assert sum(out.train_frames) == 527 * 4
    np.testing.assert_array_equal(out.mean[:7, 0], np.arange(7))
    np.testing.assert_allclose(out.mean[7:], np.mean([r.session_index for r in rows if r.s == "train"]))


@pytest.mark.parametrize("k,i", [(0, 1), (0, 2), (0, 3), (0, -1), (7, 1), (9, -1)])
def test_delay_intersection_including_hidden_and_held_rows(roster, k, i):
    sessions, manifest, pins = roster
    f = sessions[k].fields
    f["delayCueOnsetTimeBin"][i] = f["sentenceEndTimeBin"][i - 1] - 1
    reject(sessions, manifest, pins, "trial_overlap")


def test_inclusive_end_protected_across_roles(roster):
    sessions, manifest, pins = roster
    cut = next(c for c in manifest if c.trial.s == "test")
    f = sessions[cut.trial.session_index].fields
    i = cut.index
    end = f["sentenceEndTimeBin"][i - 1]
    f["goCueOnsetTimeBin"][i] = f["delayCueOnsetTimeBin"][i] = end
    f["sentenceEndTimeBin"][i] = end + 4
    reject(sessions, manifest, pins, "trial_overlap")


@pytest.mark.parametrize("key,value", [
    ("sentenceEndTimeBin", 28), ("goCueOnsetTimeBin", 0), ("delayCueOnsetTimeBin", 24),
    ("numTimeBinsPerSentence", 4.5), ("sentenceBlockNums", np.nan), ("excludedSentences", 2),
])
def test_excluded_boundaries_are_required(roster, key, value):
    sessions, manifest, pins = roster
    fields = sessions[-1].fields
    fields[key] = fields[key].astype(float)
    fields[key][2] = value
    reject(sessions, manifest, pins, "metadata|bounds")


def test_extent_block_and_unknown_boundaries(roster):
    sessions, manifest, pins = roster
    last = sessions[-1]
    for shape in ((last.shape[0], 191), (last.shape[0] - 1, 192)):
        reject(sessions[:-1] + (replace(last, shape=shape),), manifest, pins, "extent")
    f = last.fields
    f["blockNumsTimeSeries"][-2] = 2
    reject(*roster, "writing_block")
    f["blockNumsTimeSeries"][-2] = 1
    f["delayCueOnsetTimeBin"] = f["delayCueOnsetTimeBin"][:-1]
    reject(*roster, "trial_count")
    del f["delayCueOnsetTimeBin"]
    reject(*roster, "metadata_fields")


def test_original_indices_and_full_sdk_order(roster):
    sessions, manifest, pins = roster
    reject(sessions[::-1], manifest, pins, "roster")
    reject(sessions, manifest[:-1], pins, "roster")
    reject(sessions, manifest[:1] + manifest, pins, "roster")
    reject(sessions, manifest[:2][::-1] + manifest[2:], pins, "identity")
    for change in (dict(index=2), dict(start=31), dict(index=3.0)):
        reject(sessions, manifest[:2] + (replace(manifest[2], **change),) + manifest[3:],
               pins, "identity")
    sessions[-1].fields["excludedSentences"][[1, 2]] = [True, False]
    reject(*roster, "roster")


def test_extra_trailing_exclusion_leaves_sdk_ids_unchanged(roster):
    sessions, manifest, pins = roster
    fields = sessions[-1].fields
    for key, v in fields.items():
        if key != "blockNumsTimeSeries":
            fields[key] = np.append(v, v[-1])
    fields["excludedSentences"][-1] = True
    for key in ("goCueOnsetTimeBin", "delayCueOnsetTimeBin", "sentenceEndTimeBin"):
        fields[key][-1] += 10
    n = sessions[-1].shape[0] + 10
    fields["blockNumsTimeSeries"] = np.ones(n)
    reject(sessions[:-1] + (replace(sessions[-1], shape=(n, 192)),), manifest, pins, "roster")


def test_all_metadata_checked_before_first_request(roster):
    sessions, manifest, pins = roster
    for role in ("train", "val", "cal", "test"):
        j = max(i for i, c in enumerate(manifest) if c.trial.s == role)
        cut = manifest[j]
        for change in (dict(fp="changed"), dict(s="excluded"), dict(h="changed"), dict(g="changed"),
                       dict(u="other"), dict(session_index=False), dict(frames=5), dict(n_write=3),
                       dict(sha256="a" * 64)):
            bad = replace(cut, trial=replace(cut.trial, **change))
            reject(sessions, manifest[:j] + (bad,) + manifest[j+1:], pins, "sdk_entry|length|pin")


def test_independent_pins_and_payload_checks(roster):
    sessions, manifest, pins = roster
    last = next(reversed(pins))
    for bad in ({}, dict(pins, extra="a" * 64), {**pins, last: "b" * 64}, {**pins, last: None}):
        reject(sessions, manifest, bad, "training_pin")
    for matrix in (np.zeros((5, 192), np.uint8), np.ones((4, 192), np.uint8),
                   np.zeros((4, 192), float)):
        with pytest.raises(ValueError, match="matrix|features"):
            cuts.prepare_training(*roster, lambda h: (h, matrix))
