"""P11-31. Fresh streaming arms and a reciprocal score check outside every timed window."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRIOR = HERE.parent / "2026-12-16-confidence-cost"
JOB = REPO / "tools/gpu_queue/windows_job.py"
STATE = "fast-ctc-p11-31"
ARMS = ("stream", "fast")
LIMIT = 3600
TOL = 1e-8
WARM = 20
# Historical entry points at b7373df0, independent of checkout newline convention.
PINS = {
    PRIOR / "launch.py": "a394cd38be3934f7ff64efb4201b8e1604d19258",
    PRIOR / "run.py": "1c80746d558e42c42812a8efb2e2ff5a871a7dca",
    HERE.parent / "2026-11-20-p11-14-emg-lm-confidence/run.py": "79441bdaa9214bcabde7b63e04dd59283da889b1",
    HERE.parent / "2026-11-19-p11-09-emg-trust/run.py": "8669dc449902154867c99c571b78d1cd95f39709",
    HERE.parent / "2026-11-19-p11-11-emg-nonvacuous/run.py": "013fc13486a48887b190d1c571fcfd69703cad66",
    HERE.parent / "2026-11-20-p11-07-emg-beam-lm/run.py": "eb59a29d793969a2d10dc7d64e93498d56ff0319",
    HERE.parent / "2026-11-20-p11-07-emg-beam-lm/lmbeam.py": "f239fcc94fafc9da3266a5a06d3070b4e71edee2",
    HERE.parent / "2026-11-20-p11-12-emg-nosignal-gate/run.py": "bef95fde1ce16c5bc1182e9b877024b2de4a156a",
    REPO / "src/fidetype/lang.py": "c350e8688827162a77614f0382fb4f2055951b72",
    REPO / "src/fidetype/utils/isolation.py": "c070a44ed60ff606149a4eb2d826d090a34bf09c",
    JOB: "bf4b3bbbf867a98e2ae44bc912b73746e9f57699",
}


def module(path):
    spec = importlib.util.spec_from_file_location("p1131_" + path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def frozen():
    for path, pin in PINS.items():
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest() == pin,
              "historical source drift")


frozen()
cost = module(PRIOR / "run.py")
op = module(PRIOR / "launch.py")
op.RUN = HERE / "run_fast.py"  # Only this private module instance constructs and checks child commands.
iso = op.iso
read = op.read
KINDS = ("warm", *cost.KINDS)
SPANS = {"D", "last_push", "callback_inclusive", "callback_beam", "callback_beam_plus_ctc",
         "last_second_push", "earlier_beam", "end_beam", "ctc", "beam_plus_ctc"}


def check_spans(t):
    """Check the complete frozen stream clock layout, including skipped paths."""
    check(type(t) is dict and t.keys() == SPANS | {"chunks"} and type(t["chunks"]) is list,
          "missing or unexpected timing spans")
    chunks = t["chunks"]
    check(all(type(t[k]) in (int, float) and 0 <= t[k] < math.inf for k in SPANS)
          and all(type(x) in (int, float) and 0 < x < math.inf for x in chunks), "invalid timing samples")
    check(0 < t["last_second_push"] <= t["last_push"]
          and 0 < t["callback_inclusive"] <= t["D"] - t["last_push"]
          and (t["earlier_beam"] > 0) == bool(chunks) and t["earlier_beam"] <= sum(chunks)
          and (t["callback_beam"] > 0) == (t["ctc"] > 0)
          and t["callback_beam_plus_ctc"] == t["callback_beam"] + t["ctc"] <= t["callback_inclusive"]
          and t["end_beam"] == t["callback_beam"] + t["last_second_push"]
          and t["beam_plus_ctc"] == t["end_beam"] + t["ctc"], "inconsistent timing spans")


def save(path, record):
    with path.open("x", encoding="utf-8") as f:
        json.dump(record, f, allow_nan=False, indent=2)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def numerical(a, b, n):
    """Return number over tolerance, matching impossible paths and max finite absolute error."""
    check(n > 0 and all(isinstance(v, np.ndarray) and v.shape == (n,) and v.dtype == np.float64
                        for v in (a, b)), "invalid CTC batch")
    finite = np.isfinite(a) & np.isfinite(b)
    impossible = np.isneginf(a) & np.isneginf(b)
    err = np.abs(a[finite] - b[finite])
    bad = int((~(finite | impossible)).sum() + (err > TOL).sum())
    return bad, int(impossible.sum()), float(err.max(initial=0.))


class Audit:
    """Both arms observe the same callback. Only the first score computation is timed."""

    def __init__(self, arm, fast):
        check(arm in ARMS, "unknown arm")
        self.arm, self.fast = arm, fast
        self.window_fn = cost.window
        self.constructor = cost.Confidence
        self.calls = []
        self.trace = {key: hashlib.sha256() for key in ("inputs", *ARMS, "decisions")}
        self.groups = {k: dict(windows=0, sets=0, scores=0, impossible=0, bad=0, max_abs=0.) for k in KINDS}
        self.schedule = iter(["warm"] * WARM + [k for k in cost.KINDS for _ in range(cost.N)])

    def build(self, lf, arm):
        check(arm == self.arm, "arm changed")
        fn = self.constructor(lf, "stream")
        self.reference = fn.exact
        self.timed = self.fast if arm == "fast" else self.reference
        fn.exact = self.capture
        return fn

    def capture(self, x, seqs):
        scores = self.timed(x, seqs, blank=0)
        self.calls.append((x, seqs, scores))
        return scores

    def window(self, x, guard, fn, model):
        kind = next(self.schedule)
        check((model is not None) == (kind in ("real", "warm")), "wrong clock schedule")
        decision, timing = self.window_fn(x, guard, fn, model)
        # The frozen window has closed D and all chunk clocks at this point.
        group = self.groups[kind]
        group["windows"] += 1
        active = fn.analysis is not None and fn.analysis["status"] == "ok"
        check(len(self.calls) == int(active), "missing or duplicate CTC call")
        if kind == "real":
            check_spans(timing)
            check(len(timing["chunks"]) == (len(x) - 1) // 4 and (timing["ctc"] > 0) == active,
                  "wrong timing coverage")
        self.trace["inputs"].update(bytes([KINDS.index(kind), active]))
        flags = [decision[k] for k in ("action", "text", "complete", "n_words_committed", "top1", "gate")]
        self.trace["decisions"].update(json.dumps(flags).encode() + b"\n")
        check(math.isfinite(decision["p_top1"]), "invalid probability")
        if active:
            rows, seqs, measured = self.calls.pop()
            check(len(seqs) == fn.analysis["n_u"] and np.array_equal(rows, fn.input), "wrong score set")
            self.trace["inputs"].update(json.dumps([rows.shape, seqs]).encode() + b"\n")
            self.trace["inputs"].update(rows.tobytes())
            if self.arm == "stream":
                a, b = measured, self.fast(rows, seqs, blank=0)
            else:
                a, b = self.reference(rows, seqs, blank=0), measured
            bad, impossible, error = numerical(a, b, len(seqs))
            self.trace["stream"].update(a.tobytes())
            self.trace["fast"].update(b.tobytes())
            group["sets"] += 1
            group["scores"] += len(seqs)
            group["bad"] += bad
            group["impossible"] += impossible
            group["max_abs"] = max(group["max_abs"], error)
        return decision, timing

    def report(self):
        check(next(self.schedule, None) is None and not self.calls, "incomplete audit")
        return dict(groups=self.groups, trace={k: h.hexdigest() for k, h in self.trace.items()})


def measure(arm, root, fast, method):
    audit = Audit(arm, fast)
    with patch.object(cost, "Confidence", audit.build), patch.object(cost, "window", audit.window):
        cost.measure(arm, root)
    save(root / "audit.json", dict(arm=arm, method=method, **audit.report(),
                                   rows=digest(root / f"{arm}.jsonl"), result=digest(root / f"{arm}.json")))


def evidence(arm, root, method):
    # The historical summarizer infers the component names from the first window.
    # Require the full registered layout independently before recomputing summaries.
    with (root / f"{arm}.jsonl").open(encoding="utf-8") as log:
        for line in log:
            row = json.loads(line)
            if row["kind"] == "real":
                check_spans(row.get("timing"))
            else:
                check("timing" not in row, "unexpected control timing")
    clean = op.clean(arm, root)  # Rebuild all costs and quality from the ordered flags and summary.
    result = read(root / f"{arm}.json")
    rec = read(root / f"{arm}.iso.json")
    check(rec["job_object"] is True and rec["wall_s"] <= LIMIT, "invalid isolated execution")
    audit = read(root / "audit.json")
    check(audit["arm"] == arm and audit["method"] == method and audit["rows"] == digest(root / f"{arm}.jsonl")
          and audit["result"] == digest(root / f"{arm}.json"), "evidence drift")
    groups = audit["groups"]
    check(groups.keys() == set(KINDS) and set(audit["trace"]) == {"inputs", *ARMS, "decisions"}
          and all(len(bytes.fromhex(v)) == 32 for v in audit["trace"].values()), "incomplete trace")
    for kind, g in groups.items():
        check(all(type(g[k]) is int and g[k] >= 0 for k in ("windows", "sets", "scores", "impossible", "bad"))
              and g["windows"] == (WARM if kind == "warm" else cost.N)
              and g["sets"] <= g["windows"] and g["sets"] <= g["scores"] <= 72 * g["sets"]
              and g["bad"] + g["impossible"] <= g["scores"] and 0 <= g["max_abs"] < math.inf
              and (g["bad"] or g["max_abs"] <= TOL), "invalid score evidence")
    ms = result["ms"]
    check(ms.keys() == SPANS | {"chunk"} and all(ms[k]["n"] == cost.N for k in SPANS)
          and groups["real"]["sets"] == ms["ctc"]["active"] > 0
          and ms["D"]["active"] == cost.N and ms["chunk"]["active"] == ms["chunk"]["n"] > 0,
          "missing timing samples")
    result.update(isolation={k: rec[k] for k in ("cpus", "cpu_model", "clean", "foreign_load_pct",
                                                "idle_sibling_load_pct", "machine_load_pct", "wall_s")},
                  attempt=root.name, groups=groups, trace=audit["trace"])
    return clean, result


def compare(baseline, candidate):
    pair = dict(stream=baseline, fast=candidate)
    for name, result in pair.items():
        check(result["arm"] == name and result["isolation"]["clean"] is True, "unclean pair")
    check(all(baseline["isolation"][k] == candidate["isolation"][k] for k in ("cpus", "cpu_model")),
          "different timing environment")
    same_sets = baseline["trace"]["inputs"] == candidate["trace"]["inputs"]
    decisions = baseline["trace"]["decisions"] == candidate["trace"]["decisions"]
    scores = (same_sets and all(baseline["trace"][k] == candidate["trace"][k] for k in ARMS)
              and baseline["groups"] == candidate["groups"]
              and all(g["bad"] == 0 for g in baseline["groups"].values()))
    quality = decisions and all(r["quality"] for r in pair.values())
    delta = {k: candidate["ms"][k]["p95"] - baseline["ms"][k]["p95"] for k in ("D", "chunk", "ctc")}
    margins = {a: {k: r["ms"][k]["p95"] - limit for k, limit in (("D", 50), ("chunk", 40))}
               for a, r in pair.items()}
    cheaper = delta["D"] < 0
    faster_ctc = delta["ctc"] < 0
    budgets = {a: {k: excess <= 0 for k, excess in row.items()} for a, row in margins.items()}
    check(all(pair[k]["budget"] is all(budgets[k].values()) for k in pair), "inconsistent budget")
    verified_speedup = quality and scores and faster_ctc
    return dict(results=pair, paired_sets=same_sets, numerical=scores, decision_agreement=decisions,
                quality=quality, p95_delta_ms=delta, p95_minus_budget_ms=margins, cheaper=cheaper,
                budgets=budgets, faster_ctc=faster_ctc, verified_speedup=verified_speedup,
                success=verified_speedup and cheaper and candidate["budget"])


def identity(kernel):
    """Bind both processes and all retries to the same sources, build and supporting inputs."""
    frozen()
    h = hashlib.sha256(json.dumps([sys.version, np.__version__, sys.executable]).encode())
    paths = [HERE / name for name in ("plan.md", "run_fast.py", "fast_ctc.py", "fast_ctc.c")]
    paths.extend(PINS)
    paths.extend([kernel.DLL, cost.LF / "results/model-L-FL.json", cost.LF / "results/guard-L-FL.json"])
    for package in ("utils", "adapters", "benchmark", "eval", "lm", "pretrained", "streams", "trust"):
        paths.extend(sorted((REPO / "src/fidetype" / package).rglob("*.py")))
    for path in paths:
        h.update(path.relative_to(REPO).as_posix().encode() + b"\0" + digest(path).encode())
    lf = cost.historical()
    # Bind private dependencies by file metadata. Do not copy them or disclose their names.
    der = lf.DER
    p = der / "p11-09"
    files = {lf.OWN / "guard-L-FL.json", lf.OWN / "decisions-L-FL.json", lf.P1112 / "gate.json",
             lf.P1111 / "lexicon.json", lf.P1111 / "eng_tatoeba_6gram_mkn_noE2Q.npz",
             der / "p11-01-emg-decoder/index.json", der / "p11-07/modellat-gpu.json",
             der / "p11-07/modellat-params-u0.npz", p / "prompts.json"}
    for row in read(p / "prompts.json"):
        if row["split"] == "test":
            i, j = row["i"], row["j"]
            files.update([p / "lp" / f"u{i}-s{j}-real.npy", p / "lp" / f"u{i}-s{j}-shuf33.npy",
                          p / "lp" / f"zeros-u{i}.npy",
                          der / "p11-01-emg-decoder/sessions" / (row["session"] + ".feat.npy")])
    for path in sorted(files):
        stat = path.stat()
        h.update(json.dumps([str(path.resolve()), stat.st_size, stat.st_mtime_ns]).encode())
    return h.hexdigest()


def worker(state, arm, root, kernel):
    check(root.parent == state and root.resolve() == root and root.name.startswith(arm + "-")
          and (state / "RUNNING").is_file() and not (state / "STOP").exists(), "supervised attempts only")
    plan = list(iso.plan_classes(iso.physical_cores()).timing)
    owner = iso.TimingLock().owner()
    check(owner and owner["label"] == " ".join(op.command(arm, root))[:200]
          and os.environ.get(iso.CLASS_ENV) == "timing" and iso.get_affinity() == sorted(plan)
          and iso.get_priority() == "above_normal"
          and all(os.environ.get(k) == v for k, v in iso.thread_env(1).items()), "invalid timing process")
    method = read(state / "method.json")["method"]
    check(read(root / "admission.json") == dict(method=method, arm=arm, attempt=root.name)
          and identity(kernel) == method, "wrong attempt")
    (root / "started").touch(exist_ok=False)
    measure(arm, root, kernel.ctc_logliks, method)
    check(identity(kernel) == method, "method changed during replay")


def monitor(proc, state, root, label):
    deadline = time.monotonic() + LIMIT
    while (code := proc.poll()) is None:
        jobs = iso.list_jobs(prune=False)
        check(len(jobs) <= 1 and all(j["class"] == "timing" and j["label"] == label for j in jobs),
              "concurrent job")
        if time.monotonic() >= deadline:
            raise TimeoutError("attempt exceeded wall limit")
        if (state / "STOP").exists() and not (root / "STOP").exists():
            (root / "STOP").touch(exist_ok=False)
        time.sleep(1)
    return code


def execute(state, arm, root):
    child = op.command(arm, root)
    cmd = op.PY + ["-m", "fidetype.utils.isolation", "run", "--class", "timing", "--threads", "1",
                   "--env-json", str(root / f"{arm}.iso.json"), "--", *child]
    # The outer Windows job contains only this attempt. Closing it on timeout
    # terminates the launcher and descendants without touching other jobs.
    job = module(JOB)
    with (root / "attempt.log").open("xb") as log:
        op.available(state)
        with job.launch(cmd, str(REPO), log) as proc:
            code = monitor(proc, state, root, " ".join(child)[:200])
    check(code == 0 and not (root / "STOP").exists(), "stopped or failed")
    op.available(state)


def first_clean(state, arm, seconds, method):
    contaminated = 0
    index = 0
    while True:
        index += 1
        root = state / f"{arm}-{index}"
        op.available(state)
        check(root.resolve() == root, "redirected attempt")
        admission = dict(method=method, arm=arm, attempt=root.name)
        if not root.exists():
            op.inputs()
            op.quiet(state, seconds)
            op.available(state)
            root.mkdir()
            save(root / "admission.json", admission)
            print("starting", root.name, flush=True)
            execute(state, arm, root)
            save(root / "finished.json", {name: digest(root / name) for name in ("audit.json", f"{arm}.iso.json")})
        check(read(root / "admission.json") == admission, "wrong attempt history")
        if (root / "STOP").exists():
            rec = read(root / f"{arm}.iso.json")
            check(rec["exit_code"] == 3 and rec["command"] == op.command(arm, root)
                  and not (root / f"{arm}.json").exists(), "unconfirmed stop")
            continue
        check(read(root / "finished.json") == {name: digest(root / name)
              for name in ("audit.json", f"{arm}.iso.json")}, "incomplete or changed receipt")
        clean, result = evidence(arm, root, method)
        if clean:
            return result
        contaminated += 1
        check(contaminated < 2, "two contaminated attempts")


def supervise(state, seconds, kernel):
    state.mkdir(exist_ok=True)
    active = state / "RUNNING"
    active.touch(exist_ok=False)
    try:
        target = state / "comparison.json"
        check(not target.exists(), "already recorded")
        op.available(state)
        method = identity(kernel)
        receipt = state / "method.json"
        if not receipt.exists():
            save(receipt, dict(method=method, binary=digest(kernel.DLL), tolerance=TOL))
        check(read(receipt) == dict(method=method, binary=digest(kernel.DLL), tolerance=TOL), "method changed")
        pair = [first_clean(state, arm, seconds, method) for arm in ARMS]
        op.available(state)
        check(identity(kernel) == method, "method changed before publication")
        result = compare(*pair)
        save(target, dict(method=method, **result))
        print("recorded clean pair, success", result["success"], flush=True)
    finally:
        active.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("arm", nargs="?", choices=ARMS)
    parser.add_argument("root", nargs="?", type=Path)
    args = parser.parse_args(argv)
    check((args.run and args.arm is None) or (not args.run and args.arm and args.root), "use --run")
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.name == "nt"
          and not os.environ.get("FIDETYPE_ISOLATION_DIR") and op.HOST in iso.cpu_model()
          and len(iso.plan_classes(iso.physical_cores()).timing) == 4, "wrong timing environment")
    check(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
          and all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")),
          "use masked single-thread CPU Python")
    state = Path(tempfile.gettempdir()).resolve() / STATE
    check(state.parent == Path(os.environ["TEMP"]).resolve() and state.resolve() == state
          and not state.is_relative_to(REPO), "private TEMP required")
    kernel = module(HERE / "fast_ctc.py")
    if args.run:
        with op.keep_awake() as held:
            check(held, "keep-awake unavailable")
            supervise(state, 600, kernel)
    else:
        worker(state, args.arm, args.root, kernel)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("incomplete", type(exc).__name__, flush=True)
        sys.exit(2)
