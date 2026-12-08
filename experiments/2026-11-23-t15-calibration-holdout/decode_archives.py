"""Produce both private draw archives after final training. Run with CPU Python -I.

The draw reader opens the generation selected by draw-inputs/archives.json.
Each generation contains both checkpoint-specific NPZs and SHA-256 companions.
Retries never edit a published generation. An interrupted run leaves the old
manifest usable. No calibration or evaluation scores are computed here.
"""
import hashlib
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decode_tune as D
import draw_holdout as draw
import holdout as H
import train_holdout as trainer


def feature_bins(z, name):
    # The frozen batcher sorts by length. Read only the NPY header here and let
    # its feature callback decompress each selected matrix when its batch runs.
    with z.zip.open(name + ".npy") as stream:
        version = np.lib.format.read_magic(stream)
        readers = {(1, 0): np.lib.format.read_array_header_1_0, (2, 0): np.lib.format.read_array_header_2_0}
        if version not in readers:
            raise ValueError("unsupported feature array header")
        shape, _, dtype = readers[version](stream)
    if len(shape) != 2 or shape[1] != 512 or shape[0] < D.LookaheadGRUConfig().patch or dtype.kind != "f":
        raise ValueError("expected a floating-point M4-13 feature matrix with 512 channels")
    return shape[0]


def prepare_rows(rows, handles, order):
    items = []
    for key, day, text in rows:
        _, part, i = key.split("|")
        z = handles[day]
        name = f"{part}_X{i}"
        phones = z[f"{part}_ph{i}"]
        if (phones.ndim != 1 or not phones.size or phones.dtype.kind not in "iu"
                or (phones <= 0).any() or (phones >= len(D.B.VOCAB)).any()):
            raise ValueError("invalid trial phonemes")
        items.append(dict(key=key, text=text, day=day, si=order[day], member=name, n_bins=feature_bins(z, name),
                          ph=phones.astype(np.int64)))
    return items


def write_archive(path, items, xs, digest, split, source, code):
    if len(xs) != len(items):
        raise ValueError("wrong decoder output count")
    arrays = {row["key"]: x for row, x in zip(items, xs)}
    with path.open("xb") as stream:
        np.savez(stream, **arrays, checkpoint_sha256=digest, split_sha256=split, source_sha256=source, code_sha256=code)
        stream.flush()
        os.fsync(stream.fileno())
    del arrays, xs
    # Validate the persisted arrays with the reader that will score them.
    expected = [draw.Trial(row["key"], "", "", row["n_bins"]) for row in items]
    with np.load(path, allow_pickle=False) as z:
        draw.read_frames(z, digest, split, source, expected, D.LookaheadGRUConfig(), code)
    checksum = draw.sha(path)
    with path.with_suffix(".sha256").open("x", encoding="ascii") as stream:
        stream.write(checksum + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return checksum


def reference_frames(root, common, config):
    """Read the two historical P15-22 L=0 caches selected in its registration."""
    xs, provenance = [], {}
    for part, directory in (("val_select", "trust-reruns-m4-13"), ("val_eval", "m4-13")):
        stem = "m4-13-long0-" + part
        raw = (root / directory / f"decode-{stem}.json").read_bytes()
        meta = json.loads(raw)
        keys = [r["key"] + "|L0" for r in common if r["key"].split("|")[1] == part]
        if (meta["run"], meta["part"], meta["checkpoint_sha256"], meta["step"], meta["lookahead_bins"],
                meta["n_items"], meta["model_config"]) != (
                "m4-13-long0", part, D.REFERENCE_SHA256, trainer.STEPS, [0], len(keys), config):
            raise ValueError("reference decode metadata differs from the registered checkpoint or partition")
        with (root / directory / f"logprobs-{stem}.npz").open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            stream.seek(0)
            with np.load(stream, allow_pickle=False) as z:
                if len(z.files) != len(keys) or set(z.files) != set(keys):
                    raise ValueError("reference cache keys differ from the registered partition")
                xs.extend(z[k] for k in keys)
            stream.seek(0)
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("reference cache changed while reading")
        provenance[part] = dict(archive_sha256=digest, metadata_sha256=hashlib.sha256(raw).hexdigest())
    return xs, provenance


def main():
    os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["OMP_NUM_THREADS"] = "1"
    root = H.DERIVED_ROOT.resolve()
    own, source = root / "t15-calho", root / "m4-01-02-lookahead"
    folder = own / "draw-inputs"
    generations = folder / "archives"
    if generations.resolve() != generations:
        raise ValueError("redirected decode output")
    split, final = draw.final_binding(root)
    code = draw.archive_code_id()
    snapshot = H.tune_source_version(source)
    sessions = json.loads((source / "sessions.json").read_bytes())
    import torch
    ck = D.load_checkpoint(root, "reference", split, torch)
    if ck["sessions"] != sessions or ck["step"] != trainer.STEPS:
        raise ValueError("wrong reference session order or checkpoint step")
    config = ck["model_config"]
    del ck
    held, select, evaluation = draw.draw_partitions(source, own, split)
    order = {s: i for i, s in enumerate(sessions)}
    generation = uuid4().hex
    receipt = dict(generation=generation, code_sha256=code, archives={},
                   runtime={"numpy": np.__version__, "torch": str(torch.__version__)})
    generations.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=generations, prefix="preparing-") as tmp:
        scratch = Path(tmp)
        with ExitStack() as stack:
            handles = {s: stack.enter_context(np.load(source / f"{s}.npz", allow_pickle=False)) for s in sessions}
            extra = prepare_rows(held, handles, order)
            common = prepare_rows(select + evaluation, handles, order)
            items = extra + common
            trial_hashes = {}
            def features(row):
                x = handles[row["day"]][row["member"]]
                if not np.isfinite(x).all():
                    raise ValueError("nonfinite M4-13 features")
                key = row["key"]
                trial_hashes[key] = draw.trial_digest(key, row["text"], row["ph"], x)
                return x
            xs = D.decode_logprobs(root, sessions, items, "holdout", split, expected_sha256=final, features_of=features)
            if len(trial_hashes) != len(items):
                raise ValueError("inference did not consume all registered feature matrices")
            receipt["trials_sha256"] = draw.content_sha(trial_hashes)
            stamp = draw.content_sha(snapshot)
            receipt["archives"]["holdout"] = write_archive(scratch / "holdout.npz", items, xs, final, split, stamp, code)
            del xs
            xs, receipt["reference_inputs"] = reference_frames(root, common, config)
            receipt["archives"]["reference"] = write_archive(scratch / "reference.npz", common, xs,
                                                            D.REFERENCE_SHA256, split, stamp, code)
        if (draw.final_binding(root) != (split, final) or H.tune_source_version(source) != snapshot
                or draw.archive_code_id() != code):
            raise ValueError("inputs changed while decoding; previous generation retained")
        scratch.rename(generations / generation)
        H._write_json(folder / "archives.json", receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
