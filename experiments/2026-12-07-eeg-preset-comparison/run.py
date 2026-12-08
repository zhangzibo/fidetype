"""Matched within-person flash decoder fit and held-out run evaluation."""

import argparse
from dataclasses import replace
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import tempfile

import numpy as np

from fidetype.adapters import bigp3bci as p300
from fidetype.adapters.edf import read_edf
from fidetype.signal import preset


MANIFEST = (Path(__file__).resolve().parents[2] / "src/fidetype/benchmark/hub/manifests"
            / "bigp3bci-physionet-1.0.0-study-a-rc.json")
PIN = "495ebdfa92b3b7d770a0d80487fcac15b942ac28e9c5d1fe074bf349d3d09b29"
ARMS = ("raw", "eeg-research")
NOMINAL_HZ = 256


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def registered_groups():
    data = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError("unregistered release manifest")
    groups = {}
    for entry in json.loads(data)["files"]:
        path = Path(entry["name"])
        if path.parents[1].name == "Train":
            number = int(path.stem[-2:])
            groups.setdefault(path.parents[3].name, {})[number] = entry
    if len(groups) != 13 or any(set(g) != set(range(1, 6)) for g in groups.values()):
        raise ValueError("incomplete calibration run roster")
    return groups


def nominal_record_duration(field, samples):
    """Compare an integer sample count to the precision of an 8-byte EDF duration."""
    token = field.rstrip(b" ")
    if (len(field) != 8 or samples <= 0 or
            not re.fullmatch(rb"[+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", token)):
        return False
    literal = token.decode("ascii")
    duration = Decimal(literal)
    expected = Decimal(samples) / NOMINAL_HZ
    if duration == expected:
        return True
    if not expected / 2 < duration < expected * 2:
        return False
    # Extra field positions could carry more fractional digits. An integer
    # mantissa first needs a decimal point. Decimal retains written trailing zeros.
    mantissa = literal.lower().split("e")[0]
    extra = max(0, 8 - len(token) - int("." not in mantissa))
    quantum = Decimal(1).scaleb(duration.as_tuple().exponent - extra)
    difference = expected - duration
    # Round to nearest (including either tie), or truncate a positive duration.
    # The entire admissible interval must distinguish neighboring sample counts.
    return (3 * quantum * NOMINAL_HZ < 2 and
            -quantum / 2 <= difference < quantum)


def check_clock(path):
    with path.open("rb") as stream:
        stream.seek(244)
        field = stream.read(8)
        channels = int(stream.read(4))
        eeg = [i for i in range(channels) if stream.read(16).startswith(b"EEG_")]
        stream.seek(256 + channels * 216)  # samples per record, in signal order
        counts = [int(stream.read(8)) for _ in range(channels)]
    if len(eeg) != 32 or not all(nominal_record_duration(field, counts[i]) for i in eeg):
        raise ValueError("EEG record duration and sample count do not establish nominal 256 Hz")


def read(root, entry):
    path = root / entry["name"]
    if digest(path) != entry["sha256"]:
        raise ValueError("input SHA-256 mismatch")
    check_clock(path)
    edf = read_edf(path)
    units = [u for label, u in zip(edf["labels"], edf["units"]) if label.startswith("EEG_")]
    if len(units) != 32 or any(u not in ("uV", "µV") for u in units):
        raise ValueError("expected 32 EEG channels in microvolts at 256 Hz")
    return p300.run_from_signals(edf["signal"], edf["labels"], NOMINAL_HZ)


def features(run, arm):
    contract = {"signal_preset": arm, "channels": run.channel_names,
                "fs": run.sample_rate, "unit_in": "uV", "items": run.item_labels}
    if arm == "eeg-research":
        pipe = preset(arm, run.sample_rate, len(run.channel_names), unit="uV", line_hz=60)
        contract["pipeline"] = pipe.describe()
        run = replace(run, eeg=pipe.run(run.eeg))
    elif arm != "raw":
        raise ValueError("unknown preprocessing arm")
    X = p300.flash_features(run)
    if not np.isfinite(X).all():
        raise ValueError("nonfinite flash features")
    return X, contract


