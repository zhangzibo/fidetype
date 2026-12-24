"""Produce a complete synchronous MEG comparison from in-memory SDK blocks."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from fidetype.data import preprocess as pp
from fidetype.data import spanishbcbl as sb
from fidetype.decoders.keystroke import WINDOW_S, KeyTrial, key_class, trials_from_segments

if __package__:
    from . import run
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import run

Identity = tuple[str, str, str]
CONFIG = pp.get_config()


@dataclass(frozen=True)
class Expected:
    identity: Identity
    trials: int  # includes practice and every split
    samples: int
    source_sha256: str
    metadata_sha256: str
    data_sha256: str


@dataclass(frozen=True)
class Plan:
    sources: tuple[str, ...]
    target: str
    shots: int
    test_trials: int
    channels: tuple[tuple[str, str], ...]
    raw_hz: float
    preprocessing_version: str
    mne_version: str
    blocks: tuple[Expected, ...]


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def fingerprints(b: pp.CachedBlock) -> tuple[str, str, str]:
    """For a trusted cache publisher. Never establish trust from a candidate at scoring time."""
    data = hashlib.sha256()
    for row in b.data:
        data.update(row.tobytes())
    metadata = [b.sidecar, b.sfreq, b.ch_names, b.ch_types, b.ch_pos.tolist()]
    return _digest(b.sidecar["source"]), _digest(metadata), data.hexdigest()


def _order(sources: tuple[str, ...], target: str) -> Iterator[Identity]:
    for subject in (*sources, target):
        for block in ("block1", "block2"):
            yield subject, "ses1", block
    for block in ("block1", "block2"):
        yield target, "ses2", block


def _check(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid MEG block or declaration")


def _alignment(qc: dict, keys: int) -> None:
    """Check the one-to-one matches and event categories in sb.align_block."""
    counts = ("n_ramp_dropped", "n_meg_events", "n_log_events", "n_seq_pairs", "n_matched",
              "n_keys", "n_words", "n_unmatched_meg")
    _check(all(type(qc[k]) is int and qc[k] >= 0 for k in counts))
    fractions = ("matched_fraction", "key_matched_fraction", "word_matched_fraction")
    _check(all(type(qc[k]) is float and 0 <= qc[k] <= 1 for k in fractions))
    meg, log, matched = qc["n_meg_events"], qc["n_log_events"], qc["n_matched"]
    _check(3 <= qc["n_seq_pairs"] <= min(meg, log))  # Minimum for the SDK clock fit.
    _check(keys <= matched <= min(meg, log) and qc["n_unmatched_meg"] == meg - matched)
    _check(qc["n_keys"] == keys and qc["key_matched_fraction"] == 1.0)
    _check(qc["matched_fraction"] == matched / log)

    # BlockLog.events emits only keys, words and block triggers.
    words, fraction = qc["n_words"], qc["word_matched_fraction"]
    word_hits = round(fraction * words)
    _check(fraction == (word_hits / words if words else 0.0))
    _check(0 <= matched - keys - word_hits <= log - keys - words)


class _Audit:
    def __init__(self, p: Plan):
        self.plan = p
        self.directories: dict[tuple[str, str], str] = {}
        self.destinations: dict[str, str] = {}
        self.files: set[str] = set()
        _check(type(p.blocks) is tuple and tuple(r.identity for r in p.blocks) == tuple(_order(p.sources, p.target)))
        _check(len({r.data_sha256 for r in p.blocks}) == len(p.blocks))
        _check(all(type(r.trials) is int and r.trials > sb.N_TRAINING_TRIALS
                   and type(r.samples) is int and r.samples > 0 for r in p.blocks))
        _check(p.preprocessing_version == CONFIG.version and bool(p.mne_version.strip()))
        _check(math.isfinite(p.raw_hz) and p.raw_hz >= CONFIG.sfreq_out)
        _check(0 < len(p.channels) <= 306 and len({n for n, _ in p.channels}) == len(p.channels))
        _check(all(n.strip() and k in ("mag", "grad") for n, k in p.channels))

    def source(self, d: dict, ref: Expected) -> None:
        subject, session, block = ref.identity
        src, qc = d["source"], d["qc"]
        folder, date = src["session_dir"].split("/")
        number = int(subject[1:])
        _check(sb.subject_number(folder) == number and date.isdigit())
        directory = src["session_dir"]
        _check(directory not in sb.DUPLICATE_SESSION_DIRS)
        _check(self.directories.setdefault((subject, session), directory) == directory)
        if session == "ses2":
            _check(self.directories[subject, "ses1"].split("/")[1] < date)
        _check(src["log"] == qc["log_used"] and qc["log_reassigned"] is False)
        _check(src["log"].rsplit("/", 1)[0] == "MEG/logs")
        _check(sb.parse_log_name(src["log"]) == (number, int(session[-1]), int(block[-1])))
        fif = sb.parse_fif_name(src["fif"])
        blk = sb.BLOCK_OVERRIDES.get((folder, date, fif.base_stem), (fif.block, fif.retry))[0]
        _check(fif.kind == "block" and blk == int(block[-1]))
        parts = src["split_parts"]
        _check(type(parts) is list and src["n_fif_files_read"] == 1 + len(parts))
        splits = [sb.parse_fif_name(name) for name in parts]
        _check(all(s.kind == "split" and s.base_stem == fif.base_stem for s in splits))
        _check(sorted(s.part for s in splits) == list(range(1, len(parts) + 1)))
        for name in [src["fif"], *parts]:
            _check(name.lower().endswith(".fif") and name.rsplit("/", 1)[0] == "MEG/FIF/" + directory)
        for name in [src["fif"], *parts, src["log"]]:
            _check("\\" not in name and name.casefold() not in self.files)
            self.files.add(name.casefold())
        _check(src["sfreq_raw"] == self.plan.raw_hz)
        _check(src["n_times_raw"] == round(ref.samples * self.plan.raw_hz / d["sfreq"]))
        _check(src["duration_s"] == round(ref.samples / d["sfreq"], 2))

    def validate(self, b: pp.CachedBlock, ref: Expected) -> None:
        p, d = self.plan, b.sidecar
        _check((d["subject"], d["session"], d["block"]) == ref.identity)
        _check(d["participant"] == run.person(d["subject"]))
        _check(type(d["schema"]) is int and d["schema"] == pp.SIDECAR_SCHEMA)
        _check(type(d["n_times"]) is int and d["n_times"] == ref.samples)
        _check(b.sfreq == d["sfreq"] == CONFIG.sfreq_out)
        _check(tuple(zip(b.ch_names, b.ch_types, strict=True)) == p.channels)
        _check(b.data.dtype == np.float16 and b.data.shape == (len(p.channels), ref.samples))
        _check(b.ch_pos.dtype == np.float32 and b.ch_pos.shape == (len(p.channels), 3))
        _check(np.isfinite(b.ch_pos).all() and all(np.isfinite(row).all() for row in b.data))
        _check(fingerprints(b) == (ref.source_sha256, ref.metadata_sha256, ref.data_sha256))
        self.source(d, ref)
        prep = d["preprocessing"]
        _check(prep["version"] == p.preprocessing_version and prep["mne_version"] == p.mne_version)
        _check(_digest(prep["config"]) == _digest(CONFIG.to_dict()))
        dest = prep["destination_dev_head_t"]
        for transform in (dest, prep["dev_head_t_out"]):
            _check(np.shape(transform) == (4, 4) and np.isfinite(transform).all())
        # Allow one float32 rounding step near unit scale, with no relative slack.
        _check(np.allclose(prep["dev_head_t_out"], dest, rtol=0, atol=np.finfo(np.float32).eps))
        dest_id = _digest(dest)
        _check(self.destinations.setdefault(d["subject"], dest_id) == dest_id)
        _check(len(d["segments"]) == ref.trials and not pp.validate_sidecar(d))
        self.segments(d, ref)

    @staticmethod
    def segments(d: dict, ref: Expected) -> None:
        previous, count = -1, 0
        for i, seg in enumerate(d["segments"]):
            _check(type(seg["trial_idx"]) is int and seg["trial_idx"] == i)
            _check(seg["is_training"] is (i < sb.N_TRAINING_TRIALS))
            _check(seg["target_text"] and pp.assign_split(seg["target_text"]) == seg["split"])
            keys, samples = seg["key_chars"], seg["key_samples"]
            _check(keys and all(key_class(k) is not None or k in (sb.BACKSPACE, sb.RETURN, sb.OTHER)
                                for k in keys))
            text = sb.trial_text(seg["target_text"], keys)
            _check(seg["typed_text"] == text.typed_text and seg["key_target_chars"] == text.key_target_chars)
            _check(type(seg["n_keys_unmatched"]) is int and seg["n_keys_unmatched"] == 0)
            _check(all(type(s) is int for s in samples))
            start, end = seg["start_sample"], seg["end_sample"]
            _check(type(start) is int and type(end) is int and samples == sorted(samples))
            _check(previous < start + samples[0])
            previous = start + samples[-1]
            _check(start == max(0, start + samples[0] - round(CONFIG.seg_pre_s * d["sfreq"])))
            _check(end == min(ref.samples, previous + round(CONFIG.seg_post_s * d["sfreq"]) + 1))
            count += len(keys)
        _alignment(d["qc"]["alignment"], count)


def _selected(b: pp.CachedBlock, split: str, remaining: int | None) -> list[KeyTrial]:
    segments = b.sidecar["segments"]
    keep = [s for s in segments if not s["is_training"] and s["split"] == split][:remaining]
    indices = {s["trial_idx"] for s in keep}
    excluded = [(s["start_sample"], s["end_sample"]) for s in segments if s["trial_idx"] not in indices]
    offset = round(WINDOW_S[0] * b.sfreq)
    size = round((WINDOW_S[1] - WINDOW_S[0]) * b.sfreq)
    for seg in keep:
        for sample, char in zip(seg["key_samples"], seg["key_chars"], strict=True):
            if key_class(char) is None:
                continue
            start = seg["start_sample"] + sample + offset
            end = start + size
            _check(seg["start_sample"] <= start and end <= seg["end_sample"])
            _check(all(end <= lo or start >= hi for lo, hi in excluded))
    return trials_from_segments(b.data, b.sfreq, {**b.sidecar, "segments": keep})


def compare_blocks(plan: Plan, pool: Iterable[pp.CachedBlock], calibration: Iterable[pp.CachedBlock],
                   test: Iterable[pp.CachedBlock]) -> dict[str, object]:
    """Consume each complete role in declared order. Only run.compare requests test blocks."""
    audit = _Audit(plan)

    def produce(blocks: Iterable[pp.CachedBlock], refs: tuple[Expected, ...], split: str,
                remaining: int | None = None) -> Iterator[KeyTrial]:
        for ref, b in zip(refs, blocks, strict=True):
            try:
                audit.validate(b, ref)
                trials = _selected(b, split, remaining)
            except (KeyError, TypeError, IndexError, AttributeError, ValueError, OverflowError):
                raise ValueError("invalid MEG block or declaration") from None
            if remaining is not None:
                remaining -= len(trials)
            del b
            yield from trials

    refs = plan.blocks
    return run.compare(produce(pool, refs[:-4], "train"),
                       produce(calibration, refs[-4:-2], "train", plan.shots),
                       produce(test, refs[-2:], "test"), sources=plan.sources, target=plan.target,
                       shots=plan.shots, test_trials=plan.test_trials)


def generated() -> tuple[Plan, list[pp.CachedBlock]]:
    """Small SDK-format fixture. The generated publisher and consumer share no files."""
    sources, target = ("S2", "S3"), "S1"
    channels = (("A", "mag"), ("B", "grad"))
    blocks, refs = [], []
    rng = np.random.default_rng(17)
    for identity in _order(sources, target):
        subject, session, block = identity
        n, day, part = int(subject[1:]), int(session[-1]), int(block[-1])
        directory = f"{n:02d}_demo/{day}"
        log = f"MEG/logs/{subject}-session{day}_block{part}_list1.mat"
        prompts = ("ab", "cc", "ab", "ff", "cc", "cd")
        trials, events = [], []
        for i, prompt in enumerate(prompts):
            keys = []
            for j, c in enumerate(prompt):
                sample = 1500 * i + 600 + 200 * j
                events.append((sample, 0, ord(c)))
                keys.append(sb.KeyPress(ord(c), ord(c), c, sample / 1000, sample / 1000))
            trials.append(sb.LogTrial(i, prompt, i < sb.N_TRAINING_TRIALS, keys, []))
        block_log = sb.BlockLog(trials, [], {})
        aligned = sb.align_block(np.array(events), 0, 1000., block_log, CONFIG.align_tol_s)
        segments = pp.build_segments(block_log, aligned.key_samples, 1000., 100., 900, key_matched=aligned.key_matched)
        source = dict(fif=f"MEG/FIF/{directory}/{block}.fif", session_dir=directory, log=log,
                      split_parts=[], n_fif_files_read=1, notes=[], sfreq_raw=1000., n_times_raw=9000, duration_s=9.)
        prep = dict(config=CONFIG.to_dict(), version=CONFIG.version, mne_version="demo",
                    destination_dev_head_t=np.eye(4).tolist(), dev_head_t_out=np.eye(4).tolist())
        qc = dict(log_used=log, log_reassigned=False, alignment=aligned.qc)
        d = dict(schema=pp.SIDECAR_SCHEMA, subject=subject, participant=sb.participant_id(n), session=session,
                 block=block, source=source, preprocessing=prep, qc=qc, sfreq=100., n_times=900, segments=segments)
        b = pp.CachedBlock(rng.normal(size=(2, 900)).astype(np.float16), 100., ["A", "B"], ["mag", "grad"],
                           np.zeros((2, 3), np.float32), d)
        refs.append(Expected(identity, 6, 900, *fingerprints(b)))
        blocks.append(b)
    return Plan(sources, target, 3, 2, channels, 1000., CONFIG.version, "demo", tuple(refs)), blocks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    plan, blocks = generated()
    result = compare_blocks(plan, blocks[:-4], blocks[-4:-2], blocks[-2:])
    print(json.dumps({"input": "generated", "timing": "oracle_key_onsets", **result}, allow_nan=False))
