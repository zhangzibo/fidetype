"""One paired KT fit for two archived v0.2 submissions. Use --check for metadata only."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, mkdtemp

import numpy as np

from fidetype.adapters import kt_semg as K
from fidetype.benchmark import scorecard, timing_only, tracks
from fidetype.benchmark.scoring import to_jsonable
from fidetype.benchmark.timing_evidence import ReferenceDigest, SCHEMA, run_binding

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CARDS = REPO / "benchmark/results/v0.2"
HISTORY = HERE.parent / "2026-11-16-p6-02-scorer/results/kt.json"
TRACK = "kt-semg"
PREFIX = "kt-semg__lda-oracle__"
# Exact historical submission bytes, including controls and original line endings.
SUBMISSIONS = {
    "guard": "c9c2b40b78c0e288ea3858839c57cd41b434bea169b22ee54f939da44f1b684a",
    "always-commit": "076c00d0844537afc0ff24a67c5e49894adaf87e77b6df71a427b659e214afc9",
}
TEST_KEYS = 28863
IN_VOCAB = 28850
CHUNK = 8 << 20

spec = importlib.util.spec_from_file_location("live_bindings", HERE / "live_bindings.py")
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)
emg = live.local("emg_card")


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as src:
        while block := src.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def check_pair(folders, split):
    """Check the historical writer's top-1 projection, including the two controls."""
    bindings, common = {}, []
    for policy, folder in folders.items():
        binding = run_binding(folder, split)
        manifest = scorecard.load_manifest(folder)
        old = json.loads((CARDS / (folder.name + ".json")).read_bytes())
        checked = scorecard.check_submission(TRACK, folder, split)
        if (binding["submission_sha256"] != SUBMISSIONS[policy]
                or old["schema"] != scorecard.RESULT_SCHEMA_V02 or old["track"] != TRACK
                or old["track_info"]["split_digest"] != split["digest"]
                or old["regime"] != binding["regime"] or old["sources"] != [folder.name]
                or old["decoder"] != manifest.base.decoder or old["policy"] != manifest.base.policy
                or old["controls"]["basis"] != manifest.controls or not checked["controls_complete"]):
            raise ValueError("submission does not match the registered policy")
        bindings[policy] = binding
        common.append({k: v for k, v in manifest.raw.items() if k not in ("policy", "guarantee")})
    if common[0] != common[1] or len(set(SUBMISSIONS.values())) != 2:
        raise ValueError("expected distinct submissions of the same decoder")
    for kind in ("real", *scorecard.CONTROL_KINDS):
        guard, _ = scorecard.read_outputs(folders["guard"], kind)
        commits, _ = scorecard.read_outputs(folders["always-commit"], kind)
        if guard.keys() != commits.keys() or any(
            commits[k].action != "commit" or commits[k].texts != row.texts[:1]
            or commits[k].score != row.score for k, row in guard.items()
        ):
            raise ValueError("outputs do not share the decoder top choice")
    if bindings != {p: run_binding(f, split) for p, f in folders.items()}:
        raise ValueError("submission changed during admission")
    return bindings


def admission(root):
    """Metadata only. The KT split builder stats the CSVs without opening them."""
    raw = root / "raw" / TRACK
    archive = root / "derived/p6-02-scorer"
    folders = {p: archive / "submissions" / (PREFIX + p) for p in SUBMISSIONS}
    split = tracks.load_split(TRACK)
    if tracks.check_split(split):
        raise ValueError("invalid KT split")
    units = emg.checked_units(split, raw)
    truth = scorecard.read_truth(archive / "truth/kt-semg.jsonl", TRACK, split)
    totals = live.verify_truth(TRACK, tracks.select_units(split, units, "test"), truth)
    eligible = sum(code in K.KEY_VOCAB for r in truth.values() for code in r["text"].split())
    history = json.loads(HISTORY.read_bytes())
    if (totals != dict(units=history["n_test"], keys=TEST_KEYS, clusters=split["counts"]["run"]["test"])
            or eligible != IN_VOCAB or split["counts"]["segment"]["cal"] != history["n_cal"]):
        raise ValueError("historical KT roster changed")
    # Include exact start files (only their date enters the split) and full key logs.
    snapshot = []
    train_keys = 0
    for run in (u for u in units if u.set == "run"):
        stat = Path(run.ref["csv"]).stat()
        if not 0 < stat.st_size <= 2_000_000_000:
            raise ValueError("unexpected CSV size")
        if run.split == "train":
            train_keys += sum(K.key_class(k.char) is not None for k in K.read_keys(run.ref["keys"]))
        snapshot.append((run.id, stat.st_size, stat.st_mtime_ns, sha(run.ref["keys"]), sha(run.ref["ts"])))
    if train_keys != history["n_train_keys"]:
        raise ValueError("training roster changed")
    return split, truth, folders, check_pair(folders, split), snapshot


