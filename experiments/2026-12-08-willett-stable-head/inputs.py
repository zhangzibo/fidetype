"""Verify externally attested private artifacts before loading checkpoint tensors."""

import hashlib
import io
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-11-25-f3-small-data-falcon"))
import f3s

f3 = f3s.F3
e1 = f3.e1
R8 = f3.R8
RECIPE = f3.P08_DIR / "config.json"
E_PATH = "p11-01-emg-decoder/train/generic/best.pt"
I_PATH = "p15-50/pretrain-I/final.pt"
CACHE = "p15-08/willett"
STUDY = "p15-62"
SALT = "fidetype-p15-08-2026-11-19"
SLOTS = (("E", None), ("R", None), ("I", None), ("E", 0), ("E", 1), ("E", 2),
         ("R", 0), ("I", 0))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("input digest mismatch")
    return data


def verify(root, fixture, receipt=None):
    # This independent receipt is the trust anchor. Never generate it from candidate inputs at run time.
    if receipt is None:
        receipt = read(root / "p15-62-admission" / "inputs.json")
    if receipt["format"] != 1 or receipt["study"] != STUDY or receipt["generated"] is not fixture:
        raise ValueError("wrong study or input class")
    if not fixture and len(bytes.fromhex(receipt["original_evidence_sha256"])) != 32:
        raise ValueError("missing independent source binding")
    pins = receipt["sha256"]
    required = {E_PATH, I_PATH, *(CACHE + "/" + key for key in
                                ("splits.json", "meta.json", "norm.npz", "DONE.json"))}
    def verified(key):
        return snapshot(root / key, pins.get(key))
    meta = json.loads(verified(CACHE + "/meta.json"))
    splits = json.loads(verified(CACHE + "/splits.json"))
    if e1.make_splits(meta, SALT) != splits:
        raise ValueError("source-derived split mismatch")
    counts = [len(splits[p]) for p in ("pool", "val", "test")]
    done = json.loads(verified(CACHE + "/DONE.json"))
    if counts != [done["n_" + p] for p in ("pool", "val", "test")]:
        raise ValueError("cache completion count mismatch")
    if not fixture and (counts != [781, 106, 80] or round(e1.minutes_of(meta, splits["pool"]), 1) != 506.0):
        raise ValueError("registered pool mismatch")
    identities = [(r["session_name"], r["block"], r["trial"]) for r in meta]
    if len(set(identities)) != len(meta):
        raise ValueError("duplicate input identity")
    order = {p: [identities[i] for i in splits[p]] for p in ("pool", "val", "test")}
    if receipt["order_sha256"] != digest(order) or receipt["vocab_sha256"] != digest(e1.VOCAB):
        raise ValueError("original order or vocabulary mismatch")
    with np.load(io.BytesIO(verified(CACHE + "/norm.npz")), allow_pickle=False) as z:
        mean, std = z["mean"], z["std"]
    x = {}
    for session in sorted({r["session"] for r in meta}):
        key = f"{CACHE}/sess{int(session)}.npz"
        required.add(key)
        with np.load(io.BytesIO(verified(key)), allow_pickle=False) as z:
            data, offsets = z["x"], z["off"]
        for i, row in enumerate(meta):
            if row["ok"] and row["session"] == session:
                r = row["row"]
                x[i] = data[offsets[r]:offsets[r+1]]
    if required != set(pins):
        raise ValueError("input inventory mismatch")
    sources = {}
    for arm, key in (("E", E_PATH), ("I", I_PATH)):
        obj = torch.load(io.BytesIO(verified(key)), weights_only=True, map_location="cpu")
        if obj["step"] != 30000:
            raise ValueError("wrong source checkpoint step")
        sources[arm] = obj["model"]
    store = SimpleNamespace(meta=meta, splits=splits, x=x, mean=mean, std=std, n_sessions=len(mean),
                            tgt={i: e1.encode(meta[i]["text"]) for i in x}, length={i: len(v) for i, v in x.items()})
    if any(store.length[i] != meta[i]["T"] or not len(store.tgt[i]) for i in store.x):
        raise ValueError("invalid row binding")
    return digest(receipt), store, sources


def slot_data(store, seed, j):
    pool = e1.budget_subset(store.meta, store.splits["pool"], None, SALT, seed)
    assignment = range(len(pool)) if j is None else e1.derangement(
        len(pool), np.random.default_rng([seed, 77 + j]))
    labels = {i: store.tgt[pool[k]] for i, k in zip(pool, assignment)}
    for i, tokens in labels.items():
        if len(tokens) + int(np.sum(tokens[:-1] == tokens[1:])) > store.length[i]:
            raise ValueError("infeasible CTC alignment")
    return pool, labels


def head_start(store):
    pool = store.splits["pool"]
    frames = sum(store.length[i] for i in pool)
    tokens = sum(len(store.tgt[i]) for i in pool)
    ratio = frames / tokens
    return {"frames": frames, "tokens": tokens, "F": ratio,
            "bias": round(math.log((len(e1.VOCAB) - 1) * (ratio - 1)), 1)}

