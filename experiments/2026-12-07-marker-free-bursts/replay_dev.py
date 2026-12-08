"""Marker-free KT-sEMG development replay. Print counts and timing aggregates only."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from fidetype import trust
from fidetype.adapters import kt_semg
from fidetype.demo.live.keys import normalize
from fidetype.live.build import kt_markers, kt_run_events, kt_segments, kt_text
from fidetype.live.model import load_model
from fidetype.live.onset import load_onset, match_onsets
from fidetype.live.runner import LiveDecoder
from fidetype.live.sources import ArraySource


def replay(data_root):
    # This public CI triplet belongs to the training split. Never enumerate other runs.
    pins = Path(__file__).resolve().parents[2] / "tools/ci/kt-semg-run3.sha256"
    raw = data_root / "raw/kt-semg"
    for line in pins.read_text().splitlines():
        if line and not line.startswith("#"):
            expected, name, *_ = line.split()
            with (raw / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("development data checksum mismatch")
    assets = data_root / "derived/p14-04-live/kt"
    model = load_model(assets / "kt-semg-lda.model.json")
    guard = trust.load(assets / "kt-semg-lda.guard.json", audit_text=False)
    detector = load_onset(data_root / "derived/p4-10-onset/d-lin.onset.json", model.sample_rate, model.channels)
    recording = kt_semg.read_emg_csv(raw / "run3.csv")
    source = ArraySource(recording.emg, kt_semg.SAMPLE_RATE_HZ, speed=0, chunk_s=0.25)
    decoder = LiveDecoder(model, guard, source, timing="detect", detector=detector, segment_pause=2.0)
    stats = decoder.run()

    # Read reference events only for scoring after the marker-free decisions are final.
    events = kt_run_events(raw / "run3.csv", raw / "run3_keys.txt", raw / "run3_ts.txt", recording.n_samples)
    bursts = kt_segments(events)
    ends = [t for t, kind in kt_markers(events, bursts) if kind == "segment_end"]
    decision_ends = [d.t_end for d in decoder.decisions]
    matches = match_onsets(ends, decision_ends, tol=2.0)
    nearest = [min(abs(t - end) for end in ends) for t in decision_ends] if ends else []
    by_decision = {j: i for i, j in matches["pairs"]}
    wrong = unmatched_commits = 0
    for j, decision in enumerate(decoder.decisions):
        if decision.action != "commit":
            continue
        if j not in by_decision:
            unmatched_commits += 1
            continue
        a, b = bursts[by_decision[j]]
        reference = kt_text(events[a:b]).split()
        delivery = normalize(decision.text or "").split()
        expected = reference if decision.complete else reference[:len(delivery)]
        wrong += not delivery or delivery != expected
    errors = matches["errors"]
    return dict(reference_bursts=len(ends), decisions=stats.decisions, commits=stats.commits,
                offers=stats.offers, withholds=stats.withholds, wrong_matched_commits=wrong,
                unmatched_commits=unmatched_commits, matched_ends=matches["tp"], extra_ends=matches["fp"],
                missed_ends=matches["fn"], median_signed_seconds=float(np.median(errors)) if len(errors) else None,
                median_absolute_seconds=float(np.median(abs(errors))) if len(errors) else None,
                median_distance_to_nearest_reference_s=float(np.median(nearest)) if nearest else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    print(json.dumps(replay(parser.parse_args().data_root), allow_nan=False))
