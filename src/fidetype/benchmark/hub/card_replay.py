"""Local replay of the published T15 always-commit card (archive revision 836b6979).

The original recipe describes its historical rescore. Preserve those authenticated
metadata bytes in the archive comparison, and report the running adapter separately.
Only the original manifest metadata is used. Predictions, decisions, controls and
truth are rebuilt in memory from the registered Dryad pickle.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from fidetype.adapters import b2t25
from fidetype.benchmark import scorecard as sc
from fidetype.benchmark import tracks
from fidetype.benchmark.hub.recipe import adapter_id, card_json
from fidetype.benchmark.submission import TrialOutput
from fidetype.trust.guard import shuffle_stream, uniform_stream
from fidetype.trust.policy import AlwaysCommitPolicy, PolicyInputs

TRACK = "b2t25-t15"
ENTRY = TRACK + "/published/always-commit"
SOURCE = ENTRY.replace("/", "__")
# Canonical JSON hashes of metadata only. Neither hash covers a measurement.
RECIPE_SHA = "6862975dde9ba3e985c9112d2fcd8ef60ba705269b46071364a4137c4cfc76ee"
MANIFEST_SHA = "d3c9928c73ca5e09ba1c0b7b92777f249d5f46b6b8e6e0521d6e243164d36573"
# tools/benchmark/add_decisions.py (836b6979).
DECISIONS_NOTE = ("2026-12-03: added the decisions block (commit, offer and withhold counts) after scoring. "
                  "The counts come from the action of each scored unit in the same submission, so they equal "
                  "what the scorer writes. No other number changed.")


def _digest(value):
    return hashlib.sha256(card_json(value).encode("utf-8")).hexdigest()


def _replay(data, split):
    pkl = data / "t15_copyTask.pkl" if data.is_dir() else data
    local = tracks.local_units(TRACK, pkl)
    report = tracks.verify_units(split, local)
    if not report.ok:
        raise ValueError(report.summary())
    selected = tracks.select_units(split, local, "test")
    trials = b2t25.load_copytask(pkl, verify=True)
    rng = np.random.default_rng(0)
    policy = AlwaysCommitPolicy()
    truth = {}
    conditions = {}
    for kind in ("real", "shuffled", "zeros"):
        outputs = {}
        for unit in selected:
            trial = trials[unit.ref["index"]]
            h = tracks.id_hash(TRACK, unit.id)
            stream = b2t25.to_symbol_stream(b2t25.trial_stream(trial))
            if kind == "real":
                truth[h] = {"text": unit.payload, "group": unit.group, "neural_s": trial.speech_duration_s}
            elif kind == "shuffled":
                stream = shuffle_stream(stream, rng)
            else:
                stream = uniform_stream(stream, rng, 0.05)
            # The published decoder supplies a fixed final hypothesis by trial
            # index for every condition. The baseline needs no calibrated score.
            published = trials[stream.meta["fidetype.trial_index"]].decoded_sentence
            decision = policy.decide(PolicyInputs((b2t25.normalize_words(published),), np.nan, ()),
                                     final_attempt=True)
            outputs[h] = TrialOutput(h, list(decision.shown_candidates), decision.action.value.lower(), 1)
        conditions[kind] = outputs, {"n_rows": len(outputs), "format": "units-jsonl"}
    return truth, conditions


def rerun_card(card: str | Path, data: str | Path, submission: str | Path | None = None,
               out: str | Path | None = None) -> int:
    """Return zero only for a byte-identical archive. Write only a verified aggregate to a new path."""
    reference = Path(card).read_bytes()
    expected = json.loads(reference)
    recipe = expected.get("rerun")
    if expected.get("entry_id") != ENTRY or _digest(recipe) != RECIPE_SHA:
        raise ValueError("replay supports the registered published T15 always-commit recipe only")
    if submission is None:
        # Recover only the input declaration from the published metadata.
        # Verify it independently against the original local submission.
        declaration = sc.manifest_dict(TRACK, expected["decoder"], policy=expected["policy"],
                                       guarantee={"method": "none"}, regime=expected["regime"],
                                       controls=expected["controls"]["basis"], submitter=expected["submitter"],
                                       notes=expected["notes"][0])
        declaration["entry_id"] = ENTRY
    else:
        declaration = json.loads((Path(submission) / "submission.json").read_bytes())
    if _digest(declaration) != MANIFEST_SHA:
        raise ValueError("submission manifest differs from the historical T15 declaration")
    split = tracks.load_split(TRACK)
    if tracks.entries_digest(split["entries"]) != recipe["track"]["digest"] or tracks.check_split(split):
        raise ValueError("registered split differs from the card recipe")
    truth, outputs = _replay(Path(data), split)
    result = sc._score_outputs(TRACK, Path(SOURCE), truth, sc.parse_manifest(declaration), split, outputs.get,
                               B=recipe["scorer"]["B"], seed=recipe["scorer"]["seed"])
    # This card predates the overlap field. Its pinned manifest had no
    # declaration. Fail closed if the current scorer reports anything else.
    overlap = result.pop("overlap_check")
    overlap_note = f"Train / test overlap not checked (P6-10): {overlap['message']}"
    if overlap["status"] != "not checked" or result["notes"] != [declaration["notes"], overlap_note]:
        raise ValueError("unexpected overlap evidence or notes for the historical manifest")
    result["notes"] = [declaration["notes"], DECISIONS_NOTE]
    result["rerun"] = recipe
    payload = card_json(result).encode("utf-8")
    if payload != reference:
        raise ValueError("replayed card differs from the reference bytes")
    if out is not None:
        with Path(out).open("xb") as target:
            target.write(payload)
    print(f"Replay matched {len(payload)} bytes for {len(truth)} test units, SHA-256 "
          f"{hashlib.sha256(payload).hexdigest()}. Running adapter SHA-256 "
          f"{adapter_id('fidetype.adapters.b2t25')['sha256']}.")
    return 0
