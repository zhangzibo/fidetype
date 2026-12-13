"""Draft CPU entry point for private, locally prepared v2 cache bundles."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
from zipfile import BadZipFile

os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
# Direct execution under python -I omits the experiment directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import torch

from gate_v2 import PHASE_C, ReplayGate
from producer_v2 import Evaluation, Trial, produce
from static_policy_v2 import load_policy


def checked(path, digest):
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("invalid resource pin")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("cache resource digest mismatch")
    return data


def exact_keys(mapping, expected):
    if not isinstance(mapping, dict) or set(mapping) != set(expected):
        raise ValueError("private input schema mismatch")


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate private input field")
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=unique_object)


def array_member(archive, name):
    value = archive[name]
    if not isinstance(value, np.ndarray):
        raise ValueError("expected an array archive member")
    return value


def load_bundle(root, manifest_pin):
    manifest = parse(checked(root / "manifest.json", manifest_pin))
    exact_keys(manifest, {"schema", "origin", "policy_sha256", "files"})
    if manifest["schema"] != "self-teaching-cache-v2" or manifest["origin"] not in ("generated", "frozen-replay"):
        raise ValueError("unknown cache bundle")
    pins = manifest["files"]
    exact_keys(pins, {"head.npz", "roster.json", "labels.json", *(f"S{s:02}.npz" for s in PHASE_C)})

    def read(name):
        return checked(root / name, pins[name])

    with np.load(io.BytesIO(read("head.npz")), allow_pickle=False) as head:
        if sorted(head.files) != ["bias", "weight"]:
            raise ValueError("incorrect head inventory")
        w, b = array_member(head, "weight"), array_member(head, "bias")
        if (w.ndim != 2 or w.shape[0] != 41 or not w.shape[1] or b.shape != (41,)
                or any(x.dtype != np.float32 or not np.isfinite(x).all() for x in (w, b))):
            raise ValueError("invalid prepared output layer")
        incumbent = torch.from_numpy(w), torch.from_numpy(b)

    raw = parse(read("roster.json"))
    exact_keys(raw, {str(s) for s in PHASE_C})
    roster = {s: raw[str(s)] for s in PHASE_C}
    for rows in roster.values():
        for row in rows:
            exact_keys(row, {"si", "idx", "phase", "id"})
            if type(row["si"]) is not int or type(row["idx"]) is not int:
                raise ValueError("invalid replay coordinates")
    gate = ReplayGate(roster)
    labels = parse(read("labels.json"))
    exact_keys(labels, {"training", "check", "evaluation"})
    roles = [gate.roles(s) for s in PHASE_C]
    exact_keys(labels["training"], [k for r in roles for k in r.training])
    exact_keys(labels["check"], [*gate.bank, *(k for r in roles for k in r.local_check)])
    exact_keys(labels["evaluation"], [k for r in roles for k in r.evaluation])
    trials = {role: {} for role in labels}
    for session in PHASE_C:
        name = f"S{session:02}.npz"
        active = {row["id"] for row in roster[session] if row["phase"] != "B"}
        with np.load(io.BytesIO(read(name)), allow_pickle=False) as features:
            keys = array_member(features, "keys")
            if keys.ndim != 1 or keys.dtype.kind != "U" or len(set(keys)) != len(keys):
                raise ValueError("invalid feature identities")
            if set(keys) not in (active, {row["id"] for row in roster[session]}):
                raise ValueError("feature and replay identities differ")
            members = {"keys", *(f"f{i}" for i in range(len(keys)))}
            if len(features.files) != len(members) or set(features.files) != members:
                raise ValueError("incorrect feature inventory")
            for i, key in enumerate(keys.tolist()):
                if key not in active:
                    continue
                h = array_member(features, f"f{i}")
                if h.dtype != np.float16 or h.ndim != 2 or h.shape[1] != w.shape[1] or not len(h):
                    raise ValueError("invalid original-format cached features")
                h = torch.from_numpy(h.astype(np.float32))
                if key in labels["evaluation"]:
                    role = "evaluation"
                    label = labels[role][key]
                    exact_keys(label, {"phones", "words"})
                    if not isinstance(label["words"], list):
                        raise ValueError("expected normalized word list")
                    trial = Evaluation(key, h, label["phones"], tuple(label["words"]))
                else:
                    role = "check" if key in labels["check"] else "training"
                    trial = Trial(key, h, labels[role][key])
                phones = trial.phones
                if phones is not None or role != "training":
                    if (not isinstance(phones, list) or (role != "training" and not phones)
                            or any(type(phone) is not int or not 0 < phone < 41 for phone in phones)):
                        raise ValueError("invalid prepared phone sequence")
                trials[role][key] = trial
    return manifest, roster, incumbent, trials


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    try:
        manifest, roster, incumbent, trials = load_bundle(args.bundle, args.manifest_sha256)
        pin = manifest["policy_sha256"]
        policy = load_policy(args.bundle / "start_guard.json", args.bundle / "text", pin)

        def loader(role):
            return lambda keys: (trials[role].pop(key) for key in keys)

        report = produce(roster, incumbent, loader("training"), loader("check"), loader("evaluation"), policy, pin)
        report.update(cache_manifest_sha256=args.manifest_sha256, origin=manifest["origin"])
        output = json.dumps(report, allow_nan=False)
    except (OSError, ValueError, KeyError, TypeError, FloatingPointError, BadZipFile, EOFError):
        # Private input validators may include values or paths in their exceptions.
        print("Invalid cache, policy resource or scoring input.", file=sys.stderr)
        return 2
    print(output)
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
