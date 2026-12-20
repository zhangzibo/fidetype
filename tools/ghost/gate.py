"""BNCI 013-2015 internal benchmark. Replay only. No agent is connected."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

from fidetype.ghost.io.action_gate import Outcomes, THRESHOLDS, route
from fidetype.ghost.io.pipeline import epoch_for, replay_marker
from fidetype.ghost.io.privacy import Consent

LABEL = "internal benchmark"


def assess(fitted):
    counters = {condition: {risk: Outcomes() for risk in THRESHOLDS}
                for condition in ("recorded", "shifted", "flat", "unplugged")}
    abstained = dict.fromkeys(counters, 0)
    bad_quality = dict.fromkeys(counters, 0)
    subjects = runs = dropped = trials = 0
    consent = Consent({"eeg", "ai"})
    origin = 0.
    for session in fitted:
        subjects += 1
        detector = session.detector
        if detector.state != "error" or detector.window[0] != 0 or detector.window[1] <= 0:
            raise ValueError("expected a post-marker error detector")
        for run in session.runs:
            runs += 1
            dropped += run.dropped
            n = len(run.indices)
            if n < 2:
                raise ValueError("cannot shift a singleton recording")
            for pos, (index, wrong) in enumerate(zip(run.indices, run.labels, strict=True)):
                trials += 1
                # Shift the complete signal window by half a run. Keep the
                # original action time, reference channels and ground truth.
                donor = run.indices[(pos + n // 2) % n]
                shifted = epoch_for(detector, run.data, run.fs, run.channels, origin,
                                    donor, "ai_action")
                # Simulate one unplugged lead on the original trial. Preserve
                # every other channel, the marker and the detector's montage.
                original = epoch_for(detector, run.data, run.fs, run.channels, origin,
                                     index, "ai_action")
                unplugged = original.data.copy()
                unplugged[0] = 0
                t = origin + index / run.fs
                for condition, data, channels, base, at in (
                    ("recorded", run.data, run.channels, origin, index),
                    ("shifted", shifted.data, shifted.channels, t, 0),
                    ("flat", np.zeros_like(original.data), original.channels, t, 0),
                    ("unplugged", unplugged, original.channels, t, 0),
                ):
                    result = replay_marker(detector, data, run.fs, channels, base, at,
                                           "ai_action", consent,
                                           {"licence": LABEL, "condition": condition})
                    event = result.event
                    quality = event.provenance.get("quality")
                    if quality not in ("good", "bad"):
                        raise RuntimeError("missing EEG quality assessment")
                    bad_quality[condition] += int(quality == "bad")
                    abstained[condition] += int(event.abstain)
                    for tier, table in counters[condition].items():
                        decision = route(event, tier)
                        if event.abstain or quality == "bad":
                            expected = "block" if tier == "irreversible" else "confirm"
                            if decision != expected:
                                raise RuntimeError("unsafe route on bad quality or abstention")
                        table.add(decision, wrong)
            origin += run.data.shape[1] / run.fs
    if not trials:
        raise ValueError("no held-out markers")
    return {"licence": LABEL, "subjects": subjects, "runs": runs, "trials": trials,
            "dropped": dropped, "abstained": abstained, "bad_quality": bad_quality,
            "thresholds": THRESHOLDS,
            "rates": "exact [numerator, denominator], zero denominator means undefined",
            "conditions": {key: {tier: table.report() for tier, table in tables.items()}
                           for key, tables in counters.items()}}


if __name__ == "__main__":
    from fidetype.ghost.io.recordings import sessions

    root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    print(json.dumps(assess(sessions(root, "errp")), indent=2))
