"""Prepare the P15-05 input tuple on tune keys only. No fit or calibration draw.

During split preparation run holdout.py write --out <own-folder> --tune-labels.
Then run decode_tune.py [--keys KEY ...] in a CPU PyTorch environment. This
pre-training dry run uses the pinned M4-13 reference decoder. It prints only
counts and never writes model output or fitted values. After training, use
tune_inputs(checkpoint="holdout") for the registered final decoder's
(log-probabilities, target texts, phoneme strings). Only tune keys are allowed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holdout as H
from tune_smoke import validated_tune_keys
from fidetype.adapters import b2t25 as B
from fidetype.decoders.lookahead_gru import LookaheadGRUConfig

# M4-13 results/eval.json. Smoke only: never substitute these weights for the new decoder.
REFERENCE_SHA256 = "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"


def load_checkpoint(root, checkpoint, signature, torch, *, expected_sha256=None):
    if checkpoint == "reference":
        if expected_sha256 is not None and expected_sha256 != REFERENCE_SHA256:
            raise ValueError("expected digest differs from the pinned reference")
        path = root.parent / "runs" / "m4-13-long0" / "best.pt"
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != REFERENCE_SHA256:
                raise ValueError("wrong M4-13 reference checkpoint")
            stream.seek(0)
            return torch.load(stream, map_location="cpu", weights_only=True)
    if checkpoint != "holdout":
        raise ValueError("unknown checkpoint stage")
    import train_holdout as trainer

    own = root / "t15-calho"
    ledger = own / "training-clock.sqlite"
    path = own / "runs" / trainer.RUN / "latest.pt"
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM launches WHERE split=? AND outcome='done'", (signature,)).fetchone():
            raise ValueError("holdout training has not completed for this split")
        with path.open("rb") as stream:
            if trainer.checkpoint_step(stream, db, signature) != trainer.STEPS:
                raise ValueError("expected the final holdout checkpoint")
            if expected_sha256 is not None:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha256:
                    raise ValueError("holdout checkpoint changed before inference")
                stream.seek(0)
            return torch.load(stream, map_location="cpu", weights_only=True)


def decode_logprobs(root, sessions, items, checkpoint, signature, *, expected_sha256=None, features_of=None):
    # E2's read-only batched inference helper uses the frozen M4-13 collate,
    # native evaluation model, L=0 and n_frames(length) cropping in input order.
    os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    sys.path.insert(0, str(HERE.parent / "2026-11-23-e2-self-teaching-t15"))
    import e2

    e2.T.set_threads(1)
    e2.torch.set_num_threads(1)
    ck = load_checkpoint(root, checkpoint, signature, e2.torch, expected_sha256=expected_sha256)
    cfg = e2.T.model_config(len(sessions))
    if ck.get("sessions") != sessions or ck["model_config"] != cfg.to_dict():
        raise ValueError("checkpoint day layers or model configuration differ from the source")
    model = e2.build_torch_model(cfg)
    model.load_state_dict(ck["model"])
    if features_of is None:
        features_of = lambda row: row["features"]
    return e2.log_probs(model, items, features_of, "cpu")


def tune_inputs(requested=None, *, checkpoint):
    keys = validated_tune_keys(requested)
    root = H.DERIVED_ROOT.resolve()
    own = root / "t15-calho"
    source = root / "m4-01-02-lookahead"
    label_path = own / "tune-labels.json"
    if label_path.resolve() != label_path:
        raise ValueError("redirected tune references")
    references = json.loads(label_path.read_text(encoding="utf-8"))
    split = (own / "split.json").read_bytes()
    digest = hashlib.sha256(split).hexdigest()
    labels = references["texts"]
    version = H.tune_source_version(source)
    if (references["split_sha256"] != digest or set(labels) != set(json.loads(split)["tune"])
            or references.get("source_labels_sha256") != H.tune_label_digest(version, digest, labels)):
        raise ValueError("tune references differ from the verified split; repeat split preparation")
    sessions = json.loads((source / "sessions.json").read_text(encoding="utf-8"))
    if not isinstance(sessions, list) or len(sessions) != len(set(sessions)):
        raise ValueError("invalid session order")
    by_day = defaultdict(list)
    for key in keys:
        day, part, index = key.split("|")
        if day not in sessions or part != "train":
            raise ValueError("unknown day or partition in tune set")
        by_day[day].append((key, int(index)))

    loaded = {}
    for day, entries in by_day.items():
        si = sessions.index(day)
        with np.load(source / f"{day}.npz", allow_pickle=False) as z:
            known = z["train_known"]
            for key, i in entries:
                if known.ndim != 1 or known.dtype != np.bool_ or i >= len(known) or not known[i]:
                    raise ValueError("tune key has no known training label")
                x, ph = z[f"train_X{i}"], z[f"train_ph{i}"]
                if x.ndim != 2 or x.shape[1] != 512 or not np.isfinite(x).all():
                    raise ValueError("expected finite M4-13 features with 512 channels")
                if (ph.ndim != 1 or not ph.size or ph.dtype.kind not in "iu"
                        or (ph <= 0).any() or (ph >= len(B.VOCAB)).any()):
                    raise ValueError("invalid reference phoneme ids")
                loaded[key] = dict(si=si, features=x, n_bins=len(x), ph=ph.astype(np.int64))
    if H.tune_source_version(source) != version:
        raise ValueError("tune source changed during input preparation")
    items = [loaded[key] for key in keys]
    texts = [" ".join(labels[k].split()) for k in keys]
    phonemes = [B.phonemes_to_symbols(B.VOCAB[i] for i in row["ph"]) for row in items]
    if not all(texts):
        raise ValueError("missing tune reference text")
    lp = decode_logprobs(root, sessions, items, checkpoint, digest)
    cfg = LookaheadGRUConfig()
    if len(lp) != len(items) or any(
        x.shape != (cfg.n_steps(row["n_bins"]), len(B.VOCAB)) or not len(x) or x.dtype != np.float32
        or not np.allclose(np.logaddexp.reduce(x, axis=1), 0, atol=1e-4)
        for x, row in zip(lp, items)
    ):
        raise ValueError("invalid decoder output for tune inputs")
    return lp, texts, phonemes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keys", nargs="+", metavar="KEY")
    args = parser.parse_args(argv)
    lp, _, _ = tune_inputs(args.keys, checkpoint="reference")
    print(f"tune pipeline inputs: {len(lp)} trials, {sum(map(len, lp))} frames")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
