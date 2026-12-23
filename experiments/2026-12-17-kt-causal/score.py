"""Full-run signal-only inference, then local KT-sEMG v0.2 burst scoring."""

import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys

import numpy as np

from fidetype.adapters import kt_semg as kt
from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.scoring import to_jsonable
from fidetype.live.model import load_model
from fidetype.live.onset import load_onset

_staged = runpy.run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]
proof = runpy.run_path(str(Path(__file__).with_name("provenance.py")))


TRACK = "kt-semg"
PAD = 0.25
CONTROLS = {
    "shuffled": "Permute all raw time rows together across channels within each run, seed 0.",
    "zeros": "Replace every raw channel sample with zero for the entire run.",
}


def predictions(output, duration):
    times, lp = map(np.asarray, output)
    if (times.ndim != 1 or lp.shape != (len(times), len(kt.KEY_VOCAB))
            or not np.isfinite(times).all() or np.any(np.diff(times) < 0)
            or np.any(times < 0) or np.any(times >= duration)
            or not np.allclose(np.logaddexp.reduce(lp, axis=1), 0, atol=1e-5)):
        raise ValueError("invalid decoder output")
    return times.copy(), [kt.KEY_VOCAB[i] for i in lp.argmax(axis=1)]


def read_recording(path, item, *, chunk_bytes=8 << 20):
    """Hash the exact header and row bytes passed to the KT CSV parser."""
    digest = hashlib.sha256()
    parts = []
    ncol = kt.N_CHANNELS + 1
    with path.open("rb") as stream:
        header = stream.readline(64 << 10)
        digest.update(header)
        size = len(header)
        names = [s.decode("ascii", errors="replace").strip() for s in header.rstrip(b"\r\n").split(b"\t")]
        if not header.endswith(b"\n") or len(names) != ncol or names[0] != "Time":
            raise ValueError("invalid signal header")
        tail = b""
        while block := stream.read(chunk_bytes):
            digest.update(block)
            size += len(block)
            if size > item["bytes"]:
                raise ValueError("signal grew during inference")
            rows = tail + block
            cut = rows.rfind(b"\n") + 1
            if cut:
                parts.append(kt._parse_rows(rows[:cut], ncol))
            tail = rows[cut:]
            if len(tail) > 65536:
                raise ValueError("oversized signal row")
    if size != item["bytes"] or digest.hexdigest() != item["sha256"]:
        raise ValueError("signal changed during inference")
    if tail.strip():
        parts.append(kt._parse_rows(tail, ncol))
    if not parts:
        raise ValueError("empty signal")
    return kt.EmgRecording(np.concatenate([part[:, 1:] for part in parts]), names[1:])


def infer(data, run_ids, model, onset, decode, inventory):
    # Only the run IDs of the public split select CSVs. No key or start files here.
    outputs = {}
    for run_id in run_ids:
        path = data / f"{run_id}.csv"
        recording = read_recording(path, inventory[path.name])
        x = recording.emg
        if not len(x) or not np.isfinite(x).all():
            raise ValueError("empty or nonfinite signal")
        run = {}
        for kind in ("real", *CONTROLS):
            # Reuse this run's buffer only after the preceding predictions are detached.
            if kind == "shuffled":
                np.random.default_rng(0).shuffle(x, axis=0)
            elif kind == "zeros":
                x.fill(0)
            detector = load_onset(onset, kt.SAMPLE_RATE_HZ, kt.N_CHANNELS)
            run[kind] = predictions(decode(x, model, detector), recording.duration_s)
        outputs[run_id] = recording.duration_s, run
        del x, recording
        print(f"Completed {len(outputs)}/{len(run_ids)} recordings with controls.", file=sys.stderr, flush=True)
    return outputs


def intervals(segments, origin):
    """Use the adapter's binary64 clock. Do not round or snap to sample ticks."""
    previous = -np.inf
    for unit in sorted(segments, key=lambda u: u.ref["t0_unix"]):
        first = unit.ref["t0_unix"] - origin
        last = unit.ref["t1_unix"] - origin
        lo, hi = first - PAD, last + PAD
        if not (np.isfinite([lo, hi]).all() and first <= last and previous <= lo):
            raise ValueError("invalid or overlapping burst intervals")
        yield unit, lo, hi
        previous = hi


