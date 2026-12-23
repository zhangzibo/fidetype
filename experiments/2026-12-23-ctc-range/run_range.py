"""Prospective P11-31 second comparison. No previous measurement or receipt is loaded."""
import argparse
from copy import copy
import hashlib
import importlib.util
from itertools import tee
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREV = HERE.parent / "2026-12-23-fast-ctc"
STATE = "ctc-range-p11-31"
SCORER = HERE / "range_ctc.py"
HARNESS = PREV / "run_fast.py"
PIN = "8588d344d2119ae69c201a49d3918ac417b77f48"


def harness():
    raw = HARNESS.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest() != PIN:
        raise ValueError("changed comparison harness")
    spec = importlib.util.spec_from_file_location("range_supervisor", HARNESS)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    base.PINS.update({
        HARNESS: PIN,
        PREV / "plan.md": "fd0898b6e28d831d138eacd46eda648da33442b9",
        PREV / "fast_ctc.py": "628fafec7fefdd373cdb3b0c0902151ae67831e0",
        PREV / "fast_ctc.c": "dc2f8f1fdfbb9e5f364c58ef2ecc4b7b0677d129",
        ROOT / "src/fidetype/lm/beam.py": "85bff4af24eca390bcdfb69a61cf6a2efa2fb1c6",
    })
    base.frozen()
    base.op.RUN = HERE / "run_range.py"
    base.STATE = STATE
    return base


f = harness()
check = f.check
cost = f.cost
base_identity, base_compare, base_evidence = f.identity, f.compare, f.evidence


def frame_beam(vocab):
    from fidetype.lm.beam import IncrementalPrefixBeam

    return IncrementalPrefixBeam(vocab, 0, lm=None, beam=64, n_best=64, prune_topk=None,
                                 align=False, search="vector", frame_only=True, confidence="frame")


def opposite(beam):
    # finalize() only populates _final and the marginal alignment memo on this
    # no-LM path. Share the exact streamed vector state, never its cached output.
    other = copy(beam)
    other._final = None
    other._pairs = {}
    other.frame_only = not beam.frame_only
    other.confidence = "frame" if other.frame_only else "fused"
    return other


def encode(pairs):
    check(0 < len(pairs) <= 64 and all(type(text) is str and type(ac) is float
          and (math.isfinite(ac) or ac == -math.inf) for text, ac in pairs), "invalid beam pairs")
    return json.dumps([(text, ac.hex()) for text, ac in pairs], separators=(",", ":")).encode()


class Audit(f.Audit):
    def __init__(self, arm, fast):
        super().__init__(arm, fast)
        self.schedule, self.kinds = tee(self.schedule)
        self.finish = cost.finish
        self.pending = []
        self.digests = {key: hashlib.sha256() for key in ("full", "frame")}
        self.beams = {k: dict(calls=0, pairs=0, mismatches=0) for k in f.KINDS}

    def capture_finish(self, beam):
        pairs = self.finish(beam)
        self.pending.append((beam, pairs))
        return pairs

    def window(self, x, guard, fn, model):
        result = super().window(x, guard, fn, model)
        # Both clocks and the independent CTC check have finished.
        kind = next(self.kinds)
        active = fn.analysis is not None and fn.analysis["status"] == "ok"
        check(len(self.pending) == int(active), "missing or duplicate beam finalization")
        for h in self.digests.values():
            h.update(bytes([f.KINDS.index(kind), active]))
        if active:
            beam, measured = self.pending.pop()
            frame = self.arm == "fast"
            check(beam is fn.second and beam.frame_only is frame and beam.lm is None
                  and beam.confidence == ("frame" if frame else "fused"), "unexpected beam")
            shadow = self.finish(opposite(beam))
            full, short = (shadow, measured) if frame else (measured, shadow)
            a, b = encode(full), encode(short)
            self.digests["full"].update(a + b"\n")
            self.digests["frame"].update(b + b"\n")
            record = self.beams[kind]
            record["calls"] += 1
            record["pairs"] += len(full)
            record["mismatches"] += a != b
        return result

    def report(self):
        report = super().report()
        check(not self.pending and next(self.kinds, None) is None, "incomplete beam audit")
        report["beam"] = dict(groups=self.beams, **{k: h.hexdigest() for k, h in self.digests.items()})
        return report


