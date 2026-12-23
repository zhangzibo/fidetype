"""One authorized calibration-only execution of plan 87aad081. See README.md."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from runpy import run_path
import sys

import numpy as np

from fidetype.adapters import kt_semg, text_nbest
from fidetype.demo.live import keys
from fidetype.live import build, model, runner, sources
from fidetype.lm import ngram
from fidetype.trust import dropin

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SDK = REPO / "src/fidetype"
KT = "kt-semg-lda"
LM = "eng_tatoeba_6gram_mkn.npz"
SUFFIXES = (".csv", "_keys.txt", "_ts.txt")


def pinned(path, digest):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"unexpected source or manifest: {path.name}")
    return data


def procedure():
    pinned(HERE / "plan.md", "e8d9468d613c7c33888cc4a510d9edbe06753f82c9f2c17efb70626d75703b19")
    pinned(HERE / "order_gate.py", "041f03a0a8c5f75d64d2e4c652e454da24d2305de7d111ee508aa7d03874d00d")
    pinned(HERE / "recheck.py", "0b328ad06beefbc7bbac6373cb71c9e7b745304b2050ff22233286947e36aee8")
    # Reviewed against a1610be8. Pin the actual imported files at 4d2f2658,
    # including the unchanged SDK control generation and exact Fisher test.
    digest = hashlib.sha256()
    for module in (kt_semg, text_nbest, keys, build, model, runner, sources, ngram, dropin):
        digest.update(Path(module.__file__).read_bytes().replace(b"\r\n", b"\n"))
    if digest.hexdigest() != "c6589fcce6c511bf80b61a56f6c7ced764bc536d83997bb53f182f7015a5a710":
        raise ValueError("unexpected KT or SDK source")
    check = run_path(str(HERE / "recheck.py"))
    if check["recheck_offer_control"] is not dropin.recheck_offer_control:
        raise ValueError("unexpected SDK recheck")
    return check


def inventory(pre, raw, runs):
    # Only these three manifests and the exact registered files. No split discovery.
    manifests = SDK / "pretrained/manifests"
    kt = json.loads(pinned(manifests / "kt-semg-lda.json",
                           "2c9a968cab97e13b40a343622b331724c05d8ae4be34a230a4e5222ddb74e2b0"))
    text = json.loads(pinned(manifests / "t15-m4-13.json",
                             "7c6a955df44582c00bbdbd81e4fe8b8f5c69d5d2a44b7473471a730308295f33"))
    archive = json.loads(pinned(SDK / "benchmark/hub/manifests/kt-semg-dataverse-v1.1.json",
                                "2ec48820f87aeb2724b287109041dac325cf1750fec0c6c8aedbe8803809342d"))
    for row in kt["files"]:
        yield pre / KT / row["name"], row["size"], row["sha256"]
    lm = next(f for f in text["files"] if f["name"] == LM)
    yield pre / "text" / LM, lm["size"], lm["sha256"]
    files = {f["name"]: f for f in archive["files"]}
    for run in runs:
        for suffix in SUFFIXES:
            name = run + suffix
            yield raw / name, files[name]["bytes"], files[name]["sha256"]


def verify(files):
    for path, size, sha in files:
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"missing or wrong file: {path.name}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                raise ValueError(f"checksum mismatch: {path.name}")


def collect(decoder, raw, run):
    """P5-33 kt_data, one run at a time. Keep burst starts for an order check."""
    csv, key_log, ts = (raw / (run + suffix) for suffix in SUFFIXES)
    recording = kt_semg.read_emg_csv(csv)
    events = build.kt_run_events(csv, key_log, ts, recording.n_samples)
    segments = build.kt_segments(events)
    source = sources.ArraySource(recording.emg, kt_semg.SAMPLE_RATE_HZ,
                                 build.kt_markers(events, segments), speed=0, chunk_s=0.5)
    live = runner.LiveDecoder(decoder, None, source)
    stats = live.run()
    times = [events[i].t for a, b in segments for i in range(a, b)]
    if (not segments or stats.stop_reason != "end of source" or stats.frames != len(times)
            or [start for _, start, _ in live.collected] != [events[a].t for a, _ in segments]):
        raise ValueError(f"incomplete or misordered calibration: {run}")
    lengths = [len(build.kt_text(events[a:b])) for a, b in segments]
    features = decoder.features(recording.emg, times)
    pool = decoder.log_proba(decoder.new_scaler().update_transform(features))
    if (pool.shape != (len(times), len(kt_semg.KEY_VOCAB)) or not np.isfinite(pool).all()
            or not np.allclose(np.logaddexp.reduce(pool, axis=1), 0, atol=1e-5)):
        raise ValueError(f"invalid posterior pool: {run}")
    return [nb for nb, _, _ in live.collected], lengths, pool


def calibration(decoder, raw, runs):
    nbests, lengths, pools = [], [], []
    for run in runs:
        rows, sizes, frames = collect(decoder, raw, run)
        nbests.extend(rows)
        lengths.extend(sizes)
        pools.append(frames)
        print(f"Collected {run}", file=sys.stderr, flush=True)
    pool = np.concatenate(pools)

    # The registered callable requests seed 0 only after a successful selection.
    def nulls_for(sizes, seed):
        rng = np.random.default_rng(seed)
        for length in sizes:
            k = max(1, length)
            idx = rng.integers(0, len(pool), size=k)
            yield runner.nbest_of_frames(pool[idx], np.arange(k) * 0.25)

    return nbests, lengths, nulls_for


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="verify all checksums without decoding")
    mode.add_argument("--run", action="store_true", help="verify, then execute the registered procedure")
    args = parser.parse_args(argv)
    if (any(os.getenv(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.getenv(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise ValueError("set CPU masks and thread limits before starting Python")
    root = Path(os.getenv("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    pre = Path(os.getenv("FIDETYPE_PRETRAINED_DIR") or root / "pretrained").expanduser()
    raw = root / "raw/kt-semg"
    target = root / "derived" / HERE.name / "report.json"
    if args.run and (target.exists() or target.resolve().is_relative_to(REPO)):
        raise ValueError("need a new private report outside the repository")
    check = procedure()
    runs = check["gate"]["RUNS"]
    verify(inventory(pre, raw, runs))
    print("Verified code, assets and six calibration runs.", flush=True)
    if args.verify:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    guard = dropin.load(pre / KT / f"{KT}.guard.json", offer_gate=False)
    if guard.config_id != check["gate"]["CONFIG"] or guard.offer_gates:
        raise ValueError("expected the original ungated KT guard")
    decoder = model.load_model(pre / KT / f"{KT}.model.json")
    lm = ngram.CharNgramLM.load(pre / "text" / LM)
    report = check["select_and_recheck"](guard, lm, *calibration(decoder, raw, runs))
    payload = json.dumps(report, indent=2, allow_nan=False)
    with target.open("x", encoding="utf-8") as stream:
        stream.write(payload + "\n")
    print("Saved aggregate report.", "PASS" if report["passed"] else "NEGATIVE")


if __name__ == "__main__":
    main()
