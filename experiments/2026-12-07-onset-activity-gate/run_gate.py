"""Run the reviewed forearm onset study. All outputs stay under the supplied data root."""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from activity_gate import PeakFeatures, PeakRun, segment_errors, select, train
from fidetype.adapters import kt_semg as kt
from fidetype.benchmark import tracks
from fidetype.live.build import kt_markers, kt_run_events, kt_segments, kt_text
from fidetype.live.model import load_model
from fidetype.live.onset import load_onset, match_onsets
from fidetype.live.runner import LiveDecoder
from fidetype.live.sources import Chunk
from fidetype.live.synthetic import SEGMENT_END
from fidetype.utils.atomic import replace_retry
from fidetype.utils.isolation import TimingLock

FIT = (1, 2, 3, 4, 8, 10)
SELECT = (5, 6, 7)
TEST = (24, 25, 26, 27, 28, 29)
SPLIT_DIGEST = "dfe0acb7444ff4094314a5c50de3a07d43db43d0db92da1d229e50793e869fa4"
ORIGINAL = HERE.parent / "2026-11-17-p4-10-onset" / "run.py"


def reviewed_revision():
    repo = HERE.parents[1]

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()

    paths = [HERE / name for name in ("plan.md", "activity_gate.py", "run_gate.py")]
    for path in paths:
        rel = path.relative_to(repo).as_posix()
        if git("rev-parse", "HEAD:" + rel) != git("hash-object", "--", rel):
            raise ValueError("commit the reviewed plan and runner before execution")
    return git("rev-parse", "HEAD")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, data):
    tmp = path.with_suffix(".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        replace_retry(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def load_manifest():
    manifest = json.loads(tracks.split_path("kt-semg").read_bytes())
    if tracks.entries_digest(manifest["entries"]) != SPLIT_DIGEST:
        raise ValueError("wrong split manifest")
    return {e["h"]: e for e in manifest["entries"]}


def paths(raw, number):
    return [raw / f"run{number}{suffix}" for suffix in (".csv", "_keys.txt", "_ts.txt")]


def verify_run(files, number, manifest):
    csv, keys, ts = files
    rid = f"run{number}"
    run = manifest[tracks.id_hash("kt-semg", rid)]
    payload = f"{csv.stat().st_size}|{sha(keys)[:16]}"
    group = kt.read_start_time(ts).strftime("%Y-%m-%d")
    if (run["u"] != "run" or run["s"] != ("test" if number in TEST else "train")
            or run["fp"] != tracks.fingerprint("kt-semg", rid, payload)
            or run["g"] != tracks.group_hash("kt-semg", group)):
        raise ValueError(f"{rid} differs from the registered split")


def peak_memory():
    if os.name != "nt":
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak if sys.platform == "darwin" else peak * 1024
    class Counters(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("faults", ctypes.c_uint32),
                    ("peak", ctypes.c_size_t), ("other", ctypes.c_size_t * 7)]
    counters = Counters()
    counters.size = ctypes.sizeof(counters)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(counters), counters.size):
        raise OSError("process working set unavailable")
    return counters.peak


class BudgetExceeded(RuntimeError):
    """A registered resource cap has ended this study."""


def budget(start, previous=0.0):
    if previous + time.time() - start >= 4 * 3600 or peak_memory() >= 2 * 1024**3:
        raise BudgetExceeded("study resource cap reached")


