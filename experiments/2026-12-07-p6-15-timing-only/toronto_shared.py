"""Shared Toronto CNN timing control. See toronto-shared.md for the registration gate."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import hashlib
import io
import json
import math
import os
from pathlib import Path
from runpy import run_path
import sys
from tempfile import mkdtemp
import time
from unittest.mock import patch

import numpy as np

from fidetype.adapters import toronto_semg as T
from fidetype.benchmark import scorecard, timing_only, tracks
from fidetype.benchmark.scoring import to_jsonable
from fidetype.benchmark.timing_evidence import ReferenceDigest, SCHEMA, run_binding
from fidetype.utils.atomic import replace_retry, write_text_atomic

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LIVE = run_path(str(HERE / "live_bindings.py"))
EMG = LIVE["local"]("emg_card")
TRACK = "toronto-semg"
CARDS = REPO / "benchmark/results/v0.2"
REGIMES = {"xsession": "cross-session", "calib": "session-calibrated", "xsubject": "cross-subject"}
FITS = {"xsession": ("xsession",), "calib": ("calib_a",),
        "xsubject": tuple(f"xsubject_f{i}" for i in range(4))}
POLICIES = ("crc", "trust", "always-commit")
# In POLICIES order. Each digest covers the manifest, units and both controls.
PINS = {
    "xsession": (
        "e4a2c99c39bff546df423631ea3cb998d1fc42531cff6ff3cb0efc62e8425699",
        "24f95112bf971ccbdf31b2513e5fc5bc5693f83d085db7d850f9af3abd00d669",
        "03ab86f5bb1195412194a0aa7e7d352d93d27376cc2b03329770538f80af6061"),
    "calib": (
        "d345c69579307f42f74b0ebf53c7fba0a3c2cc0fc641dfa3a4f0cbcdba711943",
        "8550e11c05e6995d12b0952d3992dc52614462e8948cc470cb07f24bfd2efad5",
        "df792ebab23a5d7d1d1d038d5f4a07b88639755d70137d718ae71e606064e135"),
    "xsubject": (
        "a2ee67521b98f34f7ef747c9861e9fbffbb8811e93859e88a04f19cc06af3b2d",
        "e06a5af64529561bdf31aa01abb5105436db0238560539afce556e6156c4be1f",
        "14cb97cf4191441f5c452ce685b50df42b5dfe2af0f161d5e58c945720c5b2cb"),
}
# Recordings, retained windows, scored sentences, key placements, participants.
ROSTER = (1968, 29824, 551, 17087, 19)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def array_hash(x):
    return hashlib.sha256(np.ascontiguousarray(x).view(np.uint8)).hexdigest()


def alignment(cache):
    """Read metadata only, including original event indices before any edge skips."""
    files = json.loads((cache / "files.json").read_bytes())
    with np.load(cache / "windows.npz", allow_pickle=False) as z:
        fi, y, t, press = (z[k] for k in ("file_idx", "label", "t", "press_idx"))
    require(len(files) == ROSTER[0] and len({f["key"] for f in files}) == len(files)
            and all(a.shape == (ROSTER[1],) for a in (fi, y, t, press))
            and [a.dtype.str for a in (fi, y, t, press)] == ["<i4", "<i2", "<f8", "<i2"]
            and np.isfinite(t).all() and np.all((y >= 0) & (y < 27)), "invalid window inventory")
    sizes = [f["n_events"] for f in files]
    require(np.array_equal(fi, np.repeat(np.arange(len(files)), sizes))
            and np.array_equal(press, np.concatenate([np.arange(n) for n in sizes])),
            "missing, reordered or duplicate presses")
    return fingerprint([files, *(array_hash(a) for a in (fi, y, t, press))]), files, fi, y


def policies(archive, split):
    result = {}
    for regime, name in REGIMES.items():
        common, choices = [], []
        for policy, pin in zip(POLICIES, PINS[regime], strict=True):
            stem = f"{TRACK}__cnn-{regime}__{policy}"
            folder = archive / "submissions" / stem
            binding = run_binding(folder, split)
            manifest = scorecard.load_manifest(folder)
            card = json.loads((CARDS / (stem + ".json")).read_bytes())
            require(binding["submission_sha256"] == pin and binding["regime"] == name
                    and card["schema"] == scorecard.RESULT_SCHEMA_V02 and card["track"] == TRACK
                    and card["regime"] == name and card["sources"] == [stem]
                    and card["track_info"]["split_digest"] == split["digest"]
                    and card["decoder"] == manifest.base.decoder and card["policy"] == manifest.base.policy
                    and card["controls"]["basis"] == manifest.controls
                    and scorecard.check_submission(TRACK, folder, split)["controls_complete"],
                    "archived policy or binding changed")
            common.append({k: v for k, v in manifest.raw.items() if k not in ("policy", "guarantee", "entry_id")})
            top = {}
            for kind in ("real", *scorecard.CONTROL_KINDS):
                rows, _ = scorecard.read_outputs(folder, kind)
                if policy == "always-commit":
                    require(all(r.action == "commit" for r in rows.values()), "unexpected withheld output")
                top[kind] = {k: r.texts[0] for k, r in rows.items()}
            choices.append(top)
            require(binding == run_binding(folder, split), "submission changed during admission")
            result[stem] = (regime, folder, binding, card)
        require(common[0] == common[1] == common[2] and choices[0] == choices[1] == choices[2],
                "archived policies do not share decoder outputs")
    require(len({v[2]["submission_sha256"] for v in result.values()}) == 9, "duplicate binding")
    return result


def inventory(raw, cache, corpus, split, truth):
    units = EMG.checked_units(split, raw, cache=str(cache), sentences=str(corpus))
    test = tracks.select_units(split, units, "test", "sentence")
    totals = LIVE["verify_truth"](TRACK, test, truth)
    require((totals["units"], totals["keys"], totals["clusters"]) == ROSTER[2:], "wrong test roster")
    return test


def admission(root):
    raw = root / "raw" / TRACK / "extracted"
    cache = root / "cache" / TRACK / "v1"
    corpus = root / "lm/eng_tatoeba_heldout.txt"
    archive = root / "derived/p6-02b-v02-entries"
    split = tracks.load_split(TRACK)
    require(not tracks.check_split(split), "invalid registered split")
    truth = scorecard.read_truth(archive / "truth/toronto-semg.jsonl", TRACK, split)
    inventory(raw, cache, corpus, split, truth)
    aligned, files, fi, _ = alignment(cache)
    recs = T.list_recordings(raw / "CleanData")
    require([r.key for r in recs] == [f["key"] for f in files], "historical order changed")
    sidecars = [raw / "Warnings.csv", corpus]
    for session in sorted({r.path.parent.parent for r in recs}):
        sidecars.extend([session / "Keylogs.txt", session / "LAG_TIMINGS.csv"])
    entries = policies(archive, split)
    meta = fingerprint([split["digest"], aligned, [sha(p) for p in sidecars],
                        {stem: (b, c) for stem, (_, _, b, c) in entries.items()}])
    return dict(raw=raw, corpus=corpus, split=split, truth=truth, recs=recs, files=files, fi=fi,
                aligned=aligned, entries=entries, metadata=meta)


def verify_splits(root, trainer, inputs):
    """Check the stored fold assignments and all original train/val/predict sizes."""
    folds, people = trainer.splits(inputs["files"], inputs["fi"])
    published = json.loads((root / "runs/emg-toronto/splits.json").read_bytes())
    rebuilt = {"xsubject_fold_of": people, **{k: list(map(len, v)) for k, v in folds.items()}}
    require(rebuilt == published, "historical fold assignment changed")


def binding(inputs, trainer, prep):
    """Only a registered run reads RHD bytes. Bind the complete files, including counters."""
    import scipy
    sources = [__file__, EMG.__file__, T.__file__, timing_only.__file__, trainer.__file__,
               prep.__file__, EMG.TORONTO / "config.json"]
    return fingerprint([inputs["metadata"], [sha(r.path) for r in inputs["recs"]],
                        [sha(p) for p in sources], sys.version, np.__version__, scipy.__version__,
                        trainer.torch.__version__, trainer.CONFIG])


def save(path, key, data):
    """Atomically replace a single bound snapshot with its integrity check."""
    digest = hashlib.sha256(key.encode() + data).digest()
    pending = path.with_suffix(".pending")
    with pending.open("wb") as dst:
        dst.write(digest)
        dst.write(data)
    replace_retry(pending, path)


def restore(path, key):
    require(not path.is_symlink(), "redirected snapshot")
    raw = path.read_bytes()
    require(raw[:32] == hashlib.sha256(key.encode() + raw[32:]).digest(), "snapshot or binding changed")
    return raw[32:]


def fit_one(trainer, arm, work, key, name, sp, x, y, files, fi):
    """Only the sealed epoch pair or completed predictions survive into another attempt."""
    tag = f"{arm}-{name}"
    fit_key = fingerprint([key, tag, *(array_hash(indices) for indices in sp)])
    finished = work / (tag + ".pred")
    if not finished.exists():
        epoch = work / (tag + ".epoch")
        trainer.RUNS = Path(mkdtemp(dir=work, prefix=tag + "-"))
        trainer.LOGF = trainer.RUNS / "train.log"
        dest = trainer.RUNS / name
        dest.mkdir()
        best, latest = dest / "best.pt", dest / "latest.pt"
        if epoch.exists():
            with np.load(io.BytesIO(restore(epoch, fit_key)), allow_pickle=False) as z:
                best.write_bytes(z["best"].tobytes())
                latest.write_bytes(z["latest"].tobytes())

        original = trainer.save_checkpoint

        def checkpoint(payload, path):
            original(payload, path)
            if path == latest:
                buf = io.BytesIO()
                np.savez(buf, best=np.frombuffer(best.read_bytes(), np.uint8),
                         latest=np.frombuffer(latest.read_bytes(), np.uint8))
                save(epoch, fit_key, buf.getvalue())

        # Keep the historical trainer intact. Restrict loading even though its
        # resume path explicitly passes weights_only=False.
        with patch.object(trainer, "save_checkpoint", checkpoint), patch.dict(
                os.environ, TORCH_FORCE_WEIGHTS_ONLY_LOAD="1"):
            trainer.run_one(name, sp, x, y, files, fi, trainer.torch.device("cpu"))
        save(finished, fit_key, (dest / "preds.npz").read_bytes())
    with np.load(io.BytesIO(restore(finished, fit_key)), allow_pickle=False) as z:
        idx, logits = z["idx"], z["logits"]
    require(np.array_equal(idx, sp[2]) and logits.shape == (len(idx), 27)
            and np.isfinite(logits).all(), "incomplete or invalid prediction fold")
    return logits.argmax(1)


def cache_key(key, arm):
    # Reject seals from the earlier, pre-verification publication order.
    return fingerprint(["verified-pair-v2", key, arm])


def prepare(prep, arm, work, inputs, key):
    """Return a verified previous cache or a fresh, unpublished staging directory."""
    cache = work / arm
    if cache.exists():
        require(not cache.is_symlink() and restore(cache / "seal", cache_key(key, arm))
                == sha(cache / "windows.npz").encode(), "window cache changed")
    else:
        cache = Path(mkdtemp(dir=work, prefix="prep-"))
        prep.RAW, prep.CACHE = inputs["raw"], cache
        order = {r.key: i for i, r in enumerate(inputs["recs"])}
        replaced = []

        def replace(rec, shape):
            replaced.append(rec.key)
            channels, samples = shape
            return timing_only.noise_samples(order[rec.key], 0, samples, channels).T

        with (cache / "output.log").open("x", encoding="utf-8") as log, redirect_stdout(log):
            prep.main(replace_samples=replace if arm == "noise" else None)
        if arm == "noise":
            require(replaced == list(order), "unexpected replacement order")
    require(alignment(cache)[0] == inputs["aligned"], "window alignment changed")
    test = inventory(inputs["raw"], cache, inputs["corpus"], inputs["split"], inputs["truth"])
    return cache, test


def placements(test, files, fi, y):
    """Map the registered per-recording ordinals, retaining repeated placements."""
    lookup, seen = {}, Counter()
    for i, j in enumerate(fi):
        lookup[f"{files[j]['key']}#{seen[j]}"] = i
        seen[j] += 1
    groups = {}
    refs = ReferenceDigest()
    for unit in test:
        idx = [lookup[p] for p in unit.ref["presses"]]
        text = "".join(T.KEY_CHARS[y[i]] for i in idx)
        require(text == unit.payload.rsplit("|", 1)[0] and all(
            files[fi[i]]["participant"] == unit.group and files[fi[i]]["session"] == "T2"
            and files[fi[i]]["order"] >= 2 for i in idx), "incorrect test placement")
        groups.setdefault(unit.group, []).extend(idx)
        refs.add(tracks.id_hash(TRACK, unit.id), tracks.group_hash(TRACK, unit.group), text)
    return groups, refs.digest()


def train_arm(trainer, arm, work, key, cache, test, inputs):
    trainer.CACHE = cache
    x, y, fi, files = trainer.load()
    require(x.shape == (ROSTER[1], 16, 700) and x.dtype == np.float16
            and all(np.isfinite(chunk).all() for chunk in np.array_split(x, 64)), "bad window data")
    archive_hash = sha(cache / "windows.npz")
    require(restore(cache / "seal", cache_key(key, arm)) == archive_hash.encode()
            and files == inputs["files"] and np.array_equal(fi, inputs["fi"]), "cache changed during load")
    arm_key = fingerprint([key, archive_hash])
    groups, digest = placements(test, files, fi, y)
    folds, _ = trainer.splits(files, fi)
    tensor = trainer.torch.from_numpy(x)
    counts = {}
    for regime, names in FITS.items():
        pred = np.full(len(y), -1)
        for name in names:
            tr, va, pr = folds[name]
            require(min(len(tr), len(va), len(pr)) > 0 and len(np.unique(pr)) == len(pr)
                    and not np.intersect1d(fi[np.r_[tr, va]], fi[pr]).size
                    and not np.intersect1d(fi[tr], fi[va]).size and np.all(pred[pr] < 0),
                    "invalid or overlapping folds")
            if regime == "xsubject":
                participants = np.array([f["participant"] for f in files])
                require(not np.intersect1d(participants[fi[np.r_[tr, va]]], participants[fi[pr]]).size,
                        "participant overlap")
            pred[pr] = fit_one(trainer, arm, work, arm_key, name, folds[name], tensor, y, files, fi)
        counts[regime] = {}
        for person, idx in groups.items():
            require(np.all(pred[idx] >= 0), "unscored test placement")
            counts[regime][person] = (len(idx), int((pred[idx] == y[idx]).sum()))
    return counts, digest


def write(path, obj):
    with path.open("x", encoding="utf-8") as out:
        json.dump(obj, out, indent=2, allow_nan=False)


def score_all(stage, inputs, real, noise):
    require(real[1] == noise[1], "different arm references")
    diagnostics, checks = {}, {}
    for stem, (regime, folder, bound, old) in inputs["entries"].items():
        a, b = real[0][regime], noise[0][regime]
        require(a.keys() == b.keys() and all(a[p][0] == b[p][0] for p in a), "cluster mismatch")
        counts = [(n, hits, b[p][1]) for p, (n, hits) in a.items()]
        evidence = stage / (stem + "-evidence.json")
        write(evidence, dict(schema=SCHEMA, binding=bound, reference_sha256=real[1], counts=counts))
        card = to_jsonable(scorecard.score(TRACK, folder, inputs["truth"], split=inputs["split"],
                                           B=2000, seed=0, timing_evidence=evidence))
        result = card["decoder_timing_control"].copy()
        require(result.pop("submission_sha256") == bound["submission_sha256"]
                and result["n"] == ROSTER[3] and result["clusters"] == ROSTER[4]
                and diagnostics.setdefault(regime, result) == result, "policy timing mismatch")
        checks[stem] = card["metrics"] == old["metrics"] and card["status"] == old["status"]
        write(stage / (stem + "-card.json"), card)
    write(stage / "comparison.json", dict(diagnostics=diagnostics, historical_match=checks))
    return 0 if all(checks.values()) else 1


def measure(root, work, inputs, trainer):
    verify_splits(root, trainer, inputs)
    prep = EMG.module(EMG.TORONTO / "prep.py")
    key = binding(inputs, trainer, prep)
    stamp = work / "inputs.json"
    if stamp.exists():
        require(json.loads(stamp.read_bytes()) == key, "changed run inputs")
    else:
        write_text_atomic(stamp, json.dumps(key))
    def verify():
        current = admission(root)
        verify_splits(root, trainer, current)
        require(binding(current, trainer, prep) == key, "source or implementation drift")

    # No stage is reusable until both arms agree and all sources still match.
    # If interrupted between renames, the first published arm is already verified.
    caches = {}
    pending = {}
    for arm in ("real", "noise"):
        stage, test = prepare(prep, arm, work, inputs, key)
        caches[arm] = (work / arm, test)
        if stage != work / arm:
            pending[arm] = (stage, sha(stage / "windows.npz").encode())
        verify()
    require(caches["real"][1] == caches["noise"][1], "sentence allocation changed")
    for arm, (stage, digest) in pending.items():
        save(stage / "seal", cache_key(key, arm), digest)
        stage.rename(work / arm)

    real, noise = [train_arm(trainer, a, work, key, *caches[a], inputs) for a in caches]
    stage = Path(mkdtemp(dir=work, prefix="cards-"))
    code = score_all(stage, inputs, real, noise)
    verify()
    stage.rename(work / "result")
    return code


def pilot(trainer, inputs):
    """Generated training and centered inference batches. The roster supplies sizes only."""
    torch = trainer.torch
    tc = trainer.TC
    batch = tc["batch_size"]
    torch.manual_seed(0)
    gen = torch.Generator().manual_seed(0)
    x = torch.randn(1024, 16, 700, dtype=torch.float16, generator=gen)
    y = torch.arange(batch) % 27
    model = trainer.ConvNet(dropout=tc["dropout"])
    opt = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=tc["weight_decay"])

    def step():
        model.train()
        xb = trainer.augment(trainer.crop(x[torch.arange(batch)].float(), True, gen), gen)
        loss = trainer.F.cross_entropy(model(xb), y, weight=torch.ones(27))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()

    def seconds(fn):
        fn()
        times = []
        for _ in range(3):
            start = time.perf_counter()
            fn()
            times.append(time.perf_counter() - start)
        return float(np.median(times))

    train_s = seconds(step)
    eval_s = seconds(lambda: trainer.predict(model, x, np.arange(1024), torch.device("cpu")))
    folds, _ = trainer.splits(inputs["files"], inputs["fi"])
    sizes = [tuple(map(len, folds[name])) for names in FITS.values() for name in names]
    per_epoch = sum(math.ceil(tr / batch) * train_s + math.ceil(va / 1024) * eval_s for tr, va, _ in sizes)
    final = sum(math.ceil(pr / 1024) * eval_s for _, _, pr in sizes)
    print(json.dumps(dict(train_batch_s=train_s, eval_batch_s=eval_s, fit_sizes=sizes,
                          two_arm_hours={e: 2 * (per_epoch * e + final) / 3600 for e in (16, tc["epochs"])},
                          window_bytes=ROSTER[1] * 16 * 700 * 2)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--pilot", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = parser.parse_args(argv)
    require(all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            and all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                                      "OPENBLAS_NUM_THREADS")), "CPU masks required")
    root = args.root.expanduser()
    if args.run:
        root = root.resolve(strict=True)
    inputs = admission(root)
    print("Toronto roster, historical alignment and nine policies verified", flush=True)
    if args.check:
        return 0
    trainer = EMG.module(EMG.TORONTO / "train.py")
    torch = trainer.torch
    require(torch.version.cuda is None and not getattr(torch.version, "hip", None), "CPU PyTorch required")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    if args.pilot:
        verify_splits(root, trainer, inputs)
        pilot(trainer, inputs)
        return 0
    from filelock import FileLock

    work = root / "derived" / HERE.name / "toronto-registered-01"
    require(work.resolve() == work and not work.is_relative_to(REPO), "private scratch required")
    work.mkdir(parents=True, exist_ok=True)
    with FileLock(work / "active.lock", timeout=0):
        require(not (work / "result").exists(), "already completed")
        return measure(root, work, inputs, trainer)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"Toronto stopped ({type(exc).__name__})") from None
