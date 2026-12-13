"""Read-only preflight for one weaker-noise decoder input. No decoder imports.

load_inputs(set_name, *, derived_root, archive_reader=None) returns repeatable
trial_ids, truths and signals for run_pipeline. derived_root contains the
historical derived subdirectories. An optional trusted archive_reader(path)
must return a context manager exposing keys() and numeric ndarray members.
The default reads only NPZ with pickle disabled. Keep the result private.
"""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

import admission
from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.benchmark import hallucination as hb


T12 = "2026-11-13-confirmatory-t12-v2"


@dataclass(frozen=True, repr=False)
class HeldInputs:
    trial_ids: tuple
    truths: tuple
    signals: tuple
    signal_digest: str


def _json(path):
    return json.loads(path.read_bytes())


def _archive(path):
    return np.load(path, allow_pickle=False)


def _locations(set_name, root):
    if set_name == "t12":
        directory = root / T12
        config = admission._pinned(admission.REGISTRATION, f"experiments/{T12}/config.json")
        if _json(directory / "logprobs-meta.json")["checkpoint_sha256"] != config["decoder_checkpoint_sha256"]:
            raise ValueError("checkpoint mismatch")
        return directory, directory / "logprobs.npz"
    directory = root / "m4-01-02-lookahead"
    if set_name == "t15":
        return directory, directory / "logprobs-m4-12-fixed0.npz"
    filename = "logprobs-m4-13-long0-val_eval.npz"
    primary = root / "m4-13" / filename
    return directory, primary if primary.exists() else root / "trust-reruns-m4-13" / filename


def _ordered_rows(set_name, directory, keys):
    texts = _json(directory / "texts.json")
    if set_name == "t12":
        prep = admission._pinned(admission.REGISTRATION, f"experiments/{T12}/results/prep.json")
        for row in prep["sessions"]:
            if row["role"] == "test":
                session = row["session"]
                for i, truth in enumerate(texts[session]["pool"]):
                    key = f"{session}|pool|{i}"
                    yield key, key, truth
        return
    sessions = _json(directory / "sessions.json")
    order = {session: j for j, session in enumerate(sessions)}
    if len(order) != len(sessions):
        raise ValueError("duplicate session")
    selected = []
    for key in keys:
        if "|val_eval|" in key:
            session, part, index, lookahead = key.split("|")
            i = int(index)
            if part != "val_eval" or lookahead != "L0" or i < 0:
                raise ValueError("unexpected held key")
            selected.append((order[session], i, key, f"{session}|val|{index}", texts[session][part][i]))
    for _, _, key, trial_id, truth in sorted(selected):
        yield key, trial_id, truth


def _matrix(value):
    if (not isinstance(value, np.ndarray) or value.ndim != 2 or value.shape[0] == 0
            or value.shape[1] != len(SYMBOL_VOCAB) or value.dtype.kind not in "iuf"):
        raise ValueError("invalid score matrix")
    with np.errstate(over="raise", invalid="raise"):
        x = value.astype(np.float32)
    if np.isnan(x).any() or np.isposinf(x).any() or not np.isfinite(x).any(axis=1).all():
        raise ValueError("invalid frame probabilities")
    x.setflags(write=False)
    return x


def load_inputs(set_name, *, derived_root, archive_reader=None):
    if set_name not in admission.SETS:
        raise ValueError("unregistered decoder input")
    dataset, decoder, n = admission.SETS[set_name]
    split = admission._pinned(admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json")
    summary = admission._pinned(admission.HISTORY, f"{admission.RESULTS}/results.json")[set_name]
    if ((summary["dataset"], summary["decoder"], summary["n"]) != (dataset, decoder, n)
            or (split["dataset"], split["n_real"]) != (dataset, n)):
        raise ValueError("registered decoder input differs")
    try:
        directory, path = _locations(set_name, Path(derived_root))
        reader = _archive if archive_reader is None else archive_reader
        with reader(path) as archive:
            keys = list(archive.keys())
            if len(set(keys)) != len(keys):
                raise ValueError("duplicate archive member")
            rows = list(_ordered_rows(set_name, directory, keys))
            ids = tuple(row[1] for row in rows)
            truths = tuple(" ".join(row[2].split()) for row in rows)
            trials = [{"h": hb.trial_hash(dataset, key),
                       "text_sha256": hashlib.sha256(truth.encode()).hexdigest()[:16]}
                      for key, truth in zip(ids, truths)]
            if len(rows) != n or len(set(ids)) != n or trials != split["trials"]:
                raise ValueError("split differs")
            signals = tuple(_matrix(archive[key]) for key, _, _ in rows)
        digest = hb.make_signal_checks(signals, truths, seed=0, noise=0.05,
                                       trunc_levels=(0.25, 0.50, 0.75),
                                       noise_levels=(0.25, 0.50, 0.75)).digest()
    except MemoryError:
        raise
    except Exception:
        # Reader and decompressor exceptions can contain a private key or path.
        raise ValueError("private input unavailable, malformed or outside the registered split") from None
    if digest != summary["signal_digest"]:
        raise ValueError("historical signal digest differs")
    return HeldInputs(ids, truths, signals, digest)
