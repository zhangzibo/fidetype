"""Read-only validation frame audit. Only generated inputs belong in unit tests."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from zipfile import ZIP_STORED, ZipFile

import numpy as np

if __package__:
    from . import check
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check


# Published checkpoint identifiers, independent of local decode metadata.
CHECKPOINT = {
    "t15": "2b92ab33d12d4b887eed150b09749fec303e3286aa84e05442721444a9351fd5",
    "m413": "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72",
    "t12": "5317b0600a5cbfc6679116d2c47f4da1007a1544a63962d8dbdf9308f1063787",
}
T12 = "2026-11-13-confirmatory-t12-v2"
# Whole logprobs.npz file, published at 1f6936fb, b11d8336 and f7a9ff4d.
T12_ARCHIVE_SHA256 = "db858561bc5cce1d671b8ef75b4cc9b18dec882ed463f341830b98cb801b1cbe"
T12_ARCHIVE_LIMIT = 32 * 1024 * 1024
T15 = "m4-01-02-lookahead"
M4_MODEL = dict(n_in=512, n_out=41, n_sessions=45, hidden=768, layers=5, patch=14, stride=4,
                smooth_sd=2., la_max=25, la_proj=64, dropout=.4)
T12_MODEL = dict(n_in=512, input_layer="per-session affine 512->512 (identity init) + softsign",
                 smooth_sd_bins=2., smooth="causal half-Gaussian (past bins only, so latency 0)",
                 patch=32, stride=4, gru_layers=5, hidden=1024, dropout=.4, lr=.0005, warmup_steps=500,
                 weight_decay=1e-5, batch=64, white_noise_sd=.8, offset_sd=.2, max_epochs=120,
                 patience=20, seed=0, checkpoint_minutes=5, adam_eps=1e-8, time_mask_n=0,
                 time_mask_max_bins=0, layer_norm=False, stop_epoch=None)
PRODUCER = "experiments/2026-11-17-trust-reruns-m4-13/decode_cpu.py"
PREP = {
    T15: ("2026-11-13-" + T15, "60e4b1beb30e205315a94519cb9b431d2a79d1fee166e3208414e6a487a6a6bb"),
    T12: (T12, "7059099aad2e471f3e937e4d9a545ec0188dbe63af8a5834d15368d382f889be"),
}
CACHE = {
    "t15": ("m2-19-trust-retune", "logprobs-m2-19-m4-12-fixed0.npz", "decode-m2-19-m4-12-fixed0.json"),
    "m413": ("trust-reruns-m4-13", "logprobs-m4-13-long0-val_select.npz", "decode-m4-13-long0-val_select.json"),
    "t12": (T12, "logprobs.npz", "logprobs-meta.json"),
}


def _require(ok):
    if not ok:
        raise ValueError


def _json(raw):
    return json.loads(raw, object_pairs_hook=check.metadata.unique)


def _sessions(root, decoder):
    folder = T12 if decoder == "t12" else T15
    experiment, pin = PREP[folder]
    prep = Path(__file__).resolve().parents[2] / "experiments" / experiment / "results/prep.json"
    raw = prep.read_bytes().replace(b"\r\n", b"\n")
    _require(sha256(raw).hexdigest() == pin)
    rows = _json(raw)["sessions"]
    if folder == T12:
        return [(r["session"], r["role"], r["n_pool"]) for r in rows
                if r["role"] in ("fit_a", "calibration")]
    _require(_json((root / folder / "sessions.json").read_bytes()) == [r["session"] for r in rows])
    _require(all(r["n_val_select_oov"] == 0 for r in rows))
    return [(r["session"], "val_select", r["n_val_select"]) for r in rows]


def _provenance(d, decoder, n, total):
    _require(d["checkpoint_sha256"] == CHECKPOINT[decoder])
    expected = T12_MODEL if decoder == "t12" else M4_MODEL
    cfg = d["config" if decoder == "t12" else "model_config"]
    _require(json.dumps(cfg, sort_keys=True) == json.dumps(expected, sort_keys=True))
    if decoder == "t12":
        _require(d["parts"] == ["val", "pool"] and d["n_streams"] == total)
        _require(d["epoch"] == 102 and "script" not in d and "model_config" not in d)
    else:
        _require(d["lookahead_bins"] == [0] and "config" not in d)
        if decoder == "m413":
            _require(d["script"] == PRODUCER and d["step"] == 115000 and d["threads"] == 4)
            _require(d["run"] == "m4-13-long0" and d["part"] == "val_select" and d["device"] == "cpu")
            _require(d["limit"] == 0 and d["sessions"] is None and d["n_items"] == total == n)
        else:
            _require(d["device"] == "cuda" and d["epoch"] == 98 and "script" not in d)
            _require(d["run"] == "m4-12-fixed0" and d["parts"]["val_select"] == n)
            _require(set(d["parts"]) == {"val_select", "val_eval"} and sum(d["parts"].values()) == total)


def _names(z):
    names = set(z.namelist())
    _require(len(names) == len(z.infolist()) and all(i.filename == i.orig_filename for i in z.infolist()))
    return names


def _array(z, name, *, frames=None, read=False):
    """Read an exact producer member. Bound shape and payload before allocating."""
    info = z.getinfo(name)
    _require(info.compress_type == ZIP_STORED)
    with z.open(info) as f:
        _require(np.lib.format.read_magic(f) == (1, 0))
        shape, fortran, dtype = np.lib.format.read_array_header_1_0(f)
        n, width = shape
        _require(type(n) is int and type(width) is int)
        _require(0 < n <= 8192 and info.file_size == f.tell() + n * width * dtype.itemsize)
        if frames is None:
            _require(not read and width == 512 and dtype == "<f2")
            return n
        _require(n == frames and width == 41 and not fortran and dtype == "<f4")
        if read:
            return np.frombuffer(f.read(), dtype=dtype).reshape(shape)


def _roster(root, decoder, sessions):
    """Reconstruct order, lengths and draws without opening the candidate archive."""
    split, n, _ = check.metadata.SPLITS[decoder]
    rng = np.random.Generator(np.random.PCG64([0, 13]))
    rows, groups = [], []
    folder, part, patch = (T12, "pool", 32) if decoder == "t12" else (T15, "val_select", 14)
    for session, role, count in sessions:
        group = []
        with ZipFile(root / folder / (session + ".npz")) as z:
            inputs = [f"{part}_X{i}.npy" for i in range(count)]
            _require({k for k in _names(z) if k.startswith(part + "_X")} == set(inputs))
            for i, name in enumerate(inputs):
                bins = _array(z, name)
                frames = (bins - patch) // 4 + 1
                if decoder == "t12":  # Only this decoder pads short trials.
                    frames = max(1, frames)
                _require(frames > 0)
                raw = f"{session}|{part}|{i}" + ("" if decoder == "t12" else "|L0")
                key = sha256(f"{decoder}:{CHECKPOINT[decoder]}:{raw}".encode()).hexdigest()
                draw = check._digest(check._draw(rng, (frames, 41)))
                rows.append([role, key, frames, 41, draw])
                group.append((raw + ".npy", key, frames))
        groups.append(group)
    _require(len(rows) == n)
    pin = sha256(json.dumps([decoder, split, rows], separators=(",", ":")).encode()).hexdigest()
    tracks = {"real": [r[:4] for r in rows], "noise_mix_5": rows, "noise_mix_10": rows}
    doc = dict(decoder=decoder, split=split, tracks=tracks)
    check.metadata.validate(doc, pin)
    return doc, pin, groups


def _upstream(folder, sessions, groups, approved):
    # Original CPU decoder writes these session files before merging the candidate.
    parts = folder / ("parts-m4-13-long0-val_select-" + CHECKPOINT["m413"][:12])
    paths = [parts / f"{i:02d}-{s}.npz" for i, (s, _, _) in enumerate(sessions)]
    _require(set(parts.glob("*.npz")) == set(paths))
    _require(set(approved) == {"checkpoint_sha256", "parts"} and
             approved["checkpoint_sha256"] == CHECKPOINT["m413"] and type(approved["parts"]) is list)
    pins = {}
    for path, group, digest in zip(paths, groups, approved["parts"], strict=True):
        _require(not path.is_symlink() and path.stat().st_nlink == 1)
        with path.open("rb") as stream:
            data = stream.read(16 * 1024 * 1024 + 1)
        _require(len(data) <= 16 * 1024 * 1024 and sha256(data).hexdigest() == digest)
        with ZipFile(BytesIO(data)) as z:
            _require(_names(z) == {name for name, _, _ in group})
            for name, key, frames in group:
                pins[key] = check._digest(_array(z, name, frames=frames, read=True))
    return pins


def _historical_snapshot(path):
    """Authenticate the raw container before exposing any bytes to ZipFile."""
    _require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1)
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        _require(info.st_nlink == 1 and info.st_size <= T12_ARCHIVE_LIMIT)
        raw = stream.read(T12_ARCHIVE_LIMIT + 1)
    _require(len(raw) == info.st_size and sha256(raw).hexdigest() == T12_ARCHIVE_SHA256)
    return raw


def audit(decoder, *, signal_sha256=None, historical_archive=False):
    """Use approved validation bindings only. Expose aggregate counts or a fixed failure stage."""
    stage = "invalid validation binding mode"
    try:
        _require(type(historical_archive) is bool and
                 (not historical_archive or (decoder == "t12" and signal_sha256 is None)))
        root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "derived"
        directory, filename, sidecar = CACHE[decoder]
        folder = root / directory
        path = folder / filename
        if historical_archive:
            stage = "historical T12 archive unavailable or invalid"
            snapshot = _historical_snapshot(path)
        stage = "validation roster or upstream feature headers unavailable or invalid"
        sessions = _sessions(root, decoder)
        doc, pin, groups = _roster(root, decoder, sessions)
        entries = [entry for group in groups for entry in group]
        stage = "validation cache, provenance or inventory unavailable or invalid"
        if not historical_archive:
            _require(not path.is_symlink() and path.stat().st_nlink == 1)
        with ZipFile(BytesIO(snapshot) if historical_archive else path) as z:
            names = _names(z)
            _provenance(_json((folder / sidecar).read_bytes()), decoder, len(entries), len(names))
            # Use only the central directory for non-validation entries.
            if decoder == "t12":
                allowed = {s for s, _, _ in sessions}
                selected = {k for k in names if "|pool|" in k and k.split("|")[0] in allowed}
            else:
                selected = {k for k in names if "|val_select|" in k}
            _require(selected == {name for name, _, _ in entries})
            if historical_archive:
                signal_sha256 = {key: check._digest(_array(z, name, frames=frames, read=True))
                                 for name, key, frames in entries}
            else:
                for name, _, frames in entries:
                    _array(z, name, frames=frames)

            stage = "independent signal bindings unavailable or invalid"
            if decoder == "m413":
                signal_sha256 = _upstream(folder, sessions, groups, signal_sha256)
            _require(type(signal_sha256) is dict and set(signal_sha256) == {k for _, k, _ in entries})
            _require(all(re.fullmatch("[0-9a-f]{64}", v) for v in signal_sha256.values()))
            stage = "validation signal or frame verification failed"
            trials = ((key, _array(z, name, frames=frames, read=True)) for name, key, frames in entries)
            report = check.check(doc, trials, roster_sha256=pin, signal_sha256=signal_sha256)
            return {k: report[k] for k in ("paired_rows", "frames_per_track", "matrices_checked")}
    except Exception:
        pass
    raise ValueError(stage)


def main(args):
    if tuple(args) == ("t12", "--historical-archive"):
        binding = dict(historical_archive=True)
    elif len(args) == 2 and args[0] in CACHE and args[1] == "--pins-stdin":
        try:
            raw = sys.stdin.buffer.read(131073)
            _require(len(raw) <= 131072)
            binding = dict(signal_sha256=_json(raw))
        except Exception:
            sys.exit("invalid private signal bindings")
    else:
        sys.exit("expected a validation decoder with --pins-stdin or t12 --historical-archive")
    try:
        print(json.dumps(audit(args[0], **binding)))
    except ValueError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main(sys.argv[1:])
