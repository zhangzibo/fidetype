"""Generated full-track T12 replay, in memory only. No entry or certificate.

The public split checks roster declarations only. The caller must separately
verify source bytes, SDK unit mapping and fingerprints, unpadded bin counts,
session preprocessing, decoder provenance and strict train/cal/test isolation.
A callable is not a sandbox. It must be frozen, reset per trial, and blind to
condition, order and test labels. Any real use needs separate authorization,
a reviewed calibration design and evidence for the actual commit risk.
"""
import hashlib
from pathlib import Path

import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.benchmark import scorecard, tracks

TRACK = "b2t24-t12"
_DIGEST = "fd5ecd37ce7061e86da1792dc9496d67f4edd61d3f83211d29b1ff4126143d14"


def _roster(entries, expected):
    remaining = expected.copy()
    for row in entries:
        if (type(row) is not dict or not all(type(v) is str for v in row.values())
                or remaining.pop(row.get("h"), None) != row):
            raise ValueError("duplicate, foreign or mismatched split entry")
    if remaining or len(expected) != 880:
        raise ValueError("incomplete T12 split")


def _inputs(read, key, group):
    unit, session, bins, x = read(key)
    if (type(unit) is not str or unit != key or type(session) is not str or session != group
            or type(bins) is not int or bins <= 0
            or type(x) is not np.ndarray or x.shape != (bins, 512)
            or x.dtype not in (np.float16, np.float32) or not np.isfinite(x).all()):
        raise ValueError("invalid T12 feature identity, extent or values")
    return x.astype(np.float32, order="C")


def _text(read, key):
    unit, text = read(key)
    text = normalize_words(text) if type(text) is str else ""
    if type(unit) is not str or unit != key or not text:
        raise ValueError("invalid T12 reference")
    return text


def _variants(key, x):
    # Same SHA-256 seed and whole-bin permutation as 2026-12-17-input-controls.
    seed = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
    order = np.random.default_rng(seed).permutation(len(x))
    return {"real": x, "shuffled": x[order], "zeros": np.zeros_like(x)}


def replay(calibration, test, *, features, reference, fit):
    """Check full SDK entry dicts, then fit once and return only SDK aggregates.

    features(h) returns (h, group, original_bin_count, array) after fixed
    normalization/clipping, before padding, smoothing or session transforms.
    reference(h) returns (h, text). fit must consume its single-pass iterable
    of (h, group, float32_array, text) and return policy(h, group, array)
    producing a scorecard.unit_row dict. Use commit_events and complete=False
    for prefixes. All test outputs precede the first test reference read.
    """
    split = tracks.load_split(TRACK)
    if split["digest"] != _DIGEST or tracks.check_split(split):
        raise ValueError("unexpected SDK split")
    cal = {e["h"]: e for e in split["entries"] if e["s"] == "cal"}
    scored = scorecard.scored_entries(split)
    _roster(calibration, cal)
    _roster(test, scored)

    seen = 0

    def rows():
        nonlocal seen
        for key, entry in cal.items():
            group = entry["g"]
            x = _inputs(features, key, group)
            text = _text(reference, key)
            seen += 1
            yield key, group, x, text

    policy = fit(rows())
    if seen != len(cal) or not callable(policy):
        raise ValueError("one frozen policy must consume the complete calibration set")

    outputs = {kind: {} for kind in ("real", "shuffled", "zeros")}
    seconds = {}
    for key, entry in scored.items():
        group = entry["g"]
        x = _inputs(features, key, group)
        seconds[key] = len(x) * 0.02
        for kind, inputs in _variants(key, x).items():
            row = policy(key, group, inputs)
            if type(row) is not dict or type(row.get("unit")) is not str or row["unit"] != key:
                raise ValueError("missing or mismatched policy output")
            outputs[kind][key] = scorecard._row_output(row, "T12 replay")

    truth = {h: {"text": _text(reference, h), "neural_s": seconds[h]} for h in scored}
    manifest = scorecard.manifest_dict(
        TRACK, {"name": "generated", "weights_licence": "not released"},
        regime="session-calibrated", controls={"shuffled": "time bins", "zeros": "zero input"},
        training_data={"sources": [{"dataset": TRACK, "partitions": ["cal"], "use": "calibration"}]})
    # Same in-memory SDK path as hub.card_replay. No declared guarantee.
    card = scorecard._score_outputs(
        TRACK, Path("generated"), truth, scorecard.parse_manifest(manifest), split,
        lambda kind: (outputs[kind], {"format": "units-jsonl", "n_rows": len(outputs[kind])}),
        B=scorecard.DEFAULT_B, seed=0)
    speed = card["safe_wpm_v02"]
    fields = ("definition", "status", "value", "unguarded_wpm", "no_bci_wpm", "n_trials",
              "n_commits", "n_prefix_commits", "n_wrong_commits", "n_correct_commits",
              "committed_correct_words", "total_words", "minutes_neural", "minutes_correction")
    return {
        "generated_only": True, "track": TRACK, "n_cal": seen,
        "n_sessions": len({e["g"] for e in scored.values()}),
        "coverage": card["coverage"], "ci": card["ci"], "cer": card["metrics"]["cer"],
        "controls": card["controls"],
        "safe_wpm_v02": {**{k: speed[k] for k in fields},
                         "minutes_reading": speed["reading_cost"]["minutes_reading"]},
    }
