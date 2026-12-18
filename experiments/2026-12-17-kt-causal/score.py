"""Full-run signal-only inference, then local KT-sEMG v0.2 burst scoring."""

import argparse
import hashlib
import json
from pathlib import Path
from runpy import run_path as _run_path
import runpy
import sys

import numpy as np

from fidetype.adapters import kt_semg as kt
from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.scoring import to_jsonable
from fidetype.live.model import load_model
from fidetype.live.onset import load_onset

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]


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


def infer(data, run_ids, model, onset, decode):
    # Only the run IDs of the public split select CSVs. No key or start files here.
    outputs = {}
    for run_id in run_ids:
        recording = kt.read_emg_csv(data / f"{run_id}.csv")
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
    return outputs


def align(outputs, units, split):
    rows = {kind: [] for kind in ("real", *CONTROLS)}
    outside = dict.fromkeys(rows, 0)
    segments = tracks.select_units(split, units, "test")
    for run in tracks.select_units(split, units, "test", "run"):
        duration, streams = outputs[run.id]
        start = kt.read_start_time(run.ref["ts"])
        keys = [k.unix_s for k in kt.read_keys(run.ref["keys"])]
        origin = kt.start_unix(start, kt.infer_utc_offset_hours(start, keys, duration))
        for kind in rows:
            times, codes = streams[kind]
            assigned = 0
            for unit in segments:
                if unit.ref["run"] != run.id:
                    continue
                lo = unit.ref["t0_unix"] - origin - PAD
                hi = unit.ref["t1_unix"] - origin + PAD
                left, right = np.searchsorted(times, [lo, hi])
                text = " ".join(codes[left:right])
                assigned += right - left
                rows[kind].append(scorecard.unit_row(
                    tracks.id_hash(TRACK, unit.id), [text] if text else [],
                    action="commit" if text else "abstain"))
            outside[kind] += int(len(times) - assigned)
    return rows, outside


def evaluate(data, out, model, onset, decoder, detector_fit, detector_tune, *, B=scorecard.DEFAULT_B):
    split = tracks.load_split(TRACK)
    names = {tracks.id_hash(TRACK, p.stem): p.stem for p in data.glob("run*.csv")}
    roles = {role: [names[e["h"]] for e in split["entries"] if e["u"] == "run" and e["s"] == role]
             for role in ("train", "cal", "test")}
    if onset["kind"] == "linear" and not detector_fit:
        raise ValueError("linear detector requires fit runs")
    if not isinstance(model.card.get("training"), dict):
        raise ValueError("missing model training declaration")
    decoder["check_split"](model, **roles, detector_fit=detector_fit, detector_tune=detector_tune)
    outputs = infer(data, roles["test"], model, onset, decoder["decode"])
    units = tracks.local_units(TRACK, data)
    check = tracks.verify_units(split, units)
    if not check.ok or check.extra or check.skipped_sets or len(units) != len(split["entries"]):
        raise ValueError("local KT units do not match the split")
    rows, outside = align(outputs, units, split)
    truth = {r["unit"]: r for r in scorecard.build_truth(TRACK, data, split=split, keys_only=False)}
    if any(len(rs) != len(truth) or {r["unit"] for r in rs} != truth.keys() for rs in rows.values()):
        raise ValueError("incomplete real or control coverage")
    manifest = scorecard.manifest_dict(
        TRACK, {"name": "KT full-run onset LDA", "version": model.weights_sha256,
                "weights_licence": "not released",
                "onset_sha256": hashlib.sha256(json.dumps(onset, sort_keys=True).encode()).hexdigest()},
        policy={"name": "commit nonempty top-1 sequence, abstain on silence"},
        regime="cross-session", controls=CONTROLS,
        notes="Post-inference alignment to logged bursts with 250 ms padding per side. "
              "Outside detections excluded. No timing-only control or verified training provenance.")
    out.mkdir(parents=True, exist_ok=False)
    folder = out / "submission"
    scorecard.write_submission(folder, manifest, rows["real"], {k: rows[k] for k in CONTROLS})
    card = scorecard.score(TRACK, folder, truth, split=split, B=B)
    report = to_jsonable({"card": card, "outside_bursts": outside,
                          "declared_runs": {"model": model.card["training"]["model_runs"],
                                            "detector_fit": detector_fit, "detector_tune": detector_tune}})
    with _staged(out / "report.json") as _tmp:
        _tmp.write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="complete local KT-sEMG directory")
    parser.add_argument("out", type=Path, help="new private directory outside the repository")
    parser.add_argument("--model", required=True, help="KT KeyWindowModel card")
    parser.add_argument("--onset", required=True, help="envelope or a .onset.json detector")
    parser.add_argument("--detector-fit", required=True, nargs="*", help="fit run IDs, empty for envelope")
    parser.add_argument("--detector-tune", required=True, nargs="+", help="tuning run IDs")
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("choose a new private output directory outside the repository")
    try:
        decoder = runpy.run_path(str(Path(__file__).with_name("decode.py")))
        model = load_model(args.model)
        onset = load_onset(args.onset, kt.SAMPLE_RATE_HZ, kt.N_CHANNELS).to_dict()
        report = evaluate(args.data, args.out, model, onset, decoder, args.detector_fit, args.detector_tune)
    except (ValueError, OSError, LookupError, TypeError, RuntimeError):
        print("Unable to score. Check the decoder, local assets, split and output directory.", file=sys.stderr)
        return 2
    print(report["card"]["status"])
    return 0 if report["card"]["controls"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
