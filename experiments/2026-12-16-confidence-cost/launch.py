"""Offline P11-15 supervisor. See operator.md. No work without --run."""
import argparse
import json
import math
import os
import runpy
import subprocess
import sys
import tempfile
import time
from itertools import count
from pathlib import Path

from fidetype.utils import isolation as iso
from fidetype.utils.power import keep_awake

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUN = HERE / "run.py"
cost = runpy.run_path(str(RUN))
check, read = cost["check"], cost["read"]
PY = [sys.executable, "-I", "-B"]
HOST = "9800X3D"


def inputs():
    """Check private metadata only. In particular, refuse short slices before timing."""
    import numpy as np
    from fidetype.trust.dropin import load

    lf = cost["historical"]()
    r = lf.p1111()
    p = r.p1109()
    _, rows = r.split_rows(r.prompts())
    saved = read(lf.OWN / "decisions-L-FL.json")
    n = cost["N"]
    fields = {"action", "text", "complete", "n_words_committed", "top1", "gate"}
    check(len(rows) == n and len({x["i"] for x in rows}) == 8
          and p.split_digest(rows) == "889054516bbeb637"
          and saved["units"] == [x["unit"] for x in rows]
          and all(len(saved[k]) == n and all(fields <= d.keys() and math.isfinite(d["p_top1"]) for d in saved[k])
                  for k in cost["KINDS"]), "invalid reference decisions")
    model = lf.Learned.from_dict(read(lf.OUT / "model-L-FL.json"))
    guard = load(lf.OWN / "guard-L-FL.json", decode_fn=lambda x: check(False, "unexpected decode"))
    sheet = guard.sheet.to_dict()
    check(model.digest() == "c71fc7ed44fa" and guard.config_id == cost["CONFIG"]
          and sheet == read(lf.OUT / "guard-L-FL.json")["sheet"] and sheet["feasible"]
          and len(sheet["controls"]) >= 3 and all(c["passed"] for c in sheet["controls"]),
          "invalid model or guard")
    gate = read(lf.P1112 / "gate.json")
    old = read(lf.OUT / "results.json")["gate"]
    check(all(gate[k] == old[k] for k in ("k_min", "r_min", "r_max")), "gate changed")
    for path in (lf.P1111 / "lexicon.json", lf.P1111 / "eng_tatoeba_6gram_mkn_noE2Q.npz",
                 p.P1101 / "index.json", lf.DER / "p11-07/modellat-gpu.json",
                 lf.DER / "p11-07/modellat-params-u0.npz"):
        check(path.is_file() and path.stat().st_size, "missing dependency")
    shapes = {}
    for row in rows:
        i, j = row["i"], row["j"]
        lp = p.OWN / "lp"
        lo, end = row["lo"], row["end"]
        check(0 <= lo < end, "empty slice")
        for path, tail in ((lp / f"u{i}-s{j}-real.npy", (98,)), (lp / f"u{i}-s{j}-shuf33.npy", (33,)),
                           (lp / f"zeros-u{i}.npy", ()),
                           (p.P1101 / "sessions" / (row["session"] + ".feat.npy"), (32, 12))):
            if path not in shapes:
                shapes[path] = np.load(path, mmap_mode="r", allow_pickle=False).shape
            shape = shapes[path]
            check((shape[1:] == tail and shape[0] >= end) if tail else shape == (98,), "short input")


def available(state):
    check(not (state / "STOP").exists(), "STOP")
    check(not iso.list_jobs(prune=False) and not iso.TimingLock().owner_path.exists(), "conflicting job")


def quiet(state, seconds):
    deadline = time.monotonic() + seconds
    n = os.cpu_count()
    check(n, "unknown CPU count")
    while time.monotonic() + 20 <= deadline:
        available(state)
        before = iso.cpu_times()
        check(before and len(before) == n, "unknown initial load")
        time.sleep(20)
        after = iso.cpu_times()
        check(after and len(after) == n and all(b[1] > a[1] and 0 <= b[0] - a[0] <= b[1] - a[1] + 1e-6
              for a, b in zip(before, after)), "unknown final load")
        load = iso.load_pct(before, after, range(n))
        check(load is not None and 0 <= load <= 100, "unknown load")
        print(time.strftime("%Y-%m-%dT%H:%M:%S"), "20s load %", load, flush=True)
        available(state)
        if load < 25 and time.monotonic() <= deadline:
            return
        if time.monotonic() + 60 > deadline:
            break
        time.sleep(40)
    raise TimeoutError("never quiet")


def command(arm, root):
    return PY + [str(RUN), arm, str(root)]


