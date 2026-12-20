"""BNCI 013-2015 internal benchmark. Compare hold budgets in offline replay."""
from __future__ import annotations

import json
import os
from pathlib import Path

from fidetype.ghost.io.pipeline import replay_marker
from fidetype.ghost.io.privacy import Consent

LABEL = "internal benchmark"


def collect(fitted):
    """Keep each person's held-out actions together, including mandatory holds."""
    consent = Consent({"eeg", "ai"})
    people = []
    origin = 0.
    for session in fitted:
        detector = session.detector
        if (detector.state != "error" or tuple(detector.sources) != ("eeg",)
                or detector.window[0] != 0 or detector.window[1] <= 0):
            raise ValueError("expected a post-marker EEG error detector")
        wrong, eeg = [], []
        for run in session.runs:
            for index, label in zip(run.indices, run.labels, strict=True):
                if type(label) is not bool:
                    raise ValueError("expected a Boolean error label")
                result = replay_marker(detector, run.data, run.fs, run.channels, origin, index,
                                       "ai_action", consent, {"licence": LABEL, "condition": "recorded"})
                event = result.event
                quality = event.provenance.get("quality")
                if quality not in ("good", "bad"):
                    raise RuntimeError("missing EEG quality assessment")
                wrong.append(label)
                eeg.append(None if event.abstain or quality == "bad" else event.p)
            origin += run.data.shape[1] / run.fs
        if not wrong:
            raise ValueError("participant has no held-out markers")
        people.append({"wrong": wrong, "eeg": eeg})
    if not people:
        raise ValueError("no held-out participants")
    return people


def main():
    from fidetype.ghost.io.comparison import compare
    from fidetype.ghost.io.recordings import sessions

    root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    report = compare(collect(sessions(root, "errp")))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