def reference_clock(data, run_id, inventory):
    def read(suffix):
        path = data / (run_id + suffix)
        item = inventory[path.name]
        with path.open("rb") as stream:
            raw = stream.read(item["bytes"] + 1)
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("reference changed during alignment")
        return raw

    start = kt.parse_start_time(read("_ts.txt").decode("ascii", errors="replace"))
    return start, [k.unix_s for k in kt.parse_keys(read("_keys.txt"))]


def align(outputs, units, split, clocks, truth):
    rows = {kind: [] for kind in ("real", *CONTROLS)}
    outside = dict.fromkeys(rows, 0)
    segments = tracks.select_units(split, units, "test")
    for run in tracks.select_units(split, units, "test", "run"):
        duration, streams = outputs[run.id]
        start, keys = clocks[run.id]
        origin = kt.start_unix(start, kt.infer_utc_offset_hours(start, keys, duration))
        bursts = sorted((s for s in segments if s.ref["run"] == run.id), key=lambda s: s.ref["key_range"])
        # The SDK reconstructs units and durations by reopening paths. Require
        # its entire scoring geometry to match the verified in-memory clock.
        ranges = kt.segment_events(keys, max_gap_s=tracks.KT_MAX_GAP_S, min_len=tracks.KT_MIN_KEYS)
        for unit, (a, b) in zip(bursts, ranges, strict=True):
            gaps = sorted(keys[i] - keys[i - 1] for i in range(a + 1, b))
            seconds = keys[b - 1] - keys[a] + gaps[len(gaps) // 2]
            row = truth[tracks.id_hash(TRACK, unit.id)]
            if (unit.ref["key_range"] != [a, b] or unit.ref["t0_unix"] != keys[a]
                    or unit.ref["t1_unix"] != keys[b - 1] or row["neural_s"] != seconds
                    or row["text"] != unit.payload or row["group"] != run.id):
                raise ValueError("scoring inputs disagree with verified reference")
        windows = list(intervals(bursts, origin))
        for kind in rows:
            times, codes = streams[kind]
            assigned = 0
            for unit, lo, hi in windows:
                left, right = np.searchsorted(times, [lo, hi], side="left")
                text = " ".join(codes[left:right])
                assigned += right - left
                rows[kind].append(scorecard.unit_row(
                    tracks.id_hash(TRACK, unit.id), [text] if text else [],
                    action="commit" if text else "abstain"))
            outside[kind] += int(len(times) - assigned)
    return rows, outside


def evaluate(data, out, card_path, onset_path, decoder, detector_fit, detector_tune, *, B=scorecard.DEFAULT_B):
    split = tracks.load_split(TRACK)
    receipt, inventory = proof["audit"](card_path, onset_path, detector_fit, detector_tune, split)
    model = load_model(card_path)
    card_bytes = card_path.read_bytes()
    if hashlib.sha256(card_bytes).hexdigest() != receipt["card"]:
        raise ValueError("model card changed during loading")
    expected_card = json.loads(card_bytes)
    # The loader enriches the pinned legacy card from the packaged manifest.
    expected_card["training"].setdefault("signal_preset", "raw")
    raw = onset_path.read_bytes()
    if (hashlib.sha256(raw).hexdigest() != receipt["onset"]
            or model.weights_sha256 != receipt["weights_including_scaler"]
            or model.scaler_prior is None or model.card != expected_card
            or model.card["training"].get("signal_preset") != "raw"
            or model.card["training"]["model_runs"] != receipt["model_fit"]):
        raise ValueError("loaded assets do not match the audit")
    onset = load_onset(json.loads(raw), kt.SAMPLE_RATE_HZ, kt.N_CHANNELS).to_dict()
    if onset["kind"] != "linear":
        raise ValueError("expected the frozen linear detector")
    names = {tracks.id_hash(TRACK, p.stem): p.stem for p in data.glob("run*.csv")}
    roles = {role: [names[e["h"]] for e in split["entries"] if e["u"] == "run" and e["s"] == role]
             for role in ("train", "cal", "test")}
    decoder["check_split"](model, **roles, detector_fit=detector_fit, detector_tune=detector_tune)
    if len(names) != sum(map(len, roles.values())):
        raise ValueError("unexpected recording")

    def verify(name):
        item = inventory[name]
        proof["check_file"](data / name, item["sha256"], item["bytes"])

    for run_id in roles["test"]:
        verify(run_id + ".csv")
    print("KT assets, split and signal files verified.", file=sys.stderr, flush=True)
    outputs = infer(data, roles["test"], model, onset, decoder["decode"], inventory)
    # Only now may the adapter access the start files or the key logs.
    for run_id in names.values():
        verify(run_id + "_ts.txt")
        verify(run_id + "_keys.txt")
    units = tracks.local_units(TRACK, data)
    check = tracks.verify_units(split, units)
    if not check.ok or check.extra or check.skipped_sets or len(units) != len(split["entries"]):
        raise ValueError("local KT units do not match the split")
    truth = {r["unit"]: r for r in scorecard.build_truth(TRACK, data, split=split, keys_only=False)}
    clocks = {r: reference_clock(data, r, inventory) for r in roles["test"]}
    rows, outside = align(outputs, units, split, clocks, truth)
    print("KT references and intervals verified.", file=sys.stderr, flush=True)
    if any(len(rs) != len(truth) or {r["unit"] for r in rs} != truth.keys() for rs in rows.values()):
        raise ValueError("incomplete real or control coverage")
    training = {
        "unit_ids": {"train": sorted({tracks.id_hash(TRACK, r) for r in receipt["model_fit"] + detector_fit}),
                     "tune": [tracks.id_hash(TRACK, r) for r in detector_tune]},
        "note": "Run IDs. Separate run-level split check before inference. No text overlap claim.",
    }
    manifest = scorecard.manifest_dict(
        TRACK, {"name": "KT full-run onset LDA", "version": model.weights_sha256,
                "weights_licence": "not released", "weights_sha256": model.weights_sha256,
                "onset_sha256": receipt["onset"]},
        policy={"name": "commit nonempty top-1 sequence, abstain on silence"},
        regime="cross-session", controls=CONTROLS, training_data=training,
        notes="Post-inference alignment to logged bursts with 250 ms padding per side. "
              "Outside detections excluded. Previously evaluated runs. Retrospective detector pins. "
              "No timing-only control.")
    # Reject persistent replacements even if they happened after consumption.
    for run_id in roles["test"]:
        verify(run_id + ".csv")
    for run_id in names.values():
        verify(run_id + "_ts.txt")
        verify(run_id + "_keys.txt")
    out.mkdir(parents=True, exist_ok=False)
    folder = out / "submission"
    scorecard.write_submission(folder, manifest, rows["real"], {k: rows[k] for k in CONTROLS})
    card = scorecard.score(TRACK, folder, truth, split=split, B=B, seed=0)
    if card["overlap_check"]["passed"] is not True:
        raise ValueError("training declaration did not pass the scorer check")
    report = to_jsonable({"card": card, "outside_bursts": outside, "provenance": receipt,
                          "alignment": {"pad_s": PAD, "bounds": "[first-pad,last+pad)",
                                        "clock": "onset seconds from sample zero"},
                          "declared_runs": {"model": model.card["training"]["model_runs"],
                                            "detector_fit": detector_fit, "detector_tune": detector_tune}})
    with _staged(out / "report.json") as _tmp:
        _tmp.write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="complete local KT-sEMG directory")
    parser.add_argument("out", type=Path, help="new private directory outside the repository")
    parser.add_argument("--model", required=True, type=Path, help="frozen KT KeyWindowModel card")
    parser.add_argument("--onset", required=True, type=Path, help="frozen d-lin.onset.json detector")
    parser.add_argument("--detector-fit", required=True, nargs="+", help="fit run IDs")
    parser.add_argument("--detector-tune", required=True, nargs="+", help="tuning run IDs")
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("choose a new private output directory outside the repository")
    try:
        decoder = runpy.run_path(str(Path(__file__).with_name("decode.py")))
        report = evaluate(args.data, args.out, args.model, args.onset, decoder,
                          args.detector_fit, args.detector_tune)
    except (ValueError, OSError, LookupError, TypeError, RuntimeError):
        print("Unable to score. Check the decoder, local assets, split and output directory.", file=sys.stderr)
        return 2
    print(report["card"]["status"])
    return 0 if report["card"]["controls"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
