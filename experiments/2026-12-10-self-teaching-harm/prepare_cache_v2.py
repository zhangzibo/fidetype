"""Offline preparation for the optional static-policy cache contract. Never fits or scores cells."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from zipfile import BadZipFile

os.environ.update(OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np
import torch
from fidetype.adapters.b2t25 import VOCAB, normalize_words
from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model
from analysis_v2 import ARMS, SEEDS
from gate_v2 import PHASE_C, ReplayGate
from producer_v2 import _donors
from run_cache_v2 import array_member, checked, exact_keys, parse
import static_policy_v2 as policy

M4 = "derived/m4-01-02-lookahead"
FROZEN = "derived/p15-cg2/runs/F-U1-s2/items"
BASE = "derived/p15-49/base/final.pt"
TRAIN = HERE.parent / "2026-11-15-m4-13-long-train"
PREP = HERE.parent / "2026-11-13-m4-01-02-lookahead/results/prep.json"
PARTS = ("train", "val_select", "val_eval")
SESSIONS = (17, 19, 20, 22, 23, 25, 26)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    path.write_bytes(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def policy_files():
    return {"guard": "derived/p15-cg/guard/start_guard.json", "cmudict": "lexicon/cmudict/cmudict.dict",
            **{role: "lm/" + policy.TEXT[role] for role in ("char_lm", "word_counts_cache")}}


def seed_map():
    require(tuple(PHASE_C) == SESSIONS and tuple(SEEDS) == tuple(range(11, 16)) and ARMS == ("CL", "PZ"),
            "draft grid drift")
    grid = []
    # Bind the seed consumers as well as the seeds. Use Git's canonical LF blob format.
    for name, expected in (("update_v2.py", "820fdafb6d238ffd3690276c4d39c79bac7b0009"),
                           ("producer_v2.py", "53f22c976527549e4f7fc17dc51d111be2579442")):
        data = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        require(blob == expected, "reviewed seed consumer differs")
    for s in SESSIONS:
        n = (PHASE_C[s] - (48 if s == 17 else 0) + 1) // 2
        positions = tuple(range(n))
        for seed in SEEDS:
            for ai, arm in enumerate(ARMS):
                donors = _donors(positions, s, seed, arm)
                perm = [donors[i] for i in positions]
                require(sorted(perm) == list(positions) and all((i == j) == (arm == "CL")
                        for i, j in enumerate(perm)), "invalid donor mapping")
                grid.append([s, seed, arm, int(np.random.default_rng([seed, s, ai]).integers(2**31)), perm])
    return digest(json.dumps(grid, separators=(",", ":")).encode())


def inventory():
    counts = parse(PREP.read_bytes())["sessions"]
    files = [BASE, f"{M4}/sessions.json", f"{M4}/texts.json", *policy_files().values()]
    for s in SESSIONS:
        files.extend([f"{M4}/{counts[s]['session']}.npz", f"{FROZEN}/S{s}.jsonl"])
    return counts, files


@torch.no_grad()
def cache_session(dest, z, rows, model, s):
    # Match the original stable length sort, batches of eight and 100-bin padding.
    # Keep excluded B slots as zeros to preserve batch geometry without using B signals.
    order = sorted(rows, key=lambda r: r["n_bins"])
    arrays = {}
    captured = []
    hook = model.out.register_forward_pre_hook(lambda module, inputs: captured.append(inputs[0]))
    try:
        for a in range(0, len(order), 8):
            batch = order[a:a + 8]
            if all(r["phase"] == "B" for r in batch):
                continue
            lens = torch.tensor([r["n_bins"] for r in batch])
            x = torch.zeros(len(batch), math.ceil(int(lens.max()) / 100) * 100, model.cfg.n_in)
            for i, r in enumerate(batch):
                if r["phase"] != "B":
                    signal = array_member(z, f"{r['part']}_X{r['i']}")
                    require(signal.shape == (r["n_bins"], model.cfg.n_in) and signal.dtype == np.float16
                            and np.isfinite(signal).all(), "signal geometry or values differ")
                    x[i, :len(signal)] = torch.from_numpy(signal)
            model(x, torch.full((len(batch),), s), 0, lens)
            hidden = captured.pop()
            for i, (r, length) in enumerate(zip(batch, model.n_frames(lens).tolist(), strict=True)):
                if r["phase"] != "B":
                    h = hidden[i, :length].to(torch.float16).numpy().copy()
                    require(length > 0 and np.isfinite(h).all(), "invalid frozen features")
                    arrays[r["id"]] = h
    finally:
        hook.remove()
    keys = sorted(arrays)
    np.savez(dest, keys=np.array(keys), **{f"f{i}": arrays[k] for i, k in enumerate(keys)})


def prepare(root, destination, source_manifest, source_pin, policy_pin):
    """Read only named verified snapshots. Publish a complete new private directory on success."""
    torch.set_num_threads(1)
    require(not destination.exists() and not destination.resolve().is_relative_to(HERE.parents[1]),
            "destination must be a new private directory outside the repository")
    if destination.resolve().is_relative_to(root.resolve()):
        require(destination.resolve().is_relative_to((root / "derived/p19-08-self-teaching-harm-v2").resolve()),
                "destination overlaps another data directory")
    counts, files = inventory()
    pins = parse(checked(source_manifest, source_pin))
    exact_keys(pins, files)
    cg = parse((policy.CG / "config.json").read_bytes())["frozen"]
    require(pins[BASE] == cg["sha256"]["<bci-data>/" + BASE], "wrong E2 base identity")
    actual_policy, _, resources, _ = policy._inputs()
    require(policy_pin == actual_policy and all(pins[name] == resources[k] for k, name in policy_files().items()),
            "wrong policy resource identity")
    mapping = seed_map()
    require(mapping == SEED_MAPPING, "seed mapping drift")

    def read(name):
        return checked(root / name, pins[name])

    names = parse(read(f"{M4}/sessions.json"))
    require(names == [r["session"] for r in counts], "session index differs from committed preparation")
    ck = torch.load(io.BytesIO(read(BASE)), weights_only=True, map_location="cpu")
    require(ck["sessions"] == names and ck["step"] == 30000 and ck["train_config"]["fast_gru"] is False,
            "wrong base configuration")
    model = build_torch_model(LookaheadGRUConfig(**ck["model_config"])).eval()
    model.load_state_dict(ck["model"], strict=True)
    del ck
    require(model.cfg.n_out == 41 and model.cfg.n_sessions == len(names), "incompatible head")
    with torch.no_grad():
        for s in SESSIONS:
            model.day_W[s].copy_(model.day_W[7])
            model.day_b[s].copy_(model.day_b[7])
    e2 = policy._definitions(policy.SOURCES["e2"].read_bytes(), ("norm", "stream_order"), {})
    cmu = policy._definitions((TRAIN / "t15.py").read_bytes(), ("load_cmudict", "phonemize"), {"re": re})
    ph_id = {p: i for i, p in enumerate(VOCAB)}
    texts = parse(read(f"{M4}/texts.json"))
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        out = Path(scratch) / "bundle"
        out.mkdir()
        (out / "text").mkdir()
        for role, name in policy_files().items():
            path = out / "start_guard.json" if role == "guard" else out / "text" / policy.TEXT[role]
            path.write_bytes(read(name))
        lex = cmu.load_cmudict(out / "text" / policy.TEXT["cmudict"])
        np.savez(out / "head.npz", weight=model.out.weight.detach().numpy(), bias=model.out.bias.detach().numpy())
        roster, logs = {}, {}
        for s in SESSIONS:
            logs[s] = read(f"{FROZEN}/S{s}.jsonl")
            rows = map(parse, logs[s].splitlines())
            roster[s] = [{k: r[k] for k in ("si", "idx", "id", "phase")} for r in rows]
        gate = ReplayGate(roster)
        labels = {"training": {}, "evaluation": {}, "check": {}}
        for s in SESSIONS:
            roles = gate.roles(s)
            session = names[s]
            with np.load(io.BytesIO(read(f"{M4}/{session}.npz")), allow_pickle=False) as z:
                sizes, known = [], {}
                for part in PARTS:
                    n = 0
                    if f"{part}_n" in z:
                        count = array_member(z, f"{part}_n")
                        require(count.shape == () and count.dtype.kind in "iu", "invalid part count")
                        n = int(count)
                    flags = array_member(z, f"{part}_known") if n else np.zeros(0, bool)
                    require(n == counts[s]["n_" + part] and flags.shape == (n,)
                            and np.isin(flags, (0, 1)).all()
                            and n - int(flags.sum()) == counts[s]["n_" + part + "_oov"], "part inventory drift")
                    sizes.append(n)
                    known[part] = flags
                ids = [(p, i) for p, i in e2.stream_order(*sizes) if known[p][i]]
                geometry = []
                for (part, i), r in zip(ids, map(parse, logs.pop(s).splitlines()), strict=True):
                    key = f"{session}|{part}|{i}"
                    require(type(r["si"]) is int and type(r["idx"]) is int and type(r["i"]) is int
                            and (r["id"], r["part"], r["i"], r["shown"]) == (key, part, i, "base")
                            and type(r["n_bins"]) is int and r["n_bins"] > 0, "frozen item identity drift")
                    geometry.append({k: r[k] for k in ("part", "i", "id", "phase", "n_bins")})
                    if r["phase"] == "B":
                        continue
                    if key in roles.training:
                        require(isinstance(r["top1"], str), "missing frozen pseudo-label")
                        phones, ok = cmu.phonemize(e2.norm(r["top1"]), lex)
                        labels["training"][key] = [ph_id[p] for p in phones] if ok and phones else None
                    else:
                        phones = array_member(z, f"{part}_ph{i}")
                        require(phones.ndim == 1 and phones.size and phones.dtype.kind in "iu"
                                and np.all((phones > 0) & (phones < 41)), "invalid reference phones")
                        truth = texts[session][part][i]
                        require(isinstance(truth, str) and normalize_words(truth) == truth
                                and e2.norm(truth) == r["truth"] and truth.split(), "reference word drift")
                        ref, ok = cmu.phonemize(truth, lex)
                        require(ok and [ph_id[p] for p in ref] == phones.tolist(), "reference phone drift")
                        if key in roles.evaluation:
                            labels["evaluation"][key] = dict(phones=phones.tolist(), words=truth.split())
                        else:
                            labels["check"][key] = phones.tolist()
                cache_session(out / f"S{s}.npz", z, geometry, model, s)
        write_json(out / "roster.json", roster)
        write_json(out / "labels.json", labels)
        files = {p.name: digest(p.read_bytes()) for p in out.iterdir() if p.is_file() and p.name != "start_guard.json"}
        write_json(out / "manifest.json", dict(schema="self-teaching-cache-v2", origin="frozen-replay",
                                               policy_sha256=policy_pin, files=files))
        pin = digest((out / "manifest.json").read_bytes())
        code = {p.name: digest(p.read_bytes()) for p in [Path(__file__), HERE / "producer_v2.py",
                HERE / "update_v2.py", HERE / "gate_v2.py", HERE / "analysis_v2.py", HERE / "run_cache_v2.py",
                TRAIN / "t15.py", policy.SOURCES["e2"], PREP]}
        write_json(out / "preparation.json", dict(source_sha256=source_pin, bundle_sha256=pin,
                   seed_map_sha256=mapping, code=code, numpy=np.__version__, torch=str(torch.__version__)))
        out.rename(destination)
    return pin


SEED_MAPPING = "38c107bbe6d853c126921e9442c8b2dbaedb5fc86d346c1d919ab88668678b8d"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "destination", "source_manifest"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--policy-sha256", required=True)
    args = parser.parse_args()
    try:
        print(prepare(args.root, args.destination, args.source_manifest, args.source_sha256, args.policy_sha256))
    except (ValueError, KeyError, OSError, RuntimeError, TypeError, IndexError, BadZipFile, EOFError):
        parser.exit(2, "Preparation failed. Check private inputs and source identities.\n")