def execute(state, arm, root):
    child = command(arm, root)
    label = " ".join(child)[:200]
    cmd = PY + ["-m", "fidetype.utils.isolation", "run", "--class", "timing", "--threads", "1",
                "--env-json", str(root / f"{arm}.iso.json"), "--", *child]
    with (root / f"{arm}.log").open("xb") as log:
        available(state)
        proc = subprocess.Popen(cmd, cwd=REPO, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                jobs = iso.list_jobs(prune=False)
                if (state / "STOP").exists() or len(jobs) > 1 or any(j.get("label") != label for j in jobs):
                    (root / "STOP").touch(exist_ok=True)
                    break
                time.sleep(1)
        except BaseException:
            (root / "STOP").touch(exist_ok=True)
            proc.wait()
            raise
        check(proc.wait() == 0 and not (root / "STOP").exists(), "arm interrupted or failed")
    available(state)


def clean(arm, root):
    """Validate the evidence. Only isolation determines whether to repeat the arm."""
    rec = read(root / f"{arm}.iso.json")
    check(rec["command"] == command(arm, root) and rec["exit_code"] == 0
          and rec["class"] == "timing" and rec["timing_lock_held"] and rec["affinity_set"]
          and rec["priority_set"] and rec["priority"] == "above_normal" and 0 < rec["wall_s"] < math.inf
          and rec["cpus"] == list(iso.plan_classes(iso.physical_cores()).timing)
          and len(rec["cpus"]) == 4 and rec["cpu_model"] == iso.cpu_model(), "invalid isolation")
    result = read(root / f"{arm}.json")
    check(result["arm"] == arm and all(isinstance(result[k], bool) for k in
          ("quality", "budget", "calibration_controls")), "invalid arm summary")
    counts = result["commits"]
    check(all(type(counts[k]) is int and 0 <= counts[k] <= cost["N"] for k in cost["KINDS"])
          and type(result["wrong"]) is int and 0 <= result["wrong"] <= counts["real"], "invalid counts")
    score = dict(n_commits=counts["real"], n_wrong_commits=result["wrong"],
                 wrong_commit_rate=result["wrong"] / cost["N"],
                 control_shuffled_commits=counts["shuffled"], control_zeros_commits=counts["zeros"],
                 safe_v01={k: result[k] for k in ("value", "ci", "status")})
    rebuilt = cost["summarize"](root / f"{arm}.jsonl", score, result["calibration_controls"])
    check(result == dict(arm=arm, **rebuilt), "inconsistent evidence")
    foreign, sibling = rec["foreign_load_pct"], rec["idle_sibling_load_pct"]
    check(all(type(v) in (int, float) and 0 <= v <= 100 for v in
              (foreign, sibling, rec["machine_load_pct"])), "unknown load")
    ok = foreign < iso.CLEAN_FOREIGN_LOAD_PCT and sibling < 20
    reasons = rec["clean_reasons"]
    check(rec["clean"] is ok and isinstance(reasons, list) and bool(reasons) != ok and
          all(r.startswith(("other load on the class CPUs ", "SMT siblings of timing cores busy "))
              for r in reasons), "invalid clean flag")
    return ok


def first_clean(state, arm, seconds):
    contaminated = 0
    for index in count(1):
        marker = state / f"{arm}-{index}"
        root = state.with_name(state.name + "-" + marker.name)
        available(state)
        if not marker.exists():
            check(not root.exists(), "untracked history")
            inputs()
            quiet(state, seconds)
            available(state)
            marker.touch(exist_ok=False)
            root.mkdir()
            print("starting", marker.name, flush=True)
            execute(state, arm, root)
        elif (root / "STOP").exists():
            # An operator can resume a confirmed boundary stop in a fresh directory.
            rec = read(root / f"{arm}.iso.json")
            check(rec["exit_code"] == 3 and rec["command"] == command(arm, root)
                  and not (root / f"{arm}.json").exists(), "unresolved stop")
            continue
        check(root.resolve() == root and not (root / "STOP").exists(), "invalid attempt directory")
        if clean(arm, root):
            return root
        contaminated += 1
        check(contaminated < 2, "two contaminated attempts")


def supervise(state, seconds):
    state.mkdir(exist_ok=True)
    active = state / "RUNNING"
    active.touch(exist_ok=False)
    try:
        out = state / "comparison.json"
        check(not out.exists(), "comparison already recorded")
        end = first_clean(state, "end", seconds)
        stream = first_clean(state, "stream", seconds)
        available(state)
        result = cost["compare"](end, stream)
        with out.open("x", encoding="utf8") as f:
            json.dump(result, f, allow_nan=False, indent=2)
        print("comparison recorded, success", result["success"], flush=True)
    finally:
        active.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--wait-minutes", type=int, default=10)
    args = parser.parse_args()
    check(1 <= args.wait_minutes <= 480, "wait limit must be 1 to 480 minutes")
    check(sys.flags.isolated and sys.dont_write_bytecode and all(os.environ.get(k) == "-1" for k in
          ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and all(os.environ.get(k) == "1" for k in
          ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")), "use masked CPU Python -I -B")
    check(not os.environ.get("FIDETYPE_ISOLATION_DIR") and HOST in iso.cpu_model()
          and len(iso.plan_classes(iso.physical_cores()).timing) == 4, "wrong timing environment")
    state = Path(tempfile.gettempdir()).resolve() / "confidence-p11-15"
    check(state.parent == Path(os.environ["TEMP"]).resolve() and not state.is_relative_to(REPO)
          and state.resolve() == state, "use private TEMP")
    with keep_awake() as held:
        check(held, "keep-awake unavailable")
        supervise(state, args.wait_minutes * 60)


if __name__ == "__main__":
    main()
