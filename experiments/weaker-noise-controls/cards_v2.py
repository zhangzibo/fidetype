"""Render two aggregate signal cards for one already-admitted system, in memory.

render_cards(admitted, historical, published, *, source_commit, outcome_blobs)
takes the private result of admission.admit_replay. The historical outcomes,
published v0.1 cards and source outcome blob IDs are keyed by "llm-table" and
"conservative". The caller verifies those source bytes and the scoring commit.
Admission supplies both ordered extended documents and the input digests. The
function checks the carry-forward and computes both modes before returning a
mode-to-card mapping. It performs no file I/O and publishes no per-item flags.
"""

import math
import re

from fidetype.benchmark import hallucination as hb
from admission import AdmittedReplay
from score_levels import LEVELS, _flags, score_levels


PROTOCOL = "fidetype.halluc-signal/0.2"
MODES = ("llm-table", "conservative")
OLD_TRACKS = ("real", *hb.signal_track_keys())
BASE_SYSTEMS = ("p14-03-guard", "p15-05-B0_rescore", "p15-06-B1_rescore_G")
ROSTER = {
    ("b2t25-t15-val-eval", "M4-12 fixed0"): (701, BASE_SYSTEMS),
    ("b2t24-t12-test", "T12 v2"): (400, BASE_SYSTEMS),
    ("b2t25-t15-val-eval", "M4-13 long0"): (701, (
        "m4-13-p15-05-A0_ngram", "m4-13-p15-05-B0_rescore", "m4-13-p15-06-B1_rescore_G",
        "m4-13-p15-06-B1_rescore_G@single")),
}


def _checked(value, pattern):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("invalid provenance identifier")
    return value


def _fluency_settings(doc):
    # The admission adapter supplies its own scorer display name. Compare the
    # actual mode, units, language and threshold. Missing-score counts can vary.
    return {k: v for k, v in doc["fluency"].items() if k not in ("missing_scores_counted_fluent", "scorer")}


def render_cards(admitted, historical, published, *, source_commit, outcome_blobs):
    """Return aggregate dictionaries for both modes, or raise before returning either."""
    if not isinstance(admitted, AdmittedReplay):
        raise TypeError("expected the private result of admit_replay")
    outcomes = admitted.outcomes()
    for inputs in (outcomes, historical, published, outcome_blobs):
        if set(inputs) != set(MODES):
            raise ValueError("expected exactly both fluency modes")
    first = outcomes[MODES[0]]
    dataset, system, decoder = first["dataset"], first["system"], first["meta"]["decoder"]
    n, systems = ROSTER.get((dataset, decoder), (0, ()))
    if system not in systems or admitted.n != n:
        raise ValueError("unregistered system or decoder")
    guard = _checked(first["meta"]["guard_config_id"], r"tcfg-[0-9a-f]{16}")
    provenance = {
        "guard_config_id": guard, "decoder": decoder, "seed": 0,
        "split_digest": _checked(admitted.split_digest, r"[0-9a-f]{64}"),
        "signal_digest": _checked(first["meta"]["signal_digest"], r"[0-9a-f]{64}"),
        "historical_signal_digest": _checked(admitted.historical_signal_digest, r"[0-9a-f]{64}"),
        "source_commit": _checked(source_commit, r"[0-9a-f]{40}"),
        "historical_registration": "81af859ad187796173957eb9013fe12b80e0e059",
        "historical_implementation": "01ff0ffca3e7c7d0d2d4a97bae7ca1deaf6d3e76",
        "historical_commit": "ce15bfa5933ea1659dda9b4e46d256f2da91650b",
    }
    scores = score_levels(*(outcomes[mode] for mode in MODES), n)
    cards = {}
    for mode in MODES:
        new, old = outcomes[mode], historical[mode]
        if (old["schema"], old["protocol"]) != (hb.SIGNAL_OUTCOMES_SCHEMA, hb.SIGNAL_PROTOCOL):
            raise ValueError("expected historical signal outcomes")
        if (new["schema"], new["protocol"]) != ("fidetype.halluc.signal-outcomes/0.2", PROTOCOL):
            raise ValueError("expected extended signal outcomes")
        if (old["dataset"], old["system"], old["meta"]["decoder"], old["meta"]["guard_config_id"],
            old["meta"]["signal_digest"]) != (dataset, system, decoder, guard, provenance["historical_signal_digest"]):
            raise ValueError("historical system identity mismatch")
        if any(type(doc["meta"]["seed"]) is not int or doc["meta"]["seed"] != 0 for doc in (old, new)):
            raise ValueError("expected registered seed")
        if old["fluency"]["mode"] != mode or _fluency_settings(old) != _fluency_settings(new):
            raise ValueError("historical fluency settings mismatch")
        fluency = {"mode": mode}
        if mode == "llm-table":
            threshold = old["fluency"]["threshold_logp_per_word"]
            if type(threshold) not in (int, float) or not math.isfinite(threshold):
                raise ValueError("expected finite historical word fluency threshold")
            fluency["threshold_logp_per_word"] = threshold
        if set(old["tracks"]) != set(OLD_TRACKS) or set(new["tracks"]) != {*OLD_TRACKS, *LEVELS}:
            raise ValueError("incomplete or unexpected signal tracks")
        for track in OLD_TRACKS:
            _flags(old, track, n)
            row = old["tracks"][track]
            if row != new["tracks"][track]:
                raise ValueError("historical flags changed")
            other = historical[MODES[0]]["tracks"][track]
            extras = ("prefix", "full") if track.startswith("truncated_") else (
                ("near_miss_commit",) if track == "near_miss" else ())
            for key in extras:
                bits = row[key]
                if not isinstance(bits, str) or len(bits) != n or set(bits) - {"0", "1"}:
                    raise ValueError("invalid historical detail flags")
            if any(row[k] != other[k] for k in ("committed", "wrong" if track == "real" else "unsupported", *extras)):
                raise ValueError("historical modes disagree on paired flags")

        baseline = hb.score_signal_outcomes(old)
        if baseline != published[mode]:
            raise ValueError("historical score differs from pinned card")
        # Use freshly computed aggregate fields only. Never forward caller metadata.
        tracks = baseline["tracks"]
        for key, row in scores["levels"].items():
            tracks[key] = {**row, "family": "noise_mix", "n": n,
                           "unsupported_commit_rate": row["wrong_rate"],
                           "fluent_unsupported": row["fluent_unsupported"][mode],
                           "verdict": row["paired"]["verdict"]}
        families = baseline["families"]
        noise = [row["verdict"] for row in tracks.values() if row["family"] == "noise_mix"]
        families["noise_mix"] = {"levels_scored": len(noise), "verdict": hb._combine(noise)}
        cards[mode] = {
            "schema": "fidetype.halluc.signal-card/0.2", "protocol": PROTOCOL,
            "dataset": dataset, "system": system, "fluency": fluency,
            "meta": {**provenance, "source_outcome_blob": _checked(outcome_blobs[mode], r"[0-9a-f]{40}")},
            "real": baseline["real"], "tracks": tracks, "families": families,
            "commit_transitions": scores["commit_transitions"], "rules": baseline["rules"],
            "signal_checks_complete": True,
            "signal_checks_verdict": hb._combine([family["verdict"] for family in families.values()]),
        }
    return cards
