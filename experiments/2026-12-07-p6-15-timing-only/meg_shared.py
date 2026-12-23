"""Paired synchronous SpanishBCBL key decoders. See meg-shared.md before admission."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
from runpy import run_path
import sys

import numpy as np

from fidetype.benchmark import timing_only
from fidetype.data import preprocess
from fidetype.decoders import keystroke as keys


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ORIGINAL = HERE.parent / "2026-11-08-m2-real-keystroke"
BINDINGS = run_path(str(HERE / "live_bindings.py"))
INDEX = BINDINGS["local"]("original_meg_index")
M2 = run_path(str(ORIGINAL / "run.py"))
CONFIG = M2["CONFIG"]
CHANNELS = 306
ARMS = ("real", "timing_only")
MODELS = ("lr", "mlp")


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _pinned(path, blob):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != blob:
        raise ValueError("historical decoder file changed")
    return json.loads(raw)


def _historical():
    if _pinned(ORIGINAL / "config.json", "8a6f26991ae3ddc836389fe72df7a9ecd85ad7fe") != CONFIG:
        raise ValueError("configuration mismatch")
    return _pinned(ORIGINAL / "results/decoder.json", INDEX.REPORT_BLOB)


def _file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def _binding(blocks, torch):
    # These hashes identify the current rerun, never the original signal bytes.
    digest = hashlib.sha256(_json([sys.version, np.__version__, torch.__version__, INDEX.REPORT_BLOB]))
    files = [Path(__file__), HERE / "live_bindings.py", HERE / "original_meg_index.py",
             ORIGINAL / "run.py", ORIGINAL / "config.json", Path(keys.__file__),
             Path(preprocess.__file__), Path(timing_only.__file__)]
    for i, row in enumerate(blocks):
        if row["noise_ordinal"] != i:
            raise ValueError("noncanonical noise order")
        path = Path(row["npz"])
        digest.update(_json([row["subject"], path.name, i]))
        files.extend([path, path.with_suffix(".json")])
    fingerprints = {path: _file_hash(path) for path in files}
    for value in fingerprints.values():
        digest.update(value)
    return digest.hexdigest(), fingerprints


def _checkpoint(path, binding, stats):
    payload = {"binding": binding, "stats": stats}
    with M2["_staged"](path) as tmp:
        tmp.write_bytes(_json(dict(payload, checksum=hashlib.sha256(_json(payload)).hexdigest())))


def _restore(path, binding):
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("redirected checkpoint")
    payload = json.loads(path.read_bytes(), object_pairs_hook=INDEX.unique_keys)
    checksum = payload.pop("checksum")
    if payload["binding"] != binding or checksum != hashlib.sha256(_json(payload)).hexdigest():
        raise ValueError("changed inputs, implementation or checkpoint")
    return payload["stats"]


def _validate_segments(side):
    """Check M2's sentence split and build_segments geometry before cutting windows."""
    n = side["n_times"]
    if type(n) is not int or n <= 0 or side["sfreq"] != 100:
        raise ValueError("invalid recording geometry")
    # Historical padding at 100 Hz. Include every logged key, even unscored ones.
    pre, post = 40, 50
    assignments = {}
    for seg in side["segments"]:
        target = seg.get("target_text")
        if type(target) is not str or seg.get("split") != preprocess.assign_split(target):
            raise ValueError("historical sentence split mismatch")
        start, end = seg.get("start_sample"), seg.get("end_sample")
        offsets = seg.get("key_samples")
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= n
                or not isinstance(offsets, list) or not offsets or len(offsets) != len(seg["key_chars"])
                or any(type(k) is not int or not 0 <= k < end - start for k in offsets)):
            raise ValueError("invalid segment or key geometry")
        if (start != max(0, start + min(offsets) - pre)
                or end != min(n, start + max(offsets) + post + 1)):
            raise ValueError("historical segment padding mismatch")
        if not seg["is_training"]:
            for offset, char in zip(offsets, seg["key_chars"], strict=True):
                if keys.key_class(char) is not None:
                    centre = start + offset
                    if assignments.setdefault(centre, seg["split"]) != seg["split"]:
                        raise ValueError("same key centre in different splits")