def blocks(path, digest):
    """Yield complete rows, including a final row with no newline."""
    with path.open("rb") as src:
        header = src.readline(65537)
        fields = header.rstrip(b"\r\n").split(b"\t")
        if len(header) > 65536 or len(fields) != K.N_CHANNELS + 1 or fields[0].strip() != b"Time":
            raise ValueError("unexpected KT header")
        digest.update(header)
        rest = b""
        while data := src.read(CHUNK):
            digest.update(data)
            buf = rest + data
            cut = buf.rfind(b"\n") + 1
            rest = buf[cut:]
            if len(rest) > 65536:
                raise ValueError("oversized KT row")
            if cut:
                yield buf[:cut]
        if rest.strip():
            yield rest


def stream_pair(path, ordinal, samples, times, expected_sha):
    """Use the same absolute sample indices for both arms, even across chunk boundaries."""
    fs = K.SAMPLE_RATE_HZ
    width = round(K.WINDOW_PRE_S * fs) + round(K.WINDOW_POST_S * fs)
    centers = np.rint(times * fs).astype(np.int64)
    order = centers.argsort(kind="stable")
    ends = centers[order] + round(K.WINDOW_POST_S * fs)
    features = [np.empty((len(times), 2 * K.N_CHANNELS)) for _ in range(2)]
    carry = np.empty((0, K.N_CHANNELS), dtype=np.float32)
    seen = done = 0
    digest = hashlib.sha256()
    for block in blocks(path, digest):
        rows = K._parse_rows(block, K.N_CHANNELS + 1)[:, 1:]
        if not np.isfinite(rows).all():
            raise ValueError("nonfinite sample")
        start = seen - len(carry)
        seen += len(rows)
        buf = np.concatenate((carry, rows))
        # Flush clipped right edges at the physical end, never at an internal boundary.
        stop = len(order) if seen == samples else int(ends.searchsorted(seen, side="right"))
        idx = order[done:stop]
        if len(idx):
            local = (centers[idx] - start) / fs
            features[0][idx] = K.window_features(buf, local)
            noise = timing_only.noise_samples(ordinal, start, seen, K.N_CHANNELS)
            features[1][idx] = K.window_features(noise, local)
        done = stop
        carry = buf[-width:].copy()
    if seen != samples or done != len(order) or digest.hexdigest() != expected_sha:
        raise ValueError("recording changed during extraction")
    return tuple(K.standardize_run(x) for x in features)


def cached_pair(work, run, ordinal, split_digest, expected_metadata=None):
    """Recount and rehash even on resume. Reject stale or corrupt checkpoints."""
    path = Path(run.ref["csv"])
    digest = hashlib.sha256()
    n = sum(sum(bool(line.strip()) for line in block.split(b"\n")) for block in blocks(path, digest))
    times, labels, offset, metadata = emg.kt_alignment(run, n)

    def verify_alignment():
        if ((expected_metadata is not None and metadata != expected_metadata)
                or metadata != (sha(run.ref["keys"]), sha(run.ref["ts"]))):
            raise ValueError("KT alignment metadata changed")

    verify_alignment()
    identity = json.dumps(dict(
        split=split_digest, run=run.id, ordinal=ordinal, samples=n, offset_hours=offset,
        csv=digest.hexdigest(), keys=metadata[0], start=metadata[1],
        numpy=np.__version__, runner=sha(__file__), producer=sha(emg.__file__),
        adapter=sha(K.__file__), noise=sha(timing_only.__file__),
    ))
    prefix = f"pair-{ordinal:02d}-"
    found = list(work.glob(prefix + "*.npz"))
    if found:
        file = found[0]
        if len(found) != 1 or file.is_symlink() or file.name != prefix + sha(file) + ".npz":
            raise ValueError("damaged or duplicate KT checkpoint")
        with np.load(file, allow_pickle=False) as z:
            if z["identity"].item() != identity:
                raise ValueError("checkpoint inputs changed")
            arms = z["real"], z["timing"]
    else:
        arms = stream_pair(path, ordinal, n, times, digest.hexdigest())
    if any(x.shape != (len(labels), 2 * K.N_CHANNELS) or not np.isfinite(x).all() for x in arms):
        raise ValueError("invalid KT features")
    if not found:
        with NamedTemporaryFile(dir=work, delete=False) as f:
            np.savez(f, identity=identity, real=arms[0], timing=arms[1])
        temp = Path(f.name)
        target = work / (prefix + sha(temp) + ".npz")
        verify_alignment()
        temp.rename(target)
    else:
        verify_alignment()
    print(f"Run ordinal {ordinal} " + ("verified" if found else "saved"), flush=True)
    return labels, arms


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as dst:
        dst.write(json.dumps(obj, allow_nan=False, indent=2) + "\n")