def fit(root, groups, directory):
    if directory.exists():
        raise FileExistsError("fit requires a new output directory")
    with tempfile.TemporaryDirectory(dir=directory.parent) as scratch:
        bundle = Path(scratch) / "models"
        bundle.mkdir()
        for person, runs in groups.items():
            train = [read(root, runs[i]) for i in (1, 2, 3)]
            dev = read(root, runs[4])
            for arm in ARMS:
                x, y = [], []
                x_dev, contract = features(dev, arm)
                for run in train:
                    X, train_contract = features(run, arm)
                    if train_contract != contract:
                        raise ValueError("training/development channel contract mismatch")
                    keep = run.flash_trial >= 0
                    x.append(X[keep])
                    y.append(run.flash_is_target[keep])
                model = p300.FlashLda.fit(np.concatenate(x), np.concatenate(y))
                keep = dev.flash_trial >= 0
                labels = dev.flash_is_target[keep]
                if np.unique(labels).size != 2:
                    raise ValueError("score calibration needs both flash classes")
                dev_scores = model.score(x_dev[keep])
                if not np.isfinite(dev_scores).all():
                    raise ValueError("nonfinite development scores")
                model = model.fit_scores(dev_scores, labels)
                stem = bundle / f"{person}-{arm}"
                card = {"manifest": PIN, "training": contract, "person": person,
                        "fit_sha256": [runs[i]["sha256"] for i in range(1, 5)],
                        "weights_sha256": model.save(stem.with_suffix(".npz"))}
                stem.with_suffix(".json").write_text(json.dumps(card, allow_nan=False), encoding="utf-8")
        bundle.rename(directory)


def evaluate(root, groups, directory):
    stats = {arm: [] for arm in ARMS}
    for person, runs in groups.items():
        run = read(root, runs[5])
        known = np.flatnonzero(run.trial_target >= 0)
        if not len(known):
            raise ValueError("no known targets in evaluation run")
        for arm in ARMS:
            X, contract = features(run, arm)
            stem = directory / f"{person}-{arm}"
            card = json.loads(stem.with_suffix(".json").read_text(encoding="utf-8"))
            weights = stem.with_suffix(".npz")
            if card != {"manifest": PIN, "training": contract, "person": person,
                        "fit_sha256": [runs[i]["sha256"] for i in range(1, 5)], "weights_sha256": digest(weights)}:
                raise ValueError("saved model or preprocessing contract mismatch")
            model = p300.FlashLda.load(weights)
            logp = p300.item_log_posteriors(run, model.llr(model.score(X)))[known]
            if not np.isfinite(logp).all():
                raise ValueError("nonfinite posterior")
            targets = run.trial_target[known]
            correct = int(np.count_nonzero(logp.argmax(axis=1) == targets))
            stats[arm].append((correct, len(known), float(-logp[np.arange(len(known)), targets].mean())))
    native, processed = (np.asarray(stats[a]) for a in ARMS)
    delta = (processed[:, 0] - native[:, 0]) / native[:, 1]
    return {"people": len(delta), "paired_accuracy_gain_pp": 100 * float(delta.mean()),
            "improved": int((delta > 0).sum()), "tied": int((delta == 0).sum()),
            "worsened": int((delta < 0).sum()),
            "arms": {arm: {"correct": int(rows[:, 0].sum()), "known": int(rows[:, 1].sum()),
                           "macro_nll_nats": float(rows[:, 2].mean())}
                     for arm, rows in zip(ARMS, (native, processed))}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit", "evaluate"))
    parser.add_argument("root", type=Path)
    parser.add_argument("models", type=Path)
    args = parser.parse_args(argv)
    groups = registered_groups()
    if args.stage == "fit":
        fit(args.root, groups, args.models)
    else:
        print(json.dumps(evaluate(args.root, groups, args.models), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