def historical_reader():
    spec = importlib.util.spec_from_file_location("registered_onset_replay", ORIGINAL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.iter_csv


def fit_run(files, onset, reader, check):
    extractor = PeakFeatures(load_onset(onset, kt.SAMPLE_RATE_HZ, kt.N_CHANNELS))
    peaks, features, n = [], [], 0
    for x, t in reader(files[0]):
        check()
        times, feat = extractor.process(x, t)
        peaks.append(times)
        features.append(feat)
        n += len(x)
    events = kt_run_events(*files, n)
    return PeakRun(np.array([e.t for e in events]), np.concatenate(peaks), np.concatenate(features))


def counts(truth, detections):
    m = match_onsets(truth, detections, 0.05)
    return {k: m[k] for k in ("tp", "fp", "fn")}


def rates(c, seconds):
    tp, fp, fn = (c[k] for k in ("tp", "fp", "fn"))
    true, predicted = tp + fn, tp + fp
    return dict(c, true=true, detected=predicted, precision=tp / predicted if predicted else None,
                recall=tp / true if true else None, f1=2 * tp / (true + predicted) if true + predicted else None,
                fp_per_min=60 * fp / seconds)


class MeasuredDetector:
    def __init__(self, onset, gate):
        self.extractor = PeakFeatures(load_onset(onset, kt.SAMPLE_RATE_HZ, kt.N_CHANNELS))
        self.gate = gate
        self.base, self.kept = [], []

    def process(self, samples, times):
        peaks, feat = self.extractor.process(samples, times)
        kept = peaks[feat @ self.gate["w"] + self.gate["b"] >= self.gate["threshold"]].tolist()
        self.base.extend(peaks)
        self.kept.extend(kept)
        return kept


def align_output(decoder, ends, refs):
    hypotheses = [None] * len(refs)
    tail = 0
    for index, (nb, _, t_end) in enumerate(decoder.collected):
        match = np.flatnonzero(np.abs(ends - t_end) <= 1e-6)
        if (not len(match) and index == len(decoder.collected) - 1 and abs(t_end - decoder.t_now) <= 1e-6
                and (not len(ends) or t_end > ends[-1])):
            tail += 1
            continue
        if len(match) != 1 or hypotheses[match[0]] is not None:
            raise ValueError("reference end does not uniquely identify an output")
        hypotheses[match[0]] = nb[0]["text"] if nb else ""
    return dict(segment_errors(refs, hypotheses), eof_outside_roster=tail)


def evaluate(files, number, onset, model, gate, reader, manifest, check):
    csv = files[0]
    # Count recording samples without retaining them; the key clock uses the recording duration.
    with csv.open("rb") as f:
        n = -1
        last = b""
        for block in iter(lambda: f.read(1 << 20), b""):
            check()
            n += block.count(b"\n")
            last = block[-1:]
        n += int(bool(last) and last != b"\n")
    events = kt_run_events(*files, n)
    segments = kt_segments(events)
    markers = sorted(kt_markers(events, segments))
    refs = [kt_text(events[a:b]) for a, b in segments]
    ends = np.array([t for t, m in markers if m == SEGMENT_END])
    rid = f"run{number}"
    roster = {e["h"]: e["fp"] for e in manifest.values()
              if e["u"] == "segment" and e["s"] == "test" and e["g"] == tracks.group_hash("kt-semg", rid)}
    actual = {}
    for j, (a, b) in enumerate(segments):
        key = f"{rid}#{j}"
        codes = " ".join(kt.key_code(e.char) or "?" for e in events[a:b])
        actual[tracks.id_hash("kt-semg", key)] = tracks.fingerprint("kt-semg", key, codes)
    if actual != roster or len(ends) != len(refs):
        raise ValueError("reference segment roster differs from the split")
    source = SimpleNamespace(info={"channels": kt.N_CHANNELS, "sample_rate": kt.SAMPLE_RATE_HZ})
    detector = MeasuredDetector(onset, gate)
    oracle = LiveDecoder(model, None, source, timing="markers")
    detect = LiveDecoder(model, None, source, timing="detect", detector=detector)
    pos = seen = 0
    for x, t in reader(csv):
        check()
        seen += len(t)
        first = pos
        while pos < len(markers) and markers[pos][0] < t[-1] + 1 / kt.SAMPLE_RATE_HZ:
            pos += 1
        block = markers[first:pos]
        oracle.feed(Chunk(x, t, block))
        detect.feed(Chunk(x, t, [m for m in block if m[1] == SEGMENT_END]))
    if n != seen or pos != len(markers):
        raise ValueError("incomplete replay or unconsumed markers")
    for decoder in (oracle, detect):
        decoder._due_frames()
        decoder._due_segments(final=True)
    truth = [event.t for event in events]
    seconds = n / kt.SAMPLE_RATE_HZ
    return dict(seconds=seconds, baseline=rates(counts(truth, detector.base), seconds),
                gated=rates(counts(truth, detector.kept), seconds),
                oracle_cer=align_output(oracle, ends, refs), detected_cer=align_output(detect, ends, refs))


def summarize(rows):
    out = {"runs": rows}
    for arm in ("baseline", "gated"):
        totals = {k: sum(r[arm][k] for r in rows.values()) for k in ("tp", "fp", "fn")}
        out[arm] = rates(totals, sum(r["seconds"] for r in rows.values()))
    for arm in ("oracle_cer", "detected_cer"):
        measures = [r[arm] for r in rows.values()]
        s = {k: sum(m[k] for m in measures) for k in ("segments", "empty", "edits", "chars", "eof_outside_roster")}
        s["mean_cer"] = sum(m["segments"] * m["mean_cer"] for m in measures) / s["segments"]
        s["corpus_cer"] = s["edits"] / s["chars"] if s["chars"] else None
        out[arm] = s
    out["passes_onset_criterion"] = out["gated"]["f1"] >= .70 and all(
        (r["gated"]["precision"] or 0) >= .30 for r in rows.values())
    return out


def inventory(raw):
    metadata = {}
    for number in (*FIT, *SELECT, *TEST):
        stats = [path.stat() for path in paths(raw, number)]
        metadata[str(number)] = [[st.st_size, st.st_mtime_ns] for st in stats]
    return metadata


def execute(args):
    revision = reviewed_revision()
    root = args.data_root.resolve(strict=True)
    raw = root / "raw/kt-semg"
    onset = root / "derived/p4-10-onset/d-lin.onset.json"
    card = root / "derived/p14-04-live/kt/kt-semg-lda.model.json"
    work = root / "derived/p4-12-onset-activity"
    if work.resolve() != work or work.is_relative_to(HERE.parents[1]):
        raise ValueError("use a private derived directory outside the checkout")
    model = load_model(card)
    manifest = load_manifest()
    reader = historical_reader()
    # The recorded run fingerprint binds the key file and CSV size. This inventory
    # also detects changed recording/timestamp files between phases without reading them early.
    inputs = inventory(raw)
    src = HERE.parents[1] / "src/fidetype"
    dependencies = {name: sha(src / name) for name in (
        "live/onset.py", "live/runner.py", "live/model.py", "live/build.py",
        "live/sources.py", "demo/live/keys.py", "adapters/kt_semg.py", "eval/metrics.py",
    )}
    bindings = dict(plan=sha(HERE / "plan.md"), runner=sha(Path(__file__)),
                    gate_code=sha(HERE / "activity_gate.py"), replay=sha(ORIGINAL),
                    manifest=SPLIT_DIGEST, detector=sha(onset), model_card=sha(card),
                    weights=model.weights_sha256, run_files=inputs, source_files=dependencies)
    work.mkdir(exist_ok=True)
    lock = TimingLock(directory=work)
    lock.acquire(label="onset evaluation")
    try:
        path = work / "gate.json"
        if args.stage == "test":
            if sha(path) != args.gate_sha256:
                raise ValueError("gate digest differs from the supplied freeze")
            gate = json.loads(path.read_bytes())
            if gate["bindings"] != bindings:
                raise ValueError("input or code bindings changed after gate freeze")
        state_path = work / (args.stage + "-state.json")
        if state_path.exists():
            state = json.loads(state_path.read_bytes())
            if state["bindings"] != bindings or state["gate"] != args.gate_sha256:
                raise ValueError("existing checkpoint belongs to different inputs")
        else:
            state = dict(bindings=bindings, start=time.time(), gate=args.gate_sha256, results={})
            write(state_path, state)
        previous = gate["fit_seconds"] if args.stage == "test" else 0.0
        if state.get("terminal"):
            raise BudgetExceeded("study stopped at a resource cap")
        pending = state.get("in_progress")
        if pending is not None and not (args.stage == "fit" and pending == "selection" and path.exists()):
            raise RuntimeError("registered development or held-out replay was interrupted; cannot repeat it")

        def check():
            try:
                budget(state["start"], previous)
            except BudgetExceeded:
                state["terminal"] = "resource cap"
                write(state_path, state)
                raise

        if args.stage == "fit":
            if not path.exists():
                def collect(ids):
                    runs = []
                    for number in ids:
                        files = paths(raw, number)
                        check()
                        verify_run(files, number, manifest)
                        cache = work / f"fit-features-{number}.npz"
                        if not cache.exists():
                            r = fit_run(files, onset, reader, check)
                            temp = cache.with_suffix(".tmp.npz")
                            np.savez(temp, truth=r.truth, peaks=r.peaks, features=r.features)
                            temp.replace(cache)
                        with np.load(cache, allow_pickle=False) as z:
                            runs.append(PeakRun(z["truth"], z["peaks"], z["features"]))
                    return runs
                if "fitted" not in state:
                    runs = collect(FIT)
                    check()
                    state["in_progress"] = "lda"
                    write(state_path, state)
                    w, b, thresholds = train(runs)
                    del runs
                    state["fitted"] = dict(w=w.tolist(), b=float(b), thresholds=thresholds.tolist())
                    del state["in_progress"]
                    write(state_path, state)
                fitted = state["fitted"]
                w, b, thresholds = np.asarray(fitted["w"]), fitted["b"], fitted["thresholds"]
                selection_runs = collect(SELECT)
                check()
                state["in_progress"] = "selection"
                write(state_path, state)
                cutoff = select(selection_runs, w, b, thresholds)
                check()
                if inventory(raw) != inputs:
                    raise ValueError("inputs changed during fitting")
                write(path, dict(bindings=bindings, revision=revision, w=w.tolist(), b=float(b),
                                 threshold=cutoff, fit_seconds=time.time() - state["start"]))
                del state["in_progress"]
                write(state_path, state)
            elif json.loads(path.read_bytes())["bindings"] != bindings:
                raise ValueError("existing fitted gate has different bindings")
            return {"gate_sha256": sha(path)}
        for number in TEST:
            key = str(number)
            if key in state["results"]:
                continue
            check()
            files = paths(raw, number)
            state["in_progress"] = number
            write(state_path, state)
            verify_run(files, number, manifest)
            state["results"][key] = evaluate(files, number, onset, model, gate, reader, manifest, check)
            check()
            if inventory(raw) != inputs:
                raise ValueError("inputs changed during replay")
            del state["in_progress"]
            write(state_path, state)
        result = summarize(state["results"])
        result.update(gate_sha256=args.gate_sha256, revision=revision)
        write(work / "results.json", result)
        return result
    finally:
        lock.release()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit", "test"))
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--execute-reviewed-study", required=True, action="store_true")
    parser.add_argument("--gate-sha256", help="digest printed by fit, required for test")
    args = parser.parse_args(argv)
    if (args.stage == "test") != bool(args.gate_sha256):
        parser.error("supply --gate-sha256 only for the test stage")
    if any(os.environ.get(k) != v for k, v in {
        "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1", "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    }.items()):
        parser.error("set HIP and CUDA device masks to -1 and OMP, OpenBLAS and MKL thread counts to 1")
    try:
        result = execute(args)
    except subprocess.CalledProcessError:
        parser.exit(2, "The reviewed plan and runner must be committed before execution.\n")
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        # A parser error can include input text. Expose only its class on the CLI.
        raise SystemExit(f"Onset study stopped ({type(error).__name__}). Check the private inputs and phase receipt.") from None