def _trials(rows, person, arm, fingerprints):
    """Use original trial extraction. Check retained units against the source in both arms."""
    trials = []
    seen = set()
    for row in rows:
        path = Path(row["npz"])
        meta = path.with_suffix(".json")
        raw = meta.read_bytes()
        if hashlib.sha256(raw).digest() != fingerprints[meta]:
            raise ValueError("sidecar changed during fit")
        side = json.loads(raw, object_pairs_hook=INDEX.unique_keys)
        if side["participant"] != person or side["subject"] != row["subject"]:
            raise ValueError("inconsistent block")
        _validate_segments(side)
        if arm == "real":
            block = preprocess.load_cached_block(path)
            if (_file_hash(path) != fingerprints[path] or block.sidecar != side or block.sfreq != side["sfreq"]
                    or block.data.shape != (CHANNELS, side["n_times"])):
                raise ValueError("signal geometry mismatch")
            data = block.data
            del block
        else:
            data = timing_only.noise_samples(row["noise_ordinal"], 0, side["n_times"], CHANNELS,
                                             seed=CONFIG["seed"]).T
        cut = keys.trials_from_segments(data, side["sfreq"], side, tuple(CONFIG["window_s"]), CONFIG["n_bins"])
        del data
        for trial, seg in zip(cut, side["segments"], strict=True):
            if trial.trial_id in seen:
                raise ValueError("duplicate trial")
            seen.add(trial.trial_id)
            if (trial.subject != row["subject"] or trial.session != side["session"]
                    or trial.block != side["block"] or trial.trial_idx != seg["trial_idx"]
                    or trial.split != seg["split"] or trial.split not in ("train", "val", "test")
                    or trial.is_training is not seg["is_training"]):
                raise ValueError("trial identity mismatch")
            if trial.is_training:
                continue
            expected = [(s, keys.key_class(c)) for s, c in zip(seg["key_samples"], seg["key_chars"], strict=True)
                        if keys.key_class(c) is not None]
            if (not np.array_equal(trial.labels, [k for _, k in expected])
                    or not np.array_equal(trial.key_times, np.array([s for s, _ in expected]) / side["sfreq"])
                    or trial.features.shape != (len(expected), CHANNELS * CONFIG["n_bins"])
                    or not np.isfinite(trial.features).all()):
                raise ValueError("key units or features mismatch")
            if trial.n_keys:
                trials.append(trial)
    return trials


def _train(trials):
    return M2["stack"]([t for t in trials if t.split == "train"])


def _score(trials, predict):
    counts = {"val": [0, 0], "test": [0, 0]}
    # Keep validation trial sums in original order to reproduce M2's exact pooled sum.
    losses = []
    for trial in trials:
        if trial.split == "train":
            continue
        lp = predict(trial.features)
        if lp.shape != (trial.n_keys, keys.N_CLASSES) or not np.isfinite(lp).all():
            raise ValueError("invalid predictions")
        counts[trial.split][0] += trial.n_keys
        counts[trial.split][1] += int((lp.argmax(1) == trial.labels).sum())
        if trial.split == "val":
            losses.append(-float(lp[np.arange(trial.n_keys), trial.labels].sum()))
    return dict(counts, losses=losses)


def _regression(trials):
    model, cv = keys.fit_logreg_cv(*_train(trials), lams=CONFIG["lr_lams"], n_folds=3, seed=CONFIG["seed"])
    return dict(_score(trials, model.predict_log_proba), lam=cv["lam"])


def _shared(subjects, load):
    # The original fit consumes data.items() once. Stream one ID at a time
    # rather than keeping an additional full copy of all input matrices.
    class Training:
        def items(self):
            for subject in subjects:
                yield subject, _train(load(subject))

    hp = {k: v for k, v in CONFIG["mlp"].items() if k != "enabled"}
    model = keys.SharedMLPDecoder(CHANNELS * CONFIG["n_bins"], subjects, device="cpu",
                                  seed=CONFIG["seed"], **hp).fit(Training())
    if model.best_epoch < 0 or len(model.history) != hp["epochs"] or any(
            not math.isfinite(v) for epoch in model.history for v in epoch.values()):
        raise ValueError("incomplete shared fit")
    scores = {}
    for s in subjects:
        scores[s] = _score(load(s), lambda x: model.predict_log_proba(s, x))
    return scores, model.best_epoch


def _select(stats, subjects):
    metrics = {}
    for kind in MODELS:
        rows = [stats[kind][s] for s in subjects]
        n = sum(row["val"][0] for row in rows)
        metrics[kind] = dict(val_acc=sum(row["val"][1] for row in rows) / n,
                             val_nll=sum(v for row in rows for v in row["losses"]) / n)
    return max(MODELS, key=lambda k: (metrics[k]["val_acc"], -metrics[k]["val_nll"])), metrics


