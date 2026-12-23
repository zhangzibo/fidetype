"""Offline CPU replay. Use --run only after amendment commit and independent review."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from fidetype import pretrained
from fidetype.benchmark import hallucination as hb
from fidetype.decoders._paths import data_directory

STUDY = "2026-12-22-labelled-rest"
SESSION = "t5.2019.05.08"
VARIABLE = "neuralActivityCube_doNothing"
KIND = "rest_recorded"
MODEL = "willett-hw-v2"
MANIFEST_SHA256 = "201dfc89cfdc06b7b21ccbd2bc076da0d71071d07e0c71717ea90f487516475f"
GUARDS = {
    "greedy": "tcfg-c1064e56428da12e+ogate-fc6cf232b14d07de",
    "lm": "tcfg-42b527a6b5b076d5+ogate-7ae0ed461f772fa6",
}
CPU_ENV = {
    "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1",
    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
}


def read_windows(root: Path) -> np.ndarray:
    path = (root / "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
            / SESSION / "singleLetters.mat")
    cube = loadmat(path, variable_names=[VARIABLE]).get(VARIABLE)
    if cube is None or cube.ndim != 3 or cube.shape[1:] != (201, 192) or not len(cube):
        raise ValueError("missing or malformed doNothing cube")
    # MATLAB go bin 51, one second, omit a bin at each boundary.
    x = cube[:, 51:149, :]
    if (x.dtype.kind not in "iuf" or not np.isfinite(x).all()
            or (x < 0).any() or (x != np.floor(x)).any()):
        raise ValueError("invalid threshold crossing counts")
    return x.copy()


def score(model, windows: np.ndarray) -> dict:
    guards = {name: model.guard(readout=name) for name in GUARDS}
    if any(g.guard_id != GUARDS[name] for name, g in guards.items()):
        raise ValueError("expected both released guards with their default offer gates")
    segments = []
    for x in windows:
        stream = model.decode_array(x, session=SESSION)
        lp = model.guard_input(stream)
        if lp.shape != (98, 98) or not np.isfinite(lp).all():
            raise ValueError("invalid character log probabilities")
        segments.append(lp)
    track = hb.make_nontarget([], kinds=(), real_segments={KIND: segments})
    cards = {}
    for name, guard in guards.items():
        records = hb.run_nontarget(guard.decide, track)
        outcomes = hb.to_nontarget_outcomes(
            records, sources=track.sources, dataset="handwriting-doNothing", system=f"{MODEL}-{name}",
            meta={"guard_id": guard.guard_id, "window_ms": 980, "offer_only": True},
        )
        cards[name] = hb.score_nontarget_outcomes(outcomes, rate_max=0.05, alpha=0.05)
    return {
        "study": STUDY, "manifest_sha256": MANIFEST_SHA256, "cards": cards,
        "unexpected_commit": any(c["kinds"][KIND]["total_commits"] for c in cards.values()),
        "limits": "Offer-only guards. Nominal trial intervals on one previously studied session.",
    }


def run(root: Path) -> None:
    dest = root / "derived" / STUDY
    if dest.resolve().is_relative_to(Path(__file__).resolve().parents[2]) or dest.is_symlink():
        raise ValueError("use a fresh private output directory outside the repository")
    if dest.exists():
        raise FileExistsError("private study directory already exists")
    raw = pretrained.load_manifest(MODEL).raw
    if hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest() != MANIFEST_SHA256:
        raise ValueError("release manifest changed")
    model = pretrained.load(MODEL, weights=root / "derived/p14-65/release",
                            cache_dir=root / "pretrained", verify=True, download=False)
    report = score(model, read_windows(root))
    payload = json.dumps(report, indent=2, allow_nan=False)
    dest.mkdir(parents=True)
    with (dest / "report.json").open("x", encoding="utf-8") as out:
        out.write(payload + "\n")
    if report["unexpected_commit"]:
        raise RuntimeError("offer-only guard committed, investigate the private report")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, action="store_true")
    parser.parse_args(argv)
    for key, value in CPU_ENV.items():
        if os.environ.get(key) != value:
            parser.error(f"set {key}={value}")
    run(Path(data_directory()))


if __name__ == "__main__":
    main()
