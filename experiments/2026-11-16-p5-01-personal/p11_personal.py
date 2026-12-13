"""Private in-memory replay of one P11 personal decoder. See p11-personal.md."""

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import re

import numpy as np

from fidetype.adapters import emg2qwerty as emg
from fidetype.benchmark.tracks import id_hash
from fidetype.trust.adaptive import GuardedUpdateLoop
from fidetype.trust.personal import PersonalTrust
from fidetype.utils.binomial import clopper_pearson


@dataclass(frozen=True)
class Export:
    """P11-09 replay_events serialized as JSONL and its ordered stage_prompts rows."""

    jsonl: bytes
    prompts: tuple


def _matrix(values, length):
    x = np.asarray(values, dtype=np.float32)
    if (x.shape != (length, len(emg.key_ctc_vocab())) or np.isnan(x).any() or np.isposinf(x).any()
            or not np.allclose(np.logaddexp.reduce(x, axis=1), 0, atol=1e-4)):
        raise ValueError("invalid rounded key-CTC log probabilities")
    return x


def _windows(export, session, split, user_index, weights, binding, truths):
    if hashlib.sha256(export.jsonl).hexdigest() != binding["sha256"]:
        raise ValueError("stream digest mismatch")
    events = (json.loads(line) for line in export.jsonl.splitlines())
    header = next(events, {})
    meta = header.get("meta", {})
    if (header.get("type") != "header" or header.get("source") != "p11-09/p11-01-crt"
            or header.get("spec_version") != "1.0" or header.get("vocab") != emg.key_ctc_vocab()
            or header.get("blank_id") != 0 or header.get("vocab_type") != "char" or header.get("frame_period") != .01
            or header.get("latency") != 0 or header.get("clock_domain") != "other"
            or meta.get("decoder.name") != "fidetype-p11-01-crt + emg2qwerty key-code writer (P11-09)"
            or meta.get("decoder.version") != "1"
            or meta.get("decoder.weights_sha256") != weights or meta.get("device.modality") != "emg"
            or meta.get("decoder.causal") is not True or meta.get("decoder.lookahead_s") != 0
            or meta.get("lm.name") != "none" or meta.get("data.licence") != emg.LICENCE
            or meta.get("data.research_only") is not True):
        raise ValueError("incompatible P11 export header")
    units = tuple(r["unit"] for r in export.prompts)
    if not units or units != tuple(binding["units"]) or set(units) != truths.keys():
        raise ValueError("incomplete prompt or reference roster")
    matrices, labels = [], []
    tick = 0
    previous_index = previous_lo = previous_end = -1
    session_hash = id_hash("emg2qwerty", session)
    for r in export.prompts:
        idx, lo, hi, end = (r[k] for k in ("prompt_index", "lo", "hi", "end"))
        if (any(type(n) is not int for n in (idx, lo, hi, end)) or idx <= previous_index or lo < previous_lo
                or lo < 0 or end < previous_end or hi - lo < 2 or hi > binding["n_frames"]
                or end != min(hi + 20, binding["n_frames"])
                or r["unit"] != f"{session_hash}#{idx}" or r["session"] != session or r["split"] != split
                or r["i"] != user_index or r["j"] != int(split == "test")):
            raise ValueError("invalid prompt identity, order or window")
        previous_index, previous_lo, previous_end = idx, lo, end
        codes = truths[r["unit"]]
        if r["codes"] != codes or len(codes.split()) < 3 or any(key not in emg.KEY_VOCAB for key in codes.split()):
            raise ValueError("invalid prompt reference")
        labels.append(emg.codes_to_key_text(codes))
        frames = []
        for _ in range(end - lo):
            e = next(events, {})
            if e.get("type") != "frame" or e.get("t") != tick / 100:
                raise ValueError("missing or misordered prompt frame")
            frames.append(e["log_probs"])
            tick += 1
        e = next(events, {})
        if e.get("type") != "segment_end" or e.get("unit") != "utterance" or e.get("t") != (tick - 1) / 100:
            raise ValueError("invalid prompt boundary")
        tick += 50
        matrices.append(_matrix(frames, end - lo))
    if next(events, {}) != {"type": "end"} or any(True for _ in events):
        raise ValueError("invalid stream termination")
    return matrices, labels


