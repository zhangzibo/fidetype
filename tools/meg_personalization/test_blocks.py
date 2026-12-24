"""Only generated SDK caches, including the held-out iterator."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.meg_personalization import blocks as m  # noqa: E402


def score(p, blocks):
    return m.compare_blocks(p, blocks[:-4], blocks[-4:-2], blocks[-2:])


def repin(p, blocks):
    # Exercise semantic checks even when the malformed pair has matching digests.
    refs = tuple(m.Expected(r.identity, r.trials, r.samples, *m.fingerprints(b))
                 for r, b in zip(p.blocks, blocks, strict=True))
    return replace(p, blocks=refs)


def test_sdk_round_trip_and_lazy_access(tmp_path, monkeypatch):
    p, blocks = m.generated()
    for i, b in enumerate(blocks):
        np.savez(tmp_path / f"{i}.npz", data=b.data, sfreq=b.sfreq, ch_names=b.ch_names,
                 ch_types=b.ch_types, ch_pos=b.ch_pos)
        (tmp_path / f"{i}.json").write_text(json.dumps(b.sidecar), encoding="utf-8")

    # Independent extraction by known trial numbers, including a budget crossing blocks.
    rows = [m.trials_from_segments(b.data, b.sfreq, b.sidecar) for b in blocks]
    pool = [r[j] for r in rows[:4] for j in (2, 5)]
    calibration = [rows[4][2], rows[4][5], rows[5][2]]
    expected = m.run.compare(pool, calibration, [rows[6][4], rows[7][4]],
                             sources=p.sources, target=p.target, shots=3, test_trials=2)
    fit, calls, loaded = m.run.fit, [], []

    def track(x, y, initial=None):
        trials = calibration if calls else pool
        raw = np.vstack([t.features for t in trials]).astype(float)
        np.testing.assert_allclose(x, raw / np.linalg.norm(raw, axis=1, keepdims=True))
        np.testing.assert_array_equal(y, np.concatenate([t.labels for t in trials]))
        calls.append(len(x))
        return fit(x, y, initial)

    class Role:
        def __init__(self, start, stop):
            self.indices = range(start, stop)

        def __iter__(self):
            if self.indices.start == 6:
                assert calls == [16, 6, 6]
            return map(load, self.indices)

    def load(i):
        loaded.append(i)
        return m.pp.load_cached_block(tmp_path / f"{i}.npz")

    monkeypatch.setattr(m.run, "fit", track)
    assert m.compare_blocks(p, Role(0, 4), Role(4, 6), Role(6, 8)) == expected
    assert loaded == list(range(8))
    assert set(expected) == {"source_people", "pool_trials", "pool_keys", "calibration_trials",
                             "calibration_keys", "test_trials", "test_keys", "classes", "steps_per_fit", "arms"}


@pytest.mark.parametrize("role", [0, 1, 2])
@pytest.mark.parametrize("change", ["missing", "extra", "reversed", "duplicate"])
def test_exact_roles(role, change):
    p, b = m.generated()
    parts = [b[:4], b[4:6], b[6:]]
    a = parts[role]
    parts[role] = {"missing": a[:-1], "extra": a + a[:1], "reversed": a[::-1],
                   "duplicate": [a[1], *a[1:]]}[change]
    with pytest.raises(ValueError):
        m.compare_blocks(p, *parts)


@pytest.mark.parametrize("change", ["short_plan", "repeat_person", "test_count", "budget", "trial_count",
                                    "samples", "channels", "source", "raw_clock", "version", "mne"])
def test_independent_declarations(change):
    p, blocks = m.generated()
    first = p.blocks[0]
    edits = {"short_plan": dict(blocks=p.blocks[:-1]), "repeat_person": dict(sources=("S18", "S3")),
             "test_count": dict(test_trials=1), "budget": dict(shots=5), "channels": dict(channels=p.channels[::-1]),
             "raw_clock": dict(raw_hz=999.), "version": dict(preprocessing_version="other"),
             "mne": dict(mne_version="x"),
             "source": dict(blocks=(replace(first, source_sha256=p.blocks[1].source_sha256), *p.blocks[1:])),
             "trial_count": dict(blocks=(replace(first, trials=5), *p.blocks[1:])),
             "samples": dict(blocks=(replace(first, samples=899), *p.blocks[1:]))}
    with pytest.raises(ValueError):
        score(replace(p, **edits[change]), blocks)


@pytest.mark.parametrize("change", ["data", "sidecar", "position", "source"])
def test_cache_pair_integrity_even_outside_budget(change):
    p, blocks = m.generated()
    b = blocks[5]
    if change == "data":
        b.data[0, -1] += 1
    elif change == "position":
        b.ch_pos[1, 2] = 1
    elif change == "sidecar":
        b.sidecar["segments"][-1]["key_samples"][0] += 1
    else:
        b.sidecar["source"]["notes"].append("changed")
    with pytest.raises(ValueError):
        score(replace(p, shots=1), blocks)


@pytest.mark.parametrize("change", [
    lambda b, d, s: b.ch_names.reverse(),
    lambda b, d, s: b.ch_types.reverse(),
    lambda b, d, s: setattr(b, "sfreq", 99.),
    lambda b, d, s: d.update(sfreq=50.),
    lambda b, d, s: d.update(participant="P02"),
    lambda b, d, s: d.update(session="ses1"),
    lambda b, d, s: d["source"].update(sfreq_raw=500.),
    lambda b, d, s: d["source"].update(n_times_raw=8999),
    lambda b, d, s: d["source"].update(session_dir="01_demo/1"),
    lambda b, d, s: d["source"].update(log="other"),
    lambda b, d, s: d["preprocessing"]["config"].update(robust_scale=False),
    lambda b, d, s: d["preprocessing"].update(destination_dev_head_t=(2 * np.eye(4)).tolist()),
    lambda b, d, s: d["preprocessing"].update(dev_head_t_out=None),
    lambda b, d, s: d["segments"].pop(),
    lambda b, d, s: d["segments"][0].update(is_training=False),
    lambda b, d, s: d["segments"][2].update(split="test"),
    lambda b, d, s: s.update(trial_idx=3),
    lambda b, d, s: s.update(n_keys_unmatched=1),
    lambda b, d, s: s.update(key_chars=["c"]),
    lambda b, d, s: s.update(key_samples=[60, 40]),
    lambda b, d, s: s.update(start_sample=-1),
    lambda b, d, s: s.update(end_sample=s["end_sample"] + 1),
])
def test_semantic_drift(change):
    p, blocks = m.generated()
    b = blocks[-1]
    change(b, b.sidecar, b.sidecar["segments"][4])
    with pytest.raises(ValueError):
        score(repin(p, blocks), blocks)


def test_sdk_duplicate_directory_even_with_distinct_signal_digests():
    p, blocks = m.generated()
    alias, canonical = next((a, c) for a, c in m.sb.DUPLICATE_SESSION_DIRS.items()
                            if m.sb.subject_number(a) == 4 and m.sb.subject_number(c) == 5)
    p = replace(p, sources=("S4", "S3"), target="S5")
    refs = []
    for i, (r, b) in enumerate(zip(p.blocks, blocks, strict=True)):
        subject, session, block = r.identity
        number = {"S2": 4, "S1": 5, "S3": 3}[subject]
        subject = f"S{number}"
        refs.append(replace(r, identity=(subject, session, block)))
        d = b.sidecar
        d.update(subject=subject, participant=m.sb.participant_id(number))
        log = f"MEG/logs/{subject}-session{session[-1]}_block{block[-1]}_list1.mat"
        folder = canonical if session == "ses2" else f"{number:02d}_demo/1"
        d["source"].update(log=log, session_dir=folder, fif=f"MEG/FIF/{folder}/{block}.fif")
        d["qc"]["log_used"] = log
        if i < 2:
            b.data = blocks[6 + i].data.copy()
            b.data[0, -1] += 1  # Outside every scored window.
    p = replace(p, blocks=tuple(refs))
    assert score(repin(p, blocks), blocks)["test_trials"] == 2
    for b in blocks[:2]:
        b.sidecar["source"].update(session_dir=alias, fif=f"MEG/FIF/{alias}/{b.sidecar['block']}.fif")
    with pytest.raises(ValueError):
        score(repin(p, blocks), blocks)


def test_destination_roundoff_and_displacement():
    p, blocks = m.generated()
    out = blocks[-1].sidecar["preprocessing"]["dev_head_t_out"]
    out[0][3] = 5e-8
    assert score(repin(p, blocks), blocks)["test_trials"] == 2
    out[0][3] = 0.1
    with pytest.raises(ValueError):
        score(repin(p, blocks), blocks)
    out[0][3] = 0.0
    out[0][0] += 2 * float(np.finfo(np.float32).eps)
    with pytest.raises(ValueError):
        score(repin(p, blocks), blocks)


@pytest.mark.parametrize("change", [
    dict(n_meg_events=0, n_matched=0, matched_fraction=0.0),
    dict(n_matched=11, n_unmatched_meg=1, matched_fraction=11 / 12),
    dict(n_meg_events=11), dict(n_log_events=11), dict(n_seq_pairs=2), dict(n_seq_pairs=13),
    dict(n_unmatched_meg=1), dict(n_ramp_dropped=-1), dict(n_keys=12.0),
    dict(n_matched=True), dict(matched_fraction=0.9), dict(key_matched_fraction=True),
    dict(word_matched_fraction=1.0), dict(n_words=1, word_matched_fraction=1.0),
    dict(n_log_events=14, matched_fraction=12 / 14, n_words=2, word_matched_fraction=0.6),
    dict(n_log_events=14, matched_fraction=12 / 14, n_words=2, word_matched_fraction=0.5),
])
def test_inconsistent_alignment(change):
    p, blocks = m.generated()
    blocks[5].sidecar["qc"]["alignment"].update(change)
    with pytest.raises(ValueError):
        score(repin(replace(p, shots=1), blocks), blocks)


def test_sdk_alignment_allows_partial_nonkey_matches():
    # One missing word, one extra MEG event and a matched block trigger.
    keys = [m.sb.KeyPress(65, 97, "a", i, i) for i in range(1, 13)]
    words = [m.sb.Word("a", 0.2), m.sb.Word("a", 0.4)]
    log = m.sb.BlockLog([m.sb.LogTrial(0, "aa", True, keys, words)], [0.1], {"block": 7, "word": 8})
    events = [(100, 0, 7), (200, 0, 8), (500, 0, 9)] + [(i * 1000, 0, 65) for i in range(1, 13)]
    qc = m.sb.align_block(np.array(events), 0, 1000., log).qc
    assert qc["word_matched_fraction"] == 0.5 and qc["matched_fraction"] == 14 / 15
    assert qc["n_unmatched_meg"] == 1
    m._alignment(qc, 12)
    with pytest.raises(ValueError):
        m._alignment({**qc, "word_matched_fraction": 0.0}, 12)


def test_duplicate_recording_in_different_sessions():
    p, blocks = m.generated()
    blocks[-1].data = blocks[5].data.copy()
    with pytest.raises(ValueError):
        score(repin(p, blocks), blocks)


def test_split_recording_provenance():
    p, blocks = m.generated()
    source = blocks[0].sidecar["source"]
    stem = source["fif"][:-4]
    source.update(n_fif_files_read=2, split_parts=[stem + "-1.fif"])
    assert score(repin(p, blocks), blocks)["pool_keys"] == 16
    for name in (stem + "-2.fif", stem[:-1] + "2-1.fif"):
        source["split_parts"] = [name]
        with pytest.raises(ValueError):
            score(repin(p, blocks), blocks)


@pytest.mark.parametrize("case", ["practice", "held_out", "over_budget"])
def test_half_open_windows(case):
    p, blocks = m.generated()
    p = replace(p, shots=1)
    segs = blocks[6 if case == "held_out" else 4].sidecar["segments"]
    if case == "over_budget":
        segs[3] = {**segs[2], "trial_idx": 3}
    neighbor, delta, step = {"practice": (1, 59, 1), "held_out": (5, -60, -1),
                             "over_budget": (3, 90, -1)}[case]
    for shift in (delta, step):
        for field in ("start_sample", "end_sample"):
            segs[neighbor][field] += shift
        plan = repin(p, blocks)
        if shift == delta:
            assert score(plan, blocks)["calibration_keys"] == 2
        else:
            with pytest.raises(ValueError):
                score(plan, blocks)
