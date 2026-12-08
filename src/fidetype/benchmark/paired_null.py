"""Paired false text activation on annotated windows with one final n-best list each."""

import hashlib
import json
import math
import re
from collections import defaultdict

import numpy as np

from fidetype.collector.exporters import OsTextExporter


def generated_bank():
    from fidetype.collector.bench import implant_nbest_guard

    guard = implant_nbest_guard()
    windows = []
    for session in range(4):
        for index in range(6):
            # Silence and ambiguous false candidates during simulated idle time.
            nbest = [] if index <= session else [{"text": "one", "score": 0.0}, {"text": "two", "score": 0.0}]
            windows.append(dict(session=str(session), start_ms=2000 * index, end_ms=2000 * (index + 1),
                                no_text_intended=True, nbest=nbest))
    bank = {"schema": "fidetype.paired-null-windows/1", "source": "generated", "condition": "rest",
            "guard_config_id": guard.config_id, "windows": windows}
    return bank, guard


def read_bank(path, profile, expected_digest):
    from fidetype.trust.personal import UserProfile

    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_digest:
        raise ValueError("null-window inventory differs from the expected SHA-256")
    bank = json.loads(data)
    profile_data = profile.read_bytes()
    if hashlib.sha256(profile_data).hexdigest() != bank.get("profile_sha256"):
        raise ValueError("calibrated profile differs from the null-window inventory")
    guard = UserProfile.from_dict(json.loads(profile_data)).load_guard(audit_text=False)
    return bank, guard, digest


def measure(bank, guard, deliver):
    if bank.get("schema") != "fidetype.paired-null-windows/1":
        raise ValueError("unknown null-window schema")
    if bank.get("source") not in ("recorded", "generated") or bank.get("condition") not in (
            "rest", "other_movement", "other_modality"):
        raise ValueError("supply one explicit source and non-target condition per inventory")
    if bank["source"] == "recorded":
        for field in ("recording_inventory_sha256", "annotation_sha256", "decoder_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", str(bank.get(field, ""))):
                raise ValueError(f"recorded input requires {field}")
        if not isinstance(bank.get("licence"), str) or not bank["licence"].strip():
            raise ValueError("recorded input requires its source licence")
    if guard.input_kind != "nbest" or bank.get("guard_config_id") != guard.config_id:
        raise ValueError("null-window inventory requires the matching n-best guard")
    windows = bank.get("windows")
    if not isinstance(windows, list) or not windows:
        raise ValueError("empty null-window inventory")

    # One cluster per session: exposure (ms), window count, top-1, guarded, top-1 only, guarded only.
    totals = defaultdict(lambda: np.zeros(6, dtype=np.int64))
    last_end = {}
    for w in windows:
        session, start, end = w.get("session"), w.get("start_ms"), w.get("end_ms")
        if not isinstance(session, str) or not session or w.get("no_text_intended") is not True:
            raise ValueError("each window needs a session and an explicit no-text-intended annotation")
        if type(start) is not int or type(end) is not int or start < last_end.get(session, 0) or end <= start:
            raise ValueError("null windows must have positive durations in chronological, nonoverlapping order")
        last_end[session] = end
        candidates = w.get("nbest")
        if not isinstance(candidates, list):
            raise ValueError("a null window must include its final n-best list (possibly empty)")
        previous = math.inf
        for c in candidates:
            if (not isinstance(c, dict) or not isinstance(c.get("text"), str)
                    or type(c.get("score")) not in (float, int) or not math.isfinite(c["score"])
                    or c["score"] > previous):
                raise ValueError("expected ranked text candidates with finite scores")
            previous = c["score"]
        # Use the same top-1 policy, guard and local delivery semantics as the speech replay.
        hits = []
        for policy in (None, guard):
            sink = OsTextExporter("null-window", lambda _: None)
            result = deliver(lambda x: x, policy, candidates, sink)
            hits.append(result[2] is not None)
        top, guarded = hits
        totals[session] += (end - start, 1, top, guarded, top and not guarded, guarded and not top)

    clusters = np.stack(list(totals.values()))
    if len(clusters) < 2:
        raise ValueError("session bootstrap requires at least two sessions")
    observed = clusters.sum(axis=0)
    rng = np.random.default_rng(0)
    resampled = np.array([clusters[rng.integers(len(clusters), size=len(clusters))].sum(axis=0)
                          for _ in range(2000)])

    def rate(count, denominator, scale):
        values = scale * count[1:] / denominator[1:]
        return {"value": float(scale * count[0] / denominator[0]),
                "ci95": np.percentile(values, [2.5, 97.5]).tolist()}

    exposure, count, top, guarded, _, _ = np.vstack((observed, resampled)).T
    return {"source": bank["source"], "condition": bank["condition"], "guard_config_id": guard.config_id,
            "sessions": len(clusters), "windows": int(count[0]), "exposure_ms": int(exposure[0]),
            "boundary": "one final decoder candidate list to text accepted by the local application sink",
            "ci": {"method": "paired whole-session percentile bootstrap", "draws": 2000, "seed": 0},
            "unguarded_only": int(observed[4]), "guarded_only": int(observed[5]),
            "rates": {name: {"commits": int(k[0]), "per_window": rate(k, count, 1),
                             "per_exposure_hour": rate(k, exposure, 3600000)}
                      for name, k in (("unguarded", top), ("guarded", guarded), ("guarded_minus_unguarded", guarded-top))}}
