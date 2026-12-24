"""Private F-U1-s2 comparator input from a separately rebuilt M4. No study entry point."""
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "experiments/2026-12-10-self-teaching-harm"))
import compare_top1_v2 as audit
import static_policy_v2 as policy

BASE = "derived/p15-49/base/final.pt"
GUARD = "derived/p15-cg/guard/start_guard.json"
E2 = audit.pinned_source(policy.SOURCES["e2"], "67f75bb30f6ce3c50420b8981f1a9004f07a8b27")
ORDER = policy._definitions(E2, ("stream_order",), {}).stream_order


def _inference(torch):
    # The registered F replay decodes C separately, in stable length batches of 16.
    train = audit.HERE.parent / "2026-11-15-m4-13-long-train/train.py"
    source = audit.pinned_source(train, "2fd3ce2fa185f1a002154674254aefac0f614a56")
    trainer = policy._definitions(source, ("collate",), dict(torch=torch, np=np, math=math, PAD_BINS=100))
    return policy._definitions(E2, ("log_probs",), dict(torch=torch, np=np, M=trainer)).log_probs


def _decoder(resources, route_pin, fixed, names):
    import torch
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model

    audit.require(torch.get_num_threads() == 1)
    digest, settings, pins, sources = policy._inputs()
    audit.require(digest == route_pin)
    keys = dict(guard=GUARD, cmudict=audit.LEXICON, char_lm="lm/" + policy.TEXT["char_lm"],
                word_counts_cache="lm/" + policy.TEXT["word_counts_cache"])
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for role, key in keys.items():
            audit.require(pins[role] == fixed[key])
            path = Path(tmp) / Path(key).name
            path.write_bytes(audit.checked(audit.member(resources, key), fixed[key]))
            paths[role] = path
        view, _ = policy._runtime(sources, settings, paths)

    data = audit.checked(audit.member(resources, BASE), fixed[BASE])
    ck = torch.load(io.BytesIO(data), weights_only=True, map_location="cpu")
    audit.require(ck["sessions"] == names and ck["step"] == 30000 and ck["train_config"]["fast_gru"] is False)
    model = build_torch_model(LookaheadGRUConfig(**ck["model_config"])).eval()
    model.load_state_dict(ck["model"], strict=True)
    with torch.no_grad():
        for s in audit.PHASE_C:
            model.day_W[s].copy_(model.day_W[7])
            model.day_b[s].copy_(model.day_b[7])
    forward = _inference(torch)
    return lambda items, signal: forward(model, items, signal, "cpu"), view


def _length(z, key):
    # Read shape only, including for excluded checks. The M4 writer uses NPY v1.
    with z.zip.open(key + ".npy") as stream:
        fmt = np.lib.format
        audit.require(fmt.read_magic(stream) == (1, 0))
        shape, _, dtype = fmt.read_array_header_1_0(stream)
        audit.require(dtype == np.float16 and len(shape) == 2 and shape[1] == 512 and shape[0] > 0)
        return shape[0]


def _session(s, counts, texts, z, forward, view):
    audit.require(len(z.files) == len(set(z.files)))
    order = audit.source_order(z, counts["session"], counts, ORDER)
    audit.require(len(order) == 69 + audit.PHASE_C[s])
    start = 69 + (48 if s == 17 else 0)
    rows = []
    for j, (identity, part, i) in enumerate(order):
        phase = "A" if j < 24 else "B" if j < 69 else "C"
        row = dict(si=s, idx=j, id=identity, part=part, i=i, phase=phase, shown="base",
                   n_bins=_length(z, f"{part}_X{i}"))
        rows.append(row)

    def signal(item):
        row = rows[item["idx"]]
        if "top1" not in row:
            return np.zeros((item["n_bins"], 512), np.float16)
        x = z[f"{row['part']}_X{row['i']}"]
        audit.require(np.isfinite(x).all())
        return x

    # Keep all C slots for padding geometry. No targets enter inference.
    for row in rows[start::2]:
        row["top1"] = None
    items = [dict(si=s, idx=r["idx"], n_bins=r["n_bins"], ph=np.empty(0, np.int64)) for r in rows[69:]]
    for row, lp in zip(rows[69:], forward(items, signal), strict=True):
        if "top1" in row:
            audit.require(lp.shape == ((row["n_bins"] - 14) // 4 + 1, 41) and len(lp) and np.isfinite(lp).all())
            row["top1"] = view(lp)["top1"]
            audit.require(isinstance(row["top1"], str))
    for row in rows:
        if row["phase"] != "B" and "top1" not in row:
            row["truth"] = texts[row["part"]][row["i"]]
            audit.require(isinstance(row["truth"], str) and row["truth"].split())
    return b"".join(json.dumps(r, allow_nan=False).encode() + b"\n" for r in rows)


def reproduce(rebuilt, manifest, pin, resources, route_pin, destination):
    """Publish seven private comparison projections atomically. Return the independent manifest pin."""
    rebuilt, resources, destination = map(audit.local, (rebuilt, resources, destination))
    audit.require(not destination.exists() and not any(destination.is_relative_to(p)
                  for p in (REPO, rebuilt, resources)))
    pins = audit.parse(audit.checked(audit.local(manifest), pin))
    counts = audit.committed(audit.TABLE)["sessions"]
    names = [r["session"] for r in counts]
    archives = {s: names[s] + ".npz" for s in audit.PHASE_C}
    audit.exact_keys(pins, ["sessions.json", "texts.json", *archives.values()])

    def read(key):
        return audit.checked(audit.member(rebuilt, key), pins[key])

    audit.require(audit.parse(read("sessions.json")) == names)
    texts = audit.parse(read("texts.json"))
    _, fixed = audit.inventory(names, audit.committed(audit.RELEASE))
    forward, view = _decoder(resources, route_pin, fixed, names)
    files = {}
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        out = Path(tmp) / "comparison"
        out.mkdir()
        for s, key in archives.items():
            with np.load(io.BytesIO(read(key)), allow_pickle=False) as archive:
                data = _session(s, counts[s], texts[names[s]], archive, forward, view)
            name = f"S{s}.jsonl"
            (out / name).write_bytes(data)
            files[name] = hashlib.sha256(data).hexdigest()
        receipt = json.dumps(dict(run="F-U1-s2", basis="reproduced", files=files), sort_keys=True).encode()
        (out / "manifest.json").write_bytes(receipt)
        out.rename(destination)
    return hashlib.sha256(receipt).hexdigest()
