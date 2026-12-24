"""Offline P6-09 candidate. Only the two committed, content-pinned inputs are read."""

from hashlib import sha256
import json
from pathlib import Path

from fidetype.benchmark import hallucination as hb, tracks

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "src/fidetype/benchmark/splits/halluc-v0.1/b2t25-t15-val-eval.json"
AUDIT = ROOT / "experiments/2026-11-17-t15-split-audit/results/audit-counts.json"
TRACK = "b2t25-t15-hdf5-val-eval"
VERSION = "0.3"  # Proposed namespace only. No change to the live registry.
SALT = f"fidetype/tracks/{VERSION}/{TRACK}"
SPLIT = Path(__file__).with_name(TRACK + ".json")
DECODERS = {"m4-12": "m4-12-fixed0 val_eval ", "m4-13": "m4-13 val_eval "}


def _pinned(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != digest:
        raise ValueError("committed evidence changed")
    return json.loads(raw)


def _audit(a):
    held = a["halluc_t15_split"]
    sizes = a["derived_npz_parts"]
    if (a["hdf5_block_trial_in_two_parts"] != 0
            or (sizes["n"]["val_eval"], sizes["known_used"]["val_eval"]) != (704, 701)
            or (held["n"], held["equal_to_val_eval_ids"]) != (701, 701)):
        raise ValueError("inconsistent HDF5 partition evidence")
    for prefix in DECODERS.values():
        rows = [v for k, v in a["decoder_outputs"].items() if k.startswith(prefix)]
        if rows != [{"keys_by_part": {"val_eval": 701}, "keys_on_a_train_trial": 0,
                     "non_val_select_keys_on_a_val_select_trial": 0}]:
            raise ValueError("missing or overlapping decoder inventory")


def _units(source):
    # The legacy 'val' token alone aliases val_select. Recover the odd HDF5
    # position from the pinned session rule, leaving holes at exclusions.
    for (old, pos), trial in zip(hb.ids_from_rule(source), source["trials"], strict=True):
        if hb.trial_hash(source["dataset"], old) != trial["h"]:
            raise ValueError("legacy roster order mismatch")
        session, _, i = old.split("|")
        local = f"{session}|val_eval|{i}"
        payload = f"val|{pos}|{trial['text_sha256']}"
        yield tracks.LocalUnit("trial", local, session, payload, "test", {"hash": trial["text_sha256"]})


def _roster():
    source = _pinned(INVENTORY, "baf1fd5532253b5ba9457fc6d42232b536d202231b422e69ad31f9e2aa3a2a8f")
    _audit(_pinned(AUDIT, "edba800046dc49b22a8ca96a040d54a2e085754dc95de5cd84ab41fe71be8b77"))
    units = list(_units(source))
    if len(units) != 701 or len({u.id for u in units}) != 701:
        raise ValueError("incomplete or duplicate roster")
    return units


def _hash(value, n=16):
    return sha256(f"{SALT}|{value}".encode()).hexdigest()[:n]


def build():
    """Use the SDK's entry layout and digest under the proposed salt."""
    return _split(_roster())


def _split(units):
    entries = [dict(u=u.set, h=_hash(u.id), s=u.split, g=_hash("group|" + u.group, 12),
                    fp=_hash(f"fp|{u.id}|{u.payload}")) for u in units]
    if len({e["h"] for e in entries}) != len(entries):
        raise ValueError("duplicate unit hash")
    return dict(schema=f"fidetype.benchmark.tracksplit/{VERSION}", track=TRACK, version=VERSION,
                dataset="brain-to-text-25", licence="CC0 1.0", research_only=False, salt=SALT,
                rule="HDF5 val odd sorted keys per session, excluding the frozen unknown-label slots.",
                units={"trial": "One eligible HDF5 val_eval trial"},
                counts=tracks.counts_of(entries), digest=tracks.entries_digest(entries), entries=entries)


def migration_index(decoder, records):
    """Map proposed unit hashes to input offsets in a complete M4 (key, reference hash) iterable."""
    units = _roster()
    if decoder not in DECODERS or _split(units) != json.loads(SPLIT.read_bytes()):
        raise ValueError("unknown decoder or stale draft")
    return _index(units, records)


def _index(units, records):
    expected = {u.id + "|L0": (_hash(u.id), u.ref["hash"]) for u in units}
    offsets = {}
    for i, (key, reference_hash) in enumerate(records):
        if key not in expected:
            raise ValueError("unexpected or duplicate M4 key")
        h, required = expected.pop(key)
        if reference_hash != required:
            raise ValueError("reference fingerprint mismatch")
        offsets[h] = i
    if expected:
        raise ValueError("missing eligible M4 units")
    return offsets
