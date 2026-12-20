"""Paired CPU replay of recorded Brain-to-Text '24 signals and matched zeros.

Use load_replay(root), replay.sessions() and replay.decide(item, zero=False)
for an in-process replay. Only aggregate reports are suitable for publication.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from time import perf_counter_ns
from typing import NamedTuple

import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.collector.exporters import OsTextExporter


class Decision(NamedTuple):
    action: str
    committed: bool
    wrong: bool | None
    latency_ms: float
    typed_ms: float | None


class Pair(NamedTuple):
    unguarded: Decision
    guarded: Decision
    decode_ms: float
    frame_prep_ms: float
    readout_ms: float
    seconds: float

    @property
    def overhead_ms(self):
        return self.guarded.latency_ms - self.unguarded.latency_ms


def _sink(clock):
    delivered = []
    sink = OsTextExporter("local", lambda _: None, separator="",
                          on_type=lambda text, event: delivered.append((text, clock())))
    return sink, delivered


def _score(action, expected, received, reference, start_ns, stop_ns):
    if action not in {"commit", "offer", "withhold"}:
        raise ValueError("invalid action")
    commit = action == "commit"
    if [text for text, _ in received] != ([expected] if commit else []) or (commit and not expected.strip()):
        raise ValueError("unexpected application delivery")
    wrong = None if reference is None else commit and normalize_words(received[0][0]) != reference
    typed_ms = (received[0][1] - start_ns) / 1e6 if commit else None
    return Decision(action, commit, wrong, (stop_ns - start_ns) / 1e6, typed_ms)


class Replay:
    """One synchronous decoder and packaged guard. Use serially."""

    def __init__(self, model, root, *, clock_ns=perf_counter_ns):
        self.model = model
        self.root = root
        self.clock = clock_ns
        self.readout = model.text_decoder()
        self.guard = model.guard(decode_fn=self._capture, audit_text=False)
        self._capture_result = None

    def sessions(self, *, smoke=False):
        """Yield one normalized test session at a time, in manifest order."""
        from fidetype.pretrained.readers import read_b2t24_session

        days = list(self.model.manifest.architecture["sessions"])
        if len(days) != 24 or days != sorted(set(days)):
            raise ValueError("unexpected decoder session inventory")
        norm = self.model.manifest.input["normalisation"]
        for day in days[-10:][:2 if smoke else 10]:
            path = self.root / "raw/b2t24/extracted/competitionData/test" / (day + ".mat")
            items = read_b2t24_session(path, window=norm["window_trials"], clip=norm["clip_abs_z"])
            if len(items) != 40 or any(item.session != day or not item.truth
                                       or not normalize_words(item.truth) for item in items):
                raise ValueError("unexpected held-out trial inventory")
            yield items[:2] if smoke else items

    def _capture(self, scores):
        # The guard applies frame calibration *before* calling the packaged word
        # decoder. Calling it on raw logits would change the control's candidates.
        if self._capture_result is not None:
            raise RuntimeError("expected one word readout")
        begin = self.clock()
        candidates = self.readout(scores)
        self._capture_result = begin, self.clock(), candidates
        return candidates

    def decide(self, item, *, zero=False):
        """Replay one item, returning only actions, correctness and timing."""
        signal = np.zeros_like(item.x) if zero else item.x
        reference = None if zero else normalize_words(item.truth)
        if reference == "" or not len(signal) or not np.isfinite(signal).all():
            raise ValueError("invalid replay input")
        seconds = len(signal) * float(self.model.manifest.input["bin_s"])
        plain, typed = _sink(self.clock)
        guarded, accepted = _sink(self.clock)
        self._capture_result = None
        start = self.clock()
        stream = self.model.decode_array(signal, session=item.session)
        decoded = self.clock()
        result = self.model.decide(stream, guard=self.guard)
        guarded.deliver([("local", result.event)])
        done = self.clock()

        if self._capture_result is None:
            raise RuntimeError("missing word readout")
        begin, shared_end, candidates = self._capture_result
        self._capture_result = None
        # Branch at availability of the same ranked list. Exclude the other
        # arm's policy and exporter, including when that arm withheld output.
        branch = self.clock()
        top = candidates[0]["text"] if candidates else ""
        commit = bool(top.strip())
        event = {"type": "trust_decision", "is_final": True,
                 "action": "COMMIT" if commit else "ABSTAIN", "shown": [top] if commit else []}
        plain.deliver([("local", event)])
        stop = self.clock()

        if result.action == "commit" and (result.text != top or result.complete is not True):
            raise ValueError("guard did not commit the shared whole sentence")
        # Shift both control endpoints by the same excluded interval.
        control_start = start + (branch - shared_end)
        control = _score("commit" if commit else "withhold", top, typed, reference, control_start, stop)
        treatment = _score(result.action, result.text, accepted, reference, start, done)
        return Pair(control, treatment, (decoded - start) / 1e6, (begin - decoded) / 1e6,
                    (shared_end - begin) / 1e6, seconds)


def load_replay(root=None):
    """Load verified local resources only. No download or inference cache files."""
    from fidetype.pretrained import load

    root = Path(root or os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data").expanduser()
    cache = root / "pretrained"
    model = load("t12-v2", cache_dir=cache, download=False)
    replay = Replay(model, root)
    if replay.guard.config_id != "tcfg-ca5af419ca3738f1":
        raise ValueError("unexpected packaged guard")
    return replay


def collect(replay, *, smoke=False):
    """Keep pairs aligned by trial within each day. Never retain trial text here."""
    from types import SimpleNamespace

    sessions = []
    for items in replay.sessions(smoke=smoke):
        if not sessions:
            # Exercise lazy imports and both paths without pre-caching a test readout.
            example = items[0]
            warm = np.random.default_rng(17).standard_normal(example.x.shape, dtype=np.float32)
            replay.decide(SimpleNamespace(x=warm, session=example.session, truth="generated"))
        day = []
        for i, item in enumerate(items):
            if i % 2:
                null = replay.decide(item, zero=True)
                signal = replay.decide(item)
            else:
                signal = replay.decide(item)
                null = replay.decide(item, zero=True)
            day.append((signal, null))
        sessions.append(day)
    return sessions


def _statistics(times, counts, callbacks, seconds, indices):
    # Recompute pooled ratios for each resample, keeping paired rows together.
    values = {}
    quantiles = np.percentile(times[indices], [50, 95], axis=0)
    for j, key in enumerate(("unguarded", "guarded", "paired_overhead", "decoder",
                             "frame_prep", "word_readout")):
        for i, q in enumerate((50, 95)):
            values[f"{key}_p{q}_ms"] = float(quantiles[i, j])
    totals = counts[indices].sum(axis=0)
    for j, arm in enumerate(("unguarded", "guarded")):
        commits, wrong = map(int, totals[j])
        delivered = callbacks[indices[counts[indices, j, 0] == 1], j]
        typed = np.percentile(delivered, [50, 95]) if commits else (None, None)
        for q, value in zip((50, 95), typed):
            values[f"{arm}_typed_p{q}_ms"] = float(value) if value is not None else None
        if seconds is not None:
            values[arm + "_false_activation_per_opportunity"] = commits / len(indices)
            values[arm + "_false_activations_per_hour"] = commits * 3600 / float(seconds[indices].sum())
        else:
            values[arm + "_wrong_per_opportunity"] = wrong / len(indices)
            values[arm + "_wrong_per_commit"] = wrong / commits if commits else None
    for key in list(values):
        if key.startswith("unguarded_") and not key.endswith("_ms"):
            suffix = key.removeprefix("unguarded_")
            a, b = values[key], values["guarded_" + suffix]
            values["paired_delta_" + suffix] = None if a is None or b is None else b - a
    return values


def _summarize(pairs, null, resamples):
    times = np.array([[p.unguarded.latency_ms, p.guarded.latency_ms, p.overhead_ms,
                       p.decode_ms, p.frame_prep_ms, p.readout_ms] for p in pairs])
    counts = np.array([[(d.committed, bool(d.wrong)) for d in p[:2]] for p in pairs], dtype=int)
    callbacks = np.array([[d.typed_ms for d in p[:2]] for p in pairs], dtype=float)
    if not np.array_equal(np.isfinite(callbacks), counts[:, :, 0].astype(bool)):
        raise ValueError("callback timing must match actual commits")
    seconds = np.array([p.seconds for p in pairs]) if null else None
    observed = _statistics(times, counts, callbacks, seconds, np.arange(len(pairs)))
    samples = {key: [] for key in observed}
    for indices in resamples:
        for key, value in _statistics(times, counts, callbacks, seconds, indices).items():
            if value is not None:
                samples[key].append(value)
    metrics = {}
    for key, value in observed.items():
        draws = samples[key]
        metrics[key] = {"value": value, "ci": np.percentile(draws, [2.5, 97.5]).tolist() if draws else None,
                        "defined_draws": len(draws)}
    totals = {}
    for j, arm in enumerate(("unguarded", "guarded")):
        actions = Counter(p[j].action for p in pairs)
        totals[arm] = {action: actions[action] for action in ("commit", "offer", "withhold")}
        if not null:
            totals[arm]["wrong_commits"] = int(counts[:, j, 1].sum())
    return {"counts": totals, "metrics": metrics}


def summarize(sessions, *, draws=2000, seed=0):
    if len(sessions) < 2 or any(not day for day in sessions) or draws < 1:
        raise ValueError("need multiple nonempty sessions and positive draws")
    rows = [pair for day in sessions for pair in day]
    if any(real.seconds != null.seconds or real.seconds <= 0 for real, null in rows):
        raise ValueError("mismatched signal and null durations")
    clusters = np.split(np.arange(len(rows)), np.cumsum([len(day) for day in sessions])[:-1])
    chosen = np.random.default_rng(seed).integers(len(clusters), size=(draws, len(clusters)))
    resamples = [np.concatenate([clusters[i] for i in draw]) for draw in chosen]
    return {
        "sessions": len(sessions), "opportunities_per_input": len(rows),
        "exposure_seconds_per_input": sum(real.seconds for real, _ in rows),
        "ci": {"method": "paired session percentile bootstrap", "level": .95,
               "draws": draws, "seed": seed, "undefined": "omit zero-denominator draws, null if none"},
        "recorded": _summarize([r for r, _ in rows], False, resamples),
        "zero": _summarize([z for _, z in rows], True, resamples),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--smoke", action="store_true", help="two trials in each of two held-out sessions")
    parser.add_argument("--draws", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, help="write aggregate JSON to a new file instead of stdout")
    args = parser.parse_args(argv)
    for name, value in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"),
                        ("OPENBLAS_NUM_THREADS", "1"), ("OMP_NUM_THREADS", "1")):
        if os.environ.get(name) != value:
            parser.error(f"set {name}={value} before replay")
    if args.draws < 1 or args.seed < 0:
        parser.error("expected positive draws and a nonnegative seed")
    root = Path(args.data_root or os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data").expanduser()
    os.environ["FIDETYPE_PRETRAINED_DIR"] = str(root / "pretrained")
    try:
        replay = load_replay(root)
        rows = collect(replay, smoke=args.smoke)
        report = summarize(rows, draws=args.draws, seed=args.seed)
        report.update(
            source="Brain-to-Text '24, CC0, one participant, later ten test sessions",
            smoke=args.smoke,
            boundary="In-memory normalized 20 ms bins through OsTextExporter return for all decisions. "
                     "Typed timings stop inside the local callback for delivered commits only. "
                     "Excludes acquisition, file loading, normalization, model loading and OS typing.",
            pairing="Shared NumPy inference, frame preparation and calibrated word readout once per input. "
                    "Top candidate versus packaged guard. Overhead and rate deltas are guarded minus unguarded.",
            null="Matched zero decoder inputs. Synthetic exposure, not recorded idle time.",
            scoring="Exact normalized whole sentence at the callback. Offers and withholds deliver nothing.",
        )
        payload = json.dumps(report, allow_nan=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(payload + "\n")
        else:
            print(payload)
    except Exception as exc:
        parser.exit(1, f"Replay failed ({type(exc).__name__}). Check local inputs, assets and output location.\n")


if __name__ == "__main__":
    main()
