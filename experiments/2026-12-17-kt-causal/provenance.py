"""Audit the archived KT assets without opening recordings or loading a decoder."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from fidetype.benchmark import hub, tracks
from fidetype.pretrained import manifest as pretrained


MODEL_FIT = [f"run{i}" for i in (*range(1, 12), 13)]
ONSET_FIT = [f"run{i}" for i in (1, 2, 3, 4, 8, 10)]
ONSET_TUNE = ["run21"]
PINS = {
    "split": "dfe0acb7444ff4094314a5c50de3a07d43db43d0db92da1d229e50793e869fa4",
    "inventory": "5d9c6c2f4b335c8a488fa3e8ee15f777b362ac2d5ea9acc088fae175ae40c2fa",
    "card": "a58473fdc93f3c0b5278764117ebed8403549a90eb214b30b93fd11ef80e55a8",
    # The detector snapshots are retrospective pins. See plan.md for evidence limits.
    "untuned": "e6fe4bed7abe1ecf6787bf8ce6216d5b8fc56648706fb12c92e1be6a6db21413",
    "onset": "e918e28487bea3359426742c1ca7c5e42a215e145d7a1eb24e920da56a96cbd5",
    # Canonical JSON of the published P4-10 results/results.json 'tune' block.
    "tuning_record": "8c2dd01b086f424659d88d6e8cffcd26fbbc2ad146e9941ee2f5b88b1d67075e",
}


def digest(doc):
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def check_file(path, sha, size=None):
    if size is not None and path.stat().st_size != size:
        raise ValueError("file size differs from the manifest")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
            raise ValueError("unexpected file digest")


def audit(card_path, onset_path, detector_fit, detector_tune, split):
    """Check identities and historical rosters. Never discover units from the raw folder."""
    if (tracks.check_split(split) or split["track"] != "kt-semg" or split["version"] != "0.2"
            or split["digest"] != PINS["split"]):
        raise ValueError("wrong KT split")
    inventory = hub.load_manifest("manifests/kt-semg-dataverse-v1.1.json")
    if hub.check_manifest(inventory) or digest(inventory) != PINS["inventory"]:
        raise ValueError("wrong KT inventory")
    files = {f["name"]: f for f in inventory["files"]}
    # Reconstruct run fingerprints from committed metadata alone. Never call
    # local_units here. It opens key files even during run discovery.
    runs = {e["h"]: e for e in split["entries"] if e["u"] == "run"}
    for i in range(1, 30):
        name = f"run{i}"
        entry = runs[tracks.id_hash("kt-semg", name)]
        role = "train" if i <= 20 else "cal" if i <= 23 else "test"
        payload = f"{files[name + '.csv']['bytes']}|{files[name + '_keys.txt']['sha256'][:16]}"
        if entry["s"] != role or entry["fp"] != tracks.fingerprint("kt-semg", name, payload):
            raise ValueError("run roster or fingerprint differs from the track")

    manifest = pretrained.load_manifest("kt-semg-lda")
    card_entry, weights = manifest.file("card"), manifest.file("weights")
    raw = card_path.read_bytes()
    if (len(raw) != card_entry.size or hashlib.sha256(raw).hexdigest() != card_entry.sha256
            or card_entry.sha256 != PINS["card"]):
        raise ValueError("wrong key model card")
    card = json.loads(raw)
    if (card["weights"] != weights.name or card["weights_sha256"] != weights.sha256
            or card["training"]["model_runs"] != MODEL_FIT
            or manifest.raw["training"]["signal_preset"] != "raw"
            or card["scaler_n0"] != 20 or card["window"] != dict(pre_s=.15, post_s=.05, n_sub=2)):
        raise ValueError("wrong key model or scaler history")
    check_file(card_path.parent / weights.name, weights.sha256, weights.size)

    if detector_fit != ONSET_FIT or detector_tune != ONSET_TUNE:
        raise ValueError("wrong detector history")
    check_file(onset_path.parent / "d-lin.untuned.onset.json", PINS["untuned"])
    check_file(onset_path, PINS["onset"])
    tune = json.loads((onset_path.parent / "tune.json").read_bytes())
    if digest(tune) != PINS["tuning_record"] or [tune["run"]] != ONSET_TUNE:
        raise ValueError("wrong selection record")
    receipt = dict(PINS, weights_including_scaler=weights.sha256,
                   model_fit=MODEL_FIT, detector_fit=ONSET_FIT,
                   detector_tune=ONSET_TUNE)
    return receipt, files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("derived", type=Path, help="private derived directory")
    root = parser.parse_args(argv).derived
    try:
        audit(root / "p14-04-live/kt/kt-semg-lda.model.json",
              root / "p4-10-onset/d-lin.onset.json", ONSET_FIT, ONSET_TUNE,
              tracks.load_split("kt-semg"))
    except (OSError, ValueError, LookupError, TypeError, RuntimeError):
        print("Archived KT assets or metadata failed verification.", file=sys.stderr)
        return 2
    print("KT asset pins and development rosters match. No raw inputs checked or replay authorized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