def replay(user, splits, session_users, weights_by_user, track_roles, exports, bindings, truths,
           shuffled_prefix, *, initial_count, n_recal, arm):
    """Run one paired arm. Bindings and truths are independent, keyed by actual session."""
    if arm not in ("static", "drift") or type(n_recal) is not int or n_recal < 20:
        raise ValueError("invalid replay settings")
    users = splits["test_users"]
    eligible = [u for u, count in Counter(session_users.values()).items() if count >= 8]
    ranked = sorted(eligible, key=lambda u: hashlib.sha256(("fidetype-p11-01-2026-11-16" + u).encode()).digest())
    if not user or user not in users or len(users) != 8 or list(users) != sorted(ranked[:8]):
        raise ValueError("unknown or ambiguous participant")
    ordered = sorted(s for s, owner in session_users.items() if owner == user)
    personal = splits["personal"][user]
    expected = dict(train=ordered[:-4], val=ordered[-4:-2], test=ordered[-2:])
    if len(ordered) < 8 or any(list(personal[k]) != v for k, v in expected.items()):
        raise ValueError("personal session roster or chronology mismatch")
    val, test = expected["test"]
    if (set(ordered) & set(splits["generic_train"]) or set(ordered) & set(splits["generic_val"]) != set(expected["val"])
            or set(ordered) & set(splits["generic_test"]) != {val, test}
            or track_roles[val] != "val" or track_roles[test] != "test"):
        raise ValueError("checkpoint-selection or track split mismatch")
    weights = weights_by_user[user]
    if not re.fullmatch("[a-f0-9]{64}", weights) or bindings[val]["sha256"] == bindings[test]["sha256"]:
        raise ValueError("invalid checkpoint or repeated stream")
    rank = users.index(user)
    select, labels = _windows(exports[val], val, "val", rank, weights, bindings[val], truths[val])
    held, references = _windows(exports[test], test, "test", rank, weights, bindings[test], truths[test])
    if type(initial_count) is not int or not 20 <= initial_count < len(select):
        raise ValueError("need a calibration prefix and later adaptation prompts")
    prefix = bindings[val]["units"][:initial_count]
    if set(prefix) != shuffled_prefix.keys():
        raise ValueError("shuffled control roster mismatch")
    prompts = exports[val].prompts
    for i in range(initial_count, len(prompts)):
        if prompts[i - 1]["end"] > prompts[i]["lo"]:
            raise ValueError("validation prompt tail overlaps a later decision window")
    # Inputs used at the initial fit must already exist at its exclusive frame cutoff.
    # A slice of a whole-session permutation can contain features beyond that cutoff.
    control = bindings[val].get("shuffled_control", {})
    source_end = control.get("source_end")
    if (control.get("session") != val or control.get("weights_sha256") != weights
            or type(source_end) is not int or source_end != prompts[initial_count - 1]["end"]
            or control.get("source_range") != "session-start-to-prefix-end"
            or set(control.get("window_sha256", {})) != set(prefix)):
        raise ValueError("unbound or non-prefix shuffled control")
    indices = sorted(np.random.default_rng(0).choice(initial_count, min(300, initial_count), replace=False))
    nulls = []
    for i in indices:
        unit = prefix[i]
        window = _matrix(shuffled_prefix[unit], len(select[i]))
        if hashlib.sha256(window.astype("<f4", copy=False).tobytes()).hexdigest() != control["window_sha256"][unit]:
            raise ValueError("shuffled control digest mismatch")
        nulls.append(window)
    controller = PersonalTrust.from_calibration(
        user, select[:initial_count], labels[:initial_count], alpha=.05, delta=.1, null_inputs=nulls,
        calibrate_kwargs=dict(vocab=emg.key_ctc_vocab(), blank=0, input_scale="log_probs",
                              frame_period=.01, modality="emg", decoder_name="fidetype-p11-01-crt+e2q-key-writer",
                              decoder_version=weights, seed=0, audit_text=False),
        loop=GuardedUpdateLoop(alpha=.05, delta=.1, n_check=48), n_recal=n_recal, seed=0, null_trials=300)
    accepted = rejected = 0
    for x, label in zip(select[initial_count:], labels[initial_count:]):
        if arm == "drift":
            decision = controller.decide(x)
            controller.feedback(decision, label)
            proposal = controller.maybe_recalibrate(session=val)
            if proposal is not None:
                accepted += int(proposal.accepted)
                rejected += int(not proposal.accepted)
    counts = dict(commit=0, offer=0, withhold=0)
    wrong = 0
    for x, reference in zip(held, references):
        result = controller.guard.decide(x)
        counts[result.action] += 1
        if result.action == "commit":
            wrong += emg.key_text_to_codes(result.text) != emg.key_text_to_codes(reference)
    n = len(held)
    return {"data.licence": emg.LICENCE, "data.research_only": True, "arm": arm,
            "initial_items": initial_count, "adaptation_labels": len(select) - initial_count if arm == "drift" else 0,
            "accepted": accepted, "rejected": rejected, "held_items": n, **counts, "wrong": wrong,
            "wrong_commit_rate": wrong / n, "cp95": clopper_pearson(wrong, n),
            "coverage": counts["commit"] / n, "precision": 1 - wrong / counts["commit"] if counts["commit"] else None}