def measure(arm, root, fast, method):
    audit = Audit(arm, fast)
    make = frame_beam if arm == "fast" else cost.second_beam
    with (patch.object(cost, "second_beam", make), patch.object(cost, "finish", audit.capture_finish),
          patch.object(cost, "Confidence", audit.build), patch.object(cost, "window", audit.window)):
        cost.measure(arm, root)
    f.save(root / "audit.json", dict(arm=arm, method=method, **audit.report(),
           rows=f.digest(root / f"{arm}.jsonl"), result=f.digest(root / f"{arm}.json")))


def check_beam(beam, groups):
    check(beam.keys() == {"groups", "frame", "full"} and beam["groups"].keys() == set(f.KINDS)
          and all(type(beam[k]) is str and len(beam[k]) == 64 and len(bytes.fromhex(beam[k])) == 32
                  for k in ("full", "frame")), "missing beam traces")
    for kind, rec in beam["groups"].items():
        check(rec.keys() == {"calls", "pairs", "mismatches"} and all(type(n) is int for n in rec.values())
              and rec["calls"] == groups[kind]["sets"] and rec["calls"] <= rec["pairs"] <= 64 * rec["calls"]
              and 0 <= rec["mismatches"] <= rec["calls"], "incomplete beam evidence")
    return beam["frame"] == beam["full"] and not any(r["mismatches"] for r in beam["groups"].values())


def evidence(arm, root, method):
    clean, result = base_evidence(arm, root, method)
    ci = result.get("ci")
    check(type(ci) is list and len(ci) == 2 and all(type(x) in (int, float) and math.isfinite(x) for x in ci)
          and ci[0] <= ci[1], "invalid bootstrap interval")
    result["beam"] = f.read(root / "audit.json")["beam"]
    check_beam(result["beam"], result["groups"])
    return clean, result


def history(state):
    """Check both arms before admitting either. Never fill a hole in past attempts."""
    counts = {}
    entries = list(state.iterdir())
    for arm in f.ARMS:
        roots = [p for p in entries if p.name.lower().startswith(arm + "-")]
        counts[arm] = len(roots)
        check({p.name for p in roots} == {f"{arm}-{i+1}" for i in range(len(roots))}
              and all(p.is_dir() and p.resolve() == p for p in roots), "invalid or gapped attempt history")
    return counts


def confirm_stop(arm, root):
    # The worker marks entry after checking the timing process and admission.
    # The frozen loop opens its row log before checking STOP, even during warm-up.
    check(all((root / name).is_file() for name in ("STOP", "started", f"{arm}.jsonl"))
          and not any((root / name).exists() for name in (f"{arm}.json", "audit.json", "finished.json")),
          "unconfirmed worker stop")
    rec = f.read(root / f"{arm}.iso.json")
    cpus = list(f.iso.plan_classes(f.iso.physical_cores()).timing)
    check(type(rec.get("exit_code")) is int and rec["exit_code"] == 3
          and rec.get("command") == f.op.command(arm, root) and rec.get("class") == "timing"
          and rec.get("priority") == "above_normal" and rec.get("cpu_model") == f.iso.cpu_model()
          and len(cpus) == 4 and rec.get("cpus") == cpus
          and all(rec.get(k) is True for k in ("job_object", "affinity_set", "priority_set", "timing_lock_held"))
          and type(rec.get("wall_s")) in (int, float) and 0 < rec["wall_s"] <= f.LIMIT,
          "invalid stop isolation")
    check(all(type(rec.get(k)) in (int, float) and 0 <= rec[k] <= 100
              for k in ("foreign_load_pct", "idle_sibling_load_pct", "machine_load_pct")), "unknown stop load")
    foreign, sibling = rec["foreign_load_pct"], rec["idle_sibling_load_pct"]
    reasons = []
    if foreign >= f.iso.CLEAN_FOREIGN_LOAD_PCT:
        reasons.append(f"other load on the class CPUs {foreign}% >= {f.iso.CLEAN_FOREIGN_LOAD_PCT}%")
    if sibling >= 20:
        reasons.append(f"SMT siblings of timing cores busy {sibling}%")
    check(rec.get("clean") is (not reasons) and rec.get("clean_reasons") == reasons, "invalid stop load record")


