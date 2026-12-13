"""Replay registered scored units as local NTS JSON Lines files."""

from itertools import chain
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np

from fidetype.benchmark import tracks
from fidetype.conformance.io import load_stream, write_jsonl


def _array(inputs, key):
    value = inputs[key]
    if not isinstance(value, np.ndarray):
        raise ValueError(f"{key} must be a NumPy array")
    return value


def _text(inputs, key):
    value = _array(inputs, key)
    if value.shape != () or value.dtype.kind != "U" or not value.item().strip():
        raise ValueError(f"{key} must be a nonempty Unicode scalar")
    return value.item()


def _prepared_stream(track, unit, unit_hash, inputs):
    scores = _array(inputs, "log_probs")
    if scores.dtype.kind not in "fiu" or scores.ndim != 2 or not len(scores):
        raise ValueError("log_probs must be a nonempty real numeric matrix")
    if track == "spanishbcbl-meg":
        from fidetype.adapters.spanishbcbl_meg import segment_stream

        if _text(inputs, "unit_hash") != unit_hash:
            raise ValueError(f"decoder unit hash differs from the registered unit {unit_hash}")
        period = _array(inputs, "frame_period_s")
        if period.shape != () or period.dtype.kind not in "fiu" or not np.isfinite(period) or period <= 0:
            raise ValueError("frame_period_s must be a positive finite real scalar")
        subject, session, _, _ = unit.ref["id"].rsplit("_", 3)
        stream = segment_stream(scores, float(period), subject=subject, session=session, source="spanishbcbl-meg")
        for key in ("model", "run_name", "checkpoint", "lookahead_frames"):
            stream.meta.pop(f"spanishbcbl.{key}", None)
    else:
        from fidetype.adapters.toronto_semg import keypress_stream, stream_meta

        presses = unit.ref["presses"]
        if _array(inputs, "press_ids").tolist() != presses or len(scores) != len(presses):
            raise ValueError(f"decoder press sequence differs from the registered unit {unit_hash}")
        times = _array(inputs, "key_times")
        if times.dtype.kind not in "fiu" or times.shape != (len(presses),):
            raise ValueError("key_times must be a real numeric vector with one time per press")
        stream = keypress_stream(scores, times, stream_meta(subject=unit.group, composed=True))

    # These adapter defaults describe particular decoder recipes. The registry only identifies the unit.
    for key in ("decoder.causal", "decoder.calibration_method", "lm.name", "user.personalized", "calibration.applied"):
        stream.meta.pop(key, None)
    for field in ("name", "version"):
        key = f"decoder_{field}"
        stream.meta[f"decoder.{field}"] = _text(inputs, key) if key in inputs.files else "unknown"
    if "weights_sha256" in inputs.files:
        digest = _text(inputs, "weights_sha256")
        if not re.fullmatch("[0-9a-fA-F]{64}", digest):
            raise ValueError("weights_sha256 must contain 64 hexadecimal digits")
        stream.meta["decoder.weights_sha256"] = digest.lower()
    return stream


def _decoder_stream(track, unit, path):
    with path.open("rb") as handle:
        archive = np.load(handle, allow_pickle=False)
        if isinstance(archive, np.ndarray):
            raise ValueError("decoder input must be an NPZ archive")
        with archive:
            return _prepared_stream(track, unit, path.stem, archive)


def registered_streams(dataset: str, track: str, data: Path, split_name: str = "test",
                       decoder_inputs: Path | None = None, cache: str | None = None,
                       sentences: str | None = None):
    """Yield each registered adapter stream with its verified unit identity."""
    spec = tracks.get_track(track)
    if track not in ("b2t25-t15", "spanishbcbl-meg", "toronto-semg") or dataset != spec.dataset:
        raise ValueError("dataset and track must name a registered hub replay adapter")
    inputs = decoder_inputs or data / "replay-inputs"
    if track == "toronto-semg":
        cache = cache or str(inputs)
        sentences = sentences or str(inputs / "eng_tatoeba_heldout.txt")

    split = tracks.load_split(track)
    entries = [e for e in split["entries"] if e["u"] == spec.scored_set and e["s"] == split_name]
    if not entries:
        raise ValueError("no registered scored units in this split")
    local = tracks.local_units(track, data, cache=cache, sentences=sentences)
    units = tracks.select_units(split, local, split_name)
    report = tracks.verify_units({**split, "entries": entries}, units)
    if not report.ok:
        raise ValueError(report.summary())

    if track == "b2t25-t15":
        from fidetype.adapters.b2t25 import load_copytask, trial_stream

        trials = load_copytask(units[0].ref["pkl"])
    for unit, entry in zip(units, entries):
        h = entry["h"]
        if track == "b2t25-t15":
            stream = trial_stream(trials[unit.ref["index"]])
            stream.meta.pop("fidetype.trial_index", None)
        else:
            stream = _decoder_stream(track, unit, inputs / f"{h}.npz")
        stream.meta.update({"benchmark.track": track, "benchmark.unit_hash": h})
        yield stream


def replay(dataset: str, track: str, data: Path, split_name: str, out: Path,
           decoder_inputs: Path | None, cache: str | None, sentences: str | None) -> int:
    if out.exists():
        raise FileExistsError(f"output directory already exists: {out}")
    streams = registered_streams(dataset, track, data, split_name, decoder_inputs, cache, sentences)
    # Resolve and verify the selection before creating output directories.
    first = next(streams)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "streams"
        stage.mkdir()
        for count, stream in enumerate(chain((first,), streams), 1):
            h = stream.meta["benchmark.unit_hash"]
            path = stage / f"{h}.jsonl"
            write_jsonl(stream, path)
            load_stream(path)  # Check the serialized file with the reference Core consumer.
        stage.rename(out)
    return count
