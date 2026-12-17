"""P11-15. Run one arm per isolated CPU process. See plan.md."""
import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter as clock
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
LF = HERE.parent / "2026-11-20-p11-14-emg-lm-confidence"
N = 1221
KINDS = ("real", "shuffled", "zeros")
CONFIG = "tcfg-2351fc8f1e60b9e7"


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def historical():
    spec = importlib.util.spec_from_file_location("confidence14", LF / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def second_beam(vocab):
    from fidetype.lm.beam import IncrementalPrefixBeam

    return IncrementalPrefixBeam(vocab, 0, lm=None, beam=64, n_best=64, prune_topk=None,
                                 align=False, search="vector")


def finish(beam):
    return [(h.text, float(h.logp_acoustic)) for h in beam.finalize()]


class Ready:
    """Analyser asks for a fresh FL beam and pushes once. Supply the streamed state."""

    def __init__(self, beam):
        self.nbest = beam.nbest

    def push(self, x):
        pass  # Equality of the callback and streamed inputs is checked after D.


class Confidence:
    def __init__(self, lf, arm):
        self.lf, self.arm = lf, arm
        self.p, self.r = lf.p1107(), lf.p1111()
        self.make = self.p.make_dec
        self.exact = lf.ctc_logliks
        # No unpickling, writing or reuse of any per-window results.
        with patch.object(self.r.DEC, "load_cache", lambda: None):
            self.an = lf.Analyser()
        self.an.get = self.fresh
        model = lf.Learned.from_dict(read(LF / "results/model-L-FL.json"))
        check(model.digest() == "c71fc7ed44fa", "learned confidence changed")
        self.decode = lf.GuardFn(self.an, "L-FL", model)

    @contextmanager
    def installed(self):
        # Preserve the original merge, gate branches, feature math and learned score.
        with (patch.object(self.p, "make_dec", lambda vocab, cfg: Ready(self.fl)),
              patch.object(self.r.DEC, "beam", self.competitors),
              patch.object(self.lf, "ctc_logliks", self.rescore)):
            yield

    def start(self):
        self.fl = self.make(self.an.KV, self.lf.DECODERS["FL"])
        self.second = second_beam(self.an.KV) if self.arm == "stream" else None
        self.beam_s = self.exact_s = self.push_s = self.callback_s = 0.
        self.input = self.analysis = None

    def push(self, rows):
        self.fl.push(rows)
        if self.second is not None:
            start = clock()
            self.second.push(rows)
            self.push_s += clock() - start

    def competitors(self, x):
        start = clock()
        result = self.r.beam_nbest(x) if self.second is None else finish(self.second)
        self.beam_s = clock() - start
        return result

    def rescore(self, x, seqs):
        start = clock()
        result = self.exact(x, seqs)
        self.exact_s = clock() - start
        return result

    def fresh(self, x, dec):
        self.analysis = self.an.analyse(x, dec)
        return self.analysis

    def __call__(self, x):
        start = clock()
        check(self.input is None, "unexpected repeated decode")
        self.input = x
        result = self.decode(x)
        self.callback_s = clock() - start
        return result


class CostModel:
    """P3-12 cost stand-in. Do not import its launcher, which clears GPU masks."""

    def __init__(self, der):
        import fidetype.pretrained._crt as crt

        self.crt = crt
        folder = der / "p11-07"
        cfg = read(folder / "modellat-gpu.json")["model_cfg"]
        with np.load(folder / "modellat-params-u0.npz", allow_pickle=False) as z:
            self.params = dict(z)
        self.kw = dict(ring_k=cfg["ring_k"], kernel=cfg["kernel"], dilations=tuple(cfg["dilations"]))
        self.block = np.random.default_rng(0).standard_normal((crt.WIN + 3 * crt.HOP, crt.N_CH)).astype("f4")
        self.folder = der / "p11-01-emg-decoder/sessions"
        self.features = {}

    def start(self, row, n):
        key = row["session"]
        if key not in self.features:
            self.features[key] = np.load(self.folder / f"{key}.feat.npy", mmap_mode="r", allow_pickle=False)
        fx = np.asarray(self.features[key][row["lo"]:row["lo"] + n], np.float32)
        if len(fx) < n:
            fx = np.concatenate([fx, np.repeat(fx[-1:], n - len(fx), axis=0)])
        check(len(fx) == n, "incomplete feature input")
        self.fx = fx
        self.model = self.crt.CRTStream(self.params, **self.kw)

    def push(self, a):
        self.crt.frames_from_block(self.block)
        self.model.push(self.fx[a:a + 4])


def window(x, guard, fn, cost):
    check(len(x) > 0, "empty input")
    session = guard.session()
    fn.start()
    seen, chunks = [], []
    last = ((len(x) - 1) // 4) * 4
    for a in range(0, last + 1, 4):
        before = fn.push_s
        start = clock()
        if cost is not None:
            cost.push(a)
        rows = session.push(x[a:a + 4])
        seen.append(rows)
        fn.push(rows)
        pushed = clock()
        if a == last:
            result = session.end()
            done = clock()
            break
        chunks.append(pushed - start)
    check(np.array_equal(fn.input, np.concatenate(seen)), "guard and beams saw different rows")
    guard.audit_log.clear()
    info = fn.analysis
    top = info["top"] if info and info["status"] == "ok" else ""
    decision = dict(action=result.action, text=result.text, complete=result.complete,
                    n_words_committed=result.n_words_committed, p_top1=float(result.p_top1),
                    top1=top, gate=info is not None, s=done - start)
    # Only finalize (stream) or the batch search (end) and CTC are nested
    # in the callback. The final incremental push is inside last_push instead.
    last_second = fn.push_s - before
    end_beam = fn.beam_s + last_second
    check(fn.callback_s >= fn.beam_s + fn.exact_s, "invalid callback clock")
    timing = dict(D=done - start, last_push=pushed - start, callback_inclusive=fn.callback_s,
                  callback_beam=fn.beam_s, callback_beam_plus_ctc=fn.beam_s + fn.exact_s,
                  last_second_push=last_second, earlier_beam=before, end_beam=end_beam, ctc=fn.exact_s,
                  beam_plus_ctc=end_beam + fn.exact_s, chunks=chunks)
    return decision, timing


def agrees(d, old):
    keys = ("action", "text", "complete", "n_words_committed", "top1", "gate")
    return all(d[k] == old[k] for k in keys) and abs(d["p_top1"] - old["p_top1"]) <= 1e-3


def stats(seconds):
    ms = np.array(seconds) * 1000
    check(len(ms) and np.isfinite(ms).all() and (ms >= 0).all(), "invalid clock")
    return dict(n=len(ms), active=int((ms > 0).sum()), p50=float(np.median(ms)),
                p95=float(np.percentile(ms, 95, method="linear")), maximum=float(ms.max()))


def summarize(path, score, controls_ok):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    check([(row["kind"], row["index"]) for row in rows] ==
          [(kind, i) for kind in KINDS for i in range(N)], "incomplete or reordered evidence")
    counts = {k: sum(row["commit"] for row in rows if row["kind"] == k) for k in KINDS}
    check(counts == dict(real=score["n_commits"], shuffled=score["control_shuffled_commits"],
                         zeros=score["control_zeros_commits"]), "saved counts disagree")
    times = [row["timing"] for row in rows[:N]]
    costs = {k: stats([t[k] for t in times]) for k in times[0] if k != "chunks"}
    costs["chunk"] = stats([c for t in times for c in t["chunks"]])
    safe = score["safe_v01"]
    mismatches = sum(not row["match"] for row in rows)
    value = safe["value"]
    quality = (not mismatches and controls_ok and counts["shuffled"] == counts["zeros"] == 0
               and counts["real"] == 285 and score["n_wrong_commits"] == 52
               and score["wrong_commit_rate"] <= .05 and safe["status"] == "certified"
               and value is not None and 4.486023165888807 <= value <= 9.630032216474465
               and round(value, 2) == 6.80)
    return dict(ms=costs, commits=counts, wrong=score["n_wrong_commits"], mismatches=mismatches,
                calibration_controls=controls_ok, value=value, ci=safe["ci"], status=safe["status"],
                quality=quality, budget=costs["D"]["p95"] <= 50 and costs["chunk"]["p95"] <= 40)

def measure(arm, root):
    from fidetype.trust.dropin import load
    from fidetype.utils.power import keep_awake

    check(os.environ.get("FIDETYPE_ISOLATION_CLASS") == "timing" and
          len(os.environ.get("FIDETYPE_ISOLATION_CPUS", "").split(",")) == 4, "use timing isolation")
    lf = historical()
    fn = Confidence(lf, arm)
    r = fn.r
    p9 = r.p1109()
    _, ev = r.split_rows(r.prompts())
    saved = read(lf.OWN / "decisions-L-FL.json")
    check(len(ev) == N and len({row["i"] for row in ev}) == 8 and
          p9.split_digest(ev) == "889054516bbeb637" and saved["units"] == [row["unit"] for row in ev]
          and all(len(saved[k]) == N for k in KINDS), "evaluation split changed")
    guard = load(lf.OWN / "guard-L-FL.json", decode_fn=fn)
    check(guard.config_id == CONFIG, "wrong guard")
    sheet = guard.sheet.to_dict()
    check(sheet["feasible"], "guard infeasible")
    cost = CostModel(lf.DER)
    windows = p9.Windows()
    # Avoid even mkdir(exist_ok=True) in the historical reader.
    path = root / f"{arm}.jsonl"
    decisions = {k: [] for k in KINDS}
    with (keep_awake() as held, fn.installed(), patch.object(p9, "own", p9.OWN.joinpath),
          path.open("x", encoding="utf8") as log):
        check(held, "keep-awake unavailable")
        for kind in KINDS:
            real = kind == "real"
            for j in range(-20 if real else 0, N):
                if (root / "STOP").exists():
                    raise SystemExit(3)
                i = j if j >= 0 else j + 20
                x = np.asarray(windows.get(ev[i], kind), np.float64)
                if real:
                    cost.start(ev[i], len(x))
                d, timing = window(x, guard, fn, cost if real else None)
                if j < 0:
                    continue
                decisions[kind].append(d)
                rec = dict(kind=kind, index=i, commit=d["action"] == "commit",
                           match=agrees(d, saved[kind][i]), gate=d["gate"])
                if real:
                    rec["timing"] = timing
                print(json.dumps(rec, allow_nan=False), file=log, flush=True)
                if i % 100 == 0:
                    print(arm, kind, i + 1, flush=True)
    score = r.score_arm("S", decisions, ev, sheet)
    controls = sheet["controls"]
    result = summarize(path, score, len(controls) >= 3 and all(c["passed"] for c in controls))
    with (root / f"{arm}.json").open("x", encoding="utf8") as out:
        json.dump(dict(arm=arm, **result), out, allow_nan=False)


def compare(end_root, stream_root):
    results = {}
    for arm, root in (("end", end_root), ("stream", stream_root)):
        iso = read(root / f"{arm}.iso.json")
        check(iso["class"] == "timing" and iso["clean"] and iso["timing_lock_held"]
              and iso["affinity_set"] and iso["priority_set"] and iso["priority"] == "above_normal"
              and len(iso["cpus"]) == 4 and iso["exit_code"] == 0
              and iso["command"][-2] == arm and Path(iso["command"][-1]).resolve() == root,
              "incomplete or unclean timing")
        result = read(root / f"{arm}.json")
        check(result["arm"] == arm and result["ms"]["D"]["n"] == N, "wrong arm or size")
        result["isolation"] = {k: iso[k] for k in ("cpus", "cpu_model", "clean", "foreign_load_pct",
                                                  "idle_sibling_load_pct", "wall_s")}
        results[arm] = result
    a, b = results["end"], results["stream"]
    cheaper = b["ms"]["D"]["p95"] < a["ms"]["D"]["p95"]
    return dict(results=results, cheaper=cheaper, success=cheaper and b["budget"] and a["quality"] and b["quality"])


def scratch(path):
    p = Path(path).resolve()
    check(p.is_dir() and p.parent == Path(tempfile.gettempdir()).resolve() and p.name.startswith("confidence-")
          and not p.is_relative_to(HERE.parents[1]), "use a fresh confidence directory under TEMP")
    return p


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("end", "stream", "compare"))
    parser.add_argument("root", type=scratch)
    parser.add_argument("stream_root", nargs="?", type=scratch)
    args = parser.parse_args()
    check(sys.flags.isolated and sys.dont_write_bytecode and
          all(os.environ.get(k) == v for k, v in [("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"),
                                                 ("OMP_NUM_THREADS", "1")]), "use masked CPU Python -I -B")
    if args.stage == "compare":
        check(args.stream_root is not None, "pass both attempt roots")
        print(json.dumps(compare(args.root, args.stream_root), allow_nan=False, indent=2))
    else:
        check(args.stream_root is None and all(os.environ.get(k) == "1" for k in
              ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")), "one isolated thread and one root required")
        measure(args.stage, args.root)


if __name__ == "__main__":
    main()