def first_clean(state, arm, seconds, method):
    counts = history(state)
    contaminated = index = 0
    while True:
        f.op.available(state)
        index += 1
        root = state / f"{arm}-{index}"
        admission = dict(method=method, arm=arm, attempt=root.name)
        files = ("audit.json", f"{arm}.iso.json")
        if index > counts[arm]:
            check(arm != "stream" or not counts["fast"], "candidate precedes a clean reference")
            f.op.inputs()
            f.op.quiet(state, seconds)
            f.op.available(state)
            check(history(state) == counts and root.resolve() == root, "attempt history changed")
            root.mkdir()
            counts[arm] += 1
            f.save(root / "admission.json", admission)
            print("starting", root.name, flush=True)
            f.execute(state, arm, root)
            f.save(root / "finished.json", {name: f.digest(root / name) for name in files})
        check(f.read(root / "admission.json") == admission, "wrong attempt history")
        if (root / "STOP").exists():
            confirm_stop(arm, root)
            continue
        check(f.read(root / "finished.json") == {name: f.digest(root / name) for name in files},
              "incomplete or changed receipt")
        clean, result = evidence(arm, root, method)
        if clean:
            check(index == counts[arm] and history(state) == counts, "unexpected attempt after clean result")
            return result
        contaminated += 1
        check(contaminated < 2, "two contaminated attempts")


def compare(stream, fast):
    result = base_compare(stream, fast)
    valid = [check_beam(r["beam"], r["groups"]) for r in (stream, fast)]
    result["beam_agreement"] = all(valid) and stream["beam"] == fast["beam"]
    result["verified_speedup"] &= result["beam_agreement"]
    result["success"] &= result["beam_agreement"]
    result["p95_delta_ms"]["callback_beam"] = (fast["ms"]["callback_beam"]["p95"]
                                                 - stream["ms"]["callback_beam"]["p95"])
    result["scorer"] = SCORER.stem
    return result


def identity(kernel):
    # The prior function binds DLL bytes, historical code, SDK and input metadata.
    h = hashlib.sha256(base_identity(kernel).encode())
    for path in (HERE / "plan.md", HERE / "run_range.py", SCORER, SCORER.with_suffix(".c"),
                 cost.LF / "results/results.json"):
        h.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + f.digest(path).encode())
    return h.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("arm", nargs="?", choices=f.ARMS)
    parser.add_argument("root", nargs="?", type=Path)
    args = parser.parse_args(argv)
    check((args.run and args.arm is None) or (not args.run and args.arm and args.root), "use --run")
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.name == "nt"
          and not os.environ.get("FIDETYPE_ISOLATION_DIR") and f.op.HOST in f.iso.cpu_model()
          and len(f.iso.plan_classes(f.iso.physical_cores()).timing) == 4, "wrong timing environment")
    check(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
          and all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")),
          "use masked single-thread CPU Python")
    state = Path(tempfile.gettempdir()).resolve() / STATE
    check(state.parent == Path(os.environ["TEMP"]).resolve() and state.resolve() == state
          and not state.is_relative_to(ROOT), "private TEMP required")
    kernel = f.module(SCORER)
    # Install the stage-specific checks in this private supervisor instance only.
    with (patch.object(f, "measure", measure), patch.object(f, "identity", identity),
          patch.object(f, "first_clean", first_clean), patch.object(f, "compare", compare)):
        if args.run:
            with f.op.keep_awake() as held:
                check(held, "keep-awake unavailable")
                f.supervise(state, 600, kernel)
        else:
            f.worker(state, args.arm, args.root, kernel)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("incomplete", type(exc).__name__, flush=True)
        sys.exit(2)