def measure(root, work, inputs):
    split, truth, folders, bindings, snapshot = inputs
    history = json.loads(HISTORY.read_bytes())
    references = ReferenceDigest()
    sizes = []
    historical_counts = emg.kt_counts(
        root / "raw" / TRACK, split, references,
        feature_reader=lambda run, ordinal: cached_pair(work, run, ordinal, split["digest"], snapshot[ordinal][-2:]),
        expected_train_keys=history["n_train_keys"], scored_sizes=sizes,
    )
    # v0.2 includes known W3C codes outside the model vocabulary. Both arms miss
    # those positions by construction. Never rewrite truth to shrink the scorer's denominator.
    counts = []
    for size, (n, hits, null_hits) in zip(sizes, historical_counts, strict=True):
        if n > size:
            raise ValueError("inconsistent KT denominators")
        counts.append((size, hits, null_hits))
    eligible = timing_only.paired_accuracy(historical_counts)
    if eligible["n"] != IN_VOCAB:
        raise ValueError("unexpected historical denominator")
    stage = Path(mkdtemp(dir=work, prefix="pending-"))
    summary = {"historical_test_key_accuracy": history["test_key_accuracy"], "policies": {}}
    results = []
    for policy, folder in folders.items():
        evidence = stage / (policy + "-evidence.json")
        write_json(evidence, dict(schema=SCHEMA, binding=bindings[policy],
                                  reference_sha256=references.digest(), counts=counts))
        card = to_jsonable(scorecard.score(TRACK, folder, truth, split=split, B=2000, seed=0,
                                           timing_evidence=evidence))
        old = json.loads((CARDS / (folder.name + ".json")).read_bytes())
        summary["policies"][policy] = dict(metrics_match=card["metrics"] == old["metrics"],
                                           status_match=card["status"] == old["status"])
        result = card["decoder_timing_control"].copy()
        if result.pop("submission_sha256") != SUBMISSIONS[policy]:
            raise ValueError("wrong policy binding")
        results.append(result)
        write_json(stage / (policy + "-card.json"), card)
    if results[0] != results[1] or results[0]["n"] != TEST_KEYS or admission(root) != inputs:
        raise ValueError("paired results or inputs changed")
    summary["card_diagnostic"] = results[0]
    summary["in_vocabulary_diagnostic"] = eligible
    summary["real_matches_history"] = eligible["real_accuracy"] == history["test_key_accuracy"]
    passed = summary["real_matches_history"] and all(all(v.values()) for v in summary["policies"].values())
    summary["historical_checks_passed"] = passed
    write_json(stage / "comparison.json", summary)
    stage.rename(work / "result")
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="private data root")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="metadata only, no fit or writes")
    mode.add_argument("--run", metavar="TAG", help="start or resume after review and registration")
    args = parser.parse_args(argv)
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise ValueError("set CPU masks and thread limits")
    root = args.root.resolve(strict=True)
    inputs = admission(root)
    print("KT metadata and both submission bindings verified", flush=True)
    if args.check:
        return 0
    if not re.fullmatch("[a-zA-Z0-9_-]{1,48}", args.run):
        raise ValueError("invalid run tag")
    work = root / "derived" / HERE.name / ("kt-" + args.run)
    if work.resolve() != work or work.is_relative_to(REPO):
        raise ValueError("require a private, unredirected working folder")
    work.mkdir(parents=True, exist_ok=True)
    if (work / "result").exists() or (work / "result").is_symlink():
        raise FileExistsError("completed result already exists")
    status = measure(root, work, inputs)
    print("Historical checks passed" if status == 0 else "Historical mismatch. Withhold both cards.")
    return status


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"KT stopped ({type(exc).__name__})") from None