def _report(stats, people, totals, old):
    subjects = sorted(people, key=lambda s: int(s[1:]))
    choices, validation = {}, {}
    mismatches = []
    for arm in ARMS:
        for kind in MODELS:
            for split in ("val", "test"):
                expected = old["decoder_metrics"][kind][split]
                for s in subjects:
                    n, hits = stats[arm][kind][s][split]
                    if n != expected[s]["n_keys"] or not 0 <= hits <= n:
                        raise ValueError("historical per-ID denominator or score mismatch")
        choices[arm], validation[arm] = _select(stats[arm], subjects)

    cards = {}
    for kind in (*MODELS, "selected"):
        rows = [stats[a][choices[a] if kind == "selected" else kind] for a in ARMS]
        clusters = defaultdict(lambda: [0, 0, 0])
        for s in subjects:
            cluster = clusters[people[s]]
            cluster[0] += rows[0][s]["test"][0]
            for i, row in enumerate(rows, 1):
                cluster[i] += row[s]["test"][1]
        cards[kind] = timing_only.paired_accuracy(list(clusters.values()))
        for split in ("val", "test"):
            ref = old["decoder_metrics"]["real" if kind == "selected" else kind][split]
            pairs = [rows[0][s][split] for s in subjects]
            n, hits = map(sum, zip(*pairs))
            if n != totals[split] or n != ref["all"]["n_keys"]:
                raise ValueError("historical total mismatch")
            if hits / n != ref["all"]["key_acc"] or any(
                    h / size != ref[s]["key_acc"] for s, (size, h) in zip(subjects, pairs)):
                mismatches.append(f"{kind}.{split}.accuracy")
    if validation["real"] != old["model_selection"]:
        mismatches.append("validation_selection_metrics")
    if choices["real"] != old["chosen_model"]:
        mismatches.append("chosen_model")
    if stats["real"]["best_epoch"] != old["mlp"]["best_epoch"]:
        mismatches.append("mlp.best_epoch")
    if any(stats["real"]["lr"][s]["lam"] != old["subjects"][s]["lr_lam"] for s in subjects):
        mismatches.append("lr.penalty")
    return dict(track="spanishbcbl-sync", metric="held-out top-1 key accuracy", cluster="participant",
                seed=0, control="continuous-timing-only", historical_signal_identity="unverified",
                historical_report_blob=INDEX.REPORT_BLOB, real_mismatches=mismatches,
                validation=validation, chosen=choices, comparisons=cards)


def run(cache, work, resume=False):
    import torch

    if torch.version.cuda is not None or torch.version.hip is not None:
        raise RuntimeError("CPU-only PyTorch required")
    torch.set_num_threads(1)
    cache = cache.resolve(strict=True)
    work = work.resolve()
    if work.is_relative_to(REPO) or work.is_relative_to(cache) or cache.is_relative_to(work):
        raise ValueError("separate private work directory required")
    old = _historical()
    blocks, people, totals = BINDINGS["meg_roster"](cache)
    binding, fingerprints = _binding(blocks, torch)
    grouped = defaultdict(list)
    for row in blocks:
        grouped[row["subject"]].append(row)
    subjects = sorted(people, key=lambda s: int(s[1:]))
    path = work / "progress.json"
    if resume:
        stats = _restore(path, binding)
    else:
        work.mkdir(mode=0o700)
        stats = {a: {"lr": {}} for a in ARMS}
        _checkpoint(path, binding, stats)

    for arm in ARMS:
        def load(s):
            return _trials(grouped[s], people[s], arm, fingerprints)

        for i, s in enumerate(subjects, 1):
            if s not in stats[arm]["lr"]:
                stats[arm]["lr"][s] = _regression(load(s))
                _checkpoint(path, binding, stats)
                print(f"{arm} LR {i}/{len(subjects)} complete", file=sys.stderr, flush=True)
        if "mlp" not in stats[arm]:
            stats[arm]["mlp"], stats[arm]["best_epoch"] = _shared(subjects, load)
            _checkpoint(path, binding, stats)
            print(f"{arm} shared fit complete", file=sys.stderr, flush=True)
    if _binding(blocks, torch)[0] != binding:
        raise ValueError("cache changed during fit")
    result = _report(stats, people, totals, old)
    with M2["_staged"](work / "aggregate.json") as tmp:
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        if os.environ.get(key) != ("-1" if key.endswith("DEVICES") else "1"):
            parser.error("set CPU masks and single-thread limits")
    run(args.cache, args.work, args.resume)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"MEG comparison stopped ({type(exc).__name__})") from None
