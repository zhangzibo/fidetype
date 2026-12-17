"""P5-29. Approved replay only. No files written. See plan.md."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import ctypes
from functools import lru_cache
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import pickle
import subprocess
import sys
import time

import numpy as np

from fidetype import trust
from fidetype.adapters import b2t25 as B
from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, prefix_outcome
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust import hybrid_commit as H, stream_commit as S
from fidetype.trust.dropin import _split

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent
T12 = EXP / "2026-11-13-confirmatory-t12-v2"
BT = EXP / "2026-11-10-b2t25-trust"
P28 = EXP / "2026-11-19-p5-28-hybrid-prefix"
PIN = "9ad24b811c816ddb728311dc63b10dbc78430ada"
TIMING = dict(patch=32, stride=4, bin_s=0.02)
STEP, MID = 6, 0.99
PINS = {
    "cmudict": "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22",
    "char_lm": "616a201e4c846490f99849aad0eaa98877d19ac05380f2c180f4d25fbcc3c538",
    "word_counts_cache": "a6143894c6b64d13852656774c63f492547ec17e684ac4be8fd5cd2dfa8c393f",
    "wordlm": "ebfba4cf2da1e356cab51e4d80e50d33ba8dc17f061bfdfac72beed3dcabb7cf",
    "reference": "792ee2e4a8c4ed61629999d0ca5966a77c1b6670bf6795c485652615d3ab46cd",
    "logprobs.npz": "db858561bc5cce1d671b8ef75b4cc9b18dec882ed463f341830b98cb801b1cbe",
    "logprobs-meta.json": "f886b97e18c53106c7fdcfa2ed5c554a1a75deb7283ee4dc0fe5d4b1313f2946",
    "texts.json": "ff88efc09803da698bd52dea2288be61a1bd28ec441da40e0e69ffbf161be078",
}


def require(ok):
    if not ok:
        raise ValueError("integrity check")


def budget(admit=False):
    kernel = ctypes.WinDLL("kernel32")
    state = (ctypes.c_uint64 * 8)()
    state[0] = ctypes.sizeof(state)
    counters = (ctypes.c_size_t * 12)()
    require(ctypes.sizeof(ctypes.c_void_p) == 8 and kernel.GlobalMemoryStatusEx(ctypes.byref(state)))
    require(kernel.K32GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)))
    if state[2] < (6 if admit else 2)*2**30 or counters[1] >= 4*2**30 or time.process_time() >= 36000:
        raise MemoryError("resource limit")
    return counters[1]


def module(path):
    spec = importlib.util.spec_from_file_location("replay_" + path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read(p):
    return json.loads(p.read_bytes())


def verify():
    paths = ["src/fidetype", T12, BT, P28, EXP / "2026-11-18-p5-27-streaming-prefix",
             EXP / "2026-11-18-p5-24-prefix-commits", EXP / "2026-11-18-p5-23-learned-confidence"]
    for args in (["diff", "--quiet", PIN, "--", *paths],
                 ["ls-files", "--error-unmatch", "--", HERE/"plan.md", HERE/"run.py", HERE/"test_prefix.py"],
                 ["diff", "--quiet", "HEAD", "--", HERE]):
        subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True)
    require(Path(trust.__file__).resolve().parent == ROOT/"src/fidetype/trust")
    cfg = read(T12/"config.json")
    folder = Path(cfg["derived_dir"])
    bt = module(BT/"run.py")
    files = {k: Path(bt.CONFIG[k]) for k in ("cmudict", "char_lm", "word_counts_cache")}
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home()/"bci-data").expanduser()
    files.update(wordlm=Path(cfg["word_lm"]["cache"]),
                 reference=root/"derived/p5-24/decisions-p5-24-t12-v2-prefix.json")
    for k, digest in PINS.items():
        files.setdefault(k, folder/k)
        with files[k].open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == digest)
    meta = read(files["logprobs-meta.json"])
    dc = cfg["decoder"]
    require(meta["checkpoint_sha256"] == cfg["decoder_checkpoint_sha256"] and meta["config"] == dc)
    require(dc["patch"] == 32 and dc["stride"] == 4 and dc["smooth"].startswith("causal"))
    require(cfg["word_lm"]["beta"] == 2 and cfg["word_decoder_tuned"] ==
            dict(lm_weight=1, edit_penalty=12, word_bonus=3))
    return cfg, files, bt


def trials(folder, test):
    sessions = read(T12/"results/prep.json")["sessions"]
    texts = read(folder/"texts.json")
    require(len(sessions) == len({r["session"] for r in sessions}) == 24)
    roles = {"test"} if test else {"fit_a", "calibration"}
    selected = [r for r in sessions if r["role"] in roles]
    require(len(selected) == (10 if test else 14))
    with np.load(folder/"logprobs.npz", allow_pickle=False) as scores:
        for rec in selected:
            s = rec["session"]
            with np.load(folder/(s+".npz"), allow_pickle=False) as z:
                require(len(texts[s]["pool"]) == rec["n_pool"] == int(z["pool_n"]))
                for i, text in enumerate(texts[s]["pool"]):
                    budget()
                    bins = len(z[f"pool_X{i}"])
                    lp = scores[f"{s}|pool|{i}"].astype(np.float32)
                    ids = z[f"pool_ph{i}"].tolist()
                    require(bins >= 32 and lp.shape == ((bins-32)//4+1, 41))
                    require(np.isfinite(lp).all() and np.allclose(np.exp(lp).sum(1), 1, atol=1e-5))
                    require(all(0 < j < len(B.VOCAB) for j in ids) and text.split())
                    yield lp, text, ids, bins*.02


def make_decoder(cfg, files, bt):
    # Only use the existing pinned assets. Disable the counts writer entirely.
    bt.word_counts = lambda: Counter(read(files["word_counts_cache"]))
    dec = bt.Decoders([], cfg["word_decoder_tuned"])
    wordlm = module(T12/"wordlm.py")

    class Reader(pickle.Unpickler):
        def find_class(self, mod, name):
            return {("wordlm", "WordKN3"): wordlm.WordKN3, ("collections", "Counter"): Counter}[mod, name]

    with files["wordlm"].open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == PINS["wordlm"])
        f.seek(0)
        wm = Reader(f).load()
    char = dec.lm.score_sentence
    dec.wdec.sentence_lm = lambda t: char(t) + 2*wm.score_sentence(t)
    dec.wdec.clear_caches()
    budget()

    @lru_cache(maxsize=128)
    def decode(data):
        lp = np.frombuffer(data, dtype=np.float32).reshape(-1, 41)
        st = NeuralTextStream(log_probs=lp, frame_times=np.arange(len(lp))*.08,
                              vocab=list(B.SYMBOL_VOCAB), blank_id=0, vocab_type="phoneme")
        dec._wcache.clear()
        out = []
        for c in dec.words_fn(st).candidates:
            row = dict(text=c.text, score=float(c.score))
            for k in ("logp_acoustic", "logp_lm"):
                value = float(getattr(c, k))
                if math.isfinite(value) and value <= 0:
                    row[k] = value
            if c.char_confidences:
                row["char_confidences"] = [min(1., max(0., float(v))) for v in c.char_confidences]
            out.append(row)
        return out

    def phoneme_words_decoder(log_probs):
        budget()
        return decode(np.ascontiguousarray(log_probs, dtype=np.float32).tobytes())

    return phoneme_words_decoder


def refit(views, truth):
    # Reconstruct the training-only score if the stream policy failed its controls.
    xs, ys = [], []
    for i in np.random.default_rng(0).permutation(len(views))[:300]:
        for v, x in zip(views[i], S.stream_rows(views[i]), strict=True):
            if len(x):
                xs.append(x)
                ys.append(S.stream_labels(v, truth[i].split()))
    return S.LearnedCommitScore.fit(np.vstack(xs), np.concatenate(ys), l2=1., unit="stream-prefix")


def refusal(exc):
    return dict(status="refused", controls=[c.to_dict() for c in exc.report])


def fit(base, xs, truth, views, controls, out):
    kw = dict(step_frames=STEP, alpha=.05, delta=.1, seed=0, frame_timing=TIMING)
    policies = {}
    try:
        stream = S.calibrate_streaming(base, xs, truth, views=views, control_views=controls, **kw)
    except trust.NullControlError as exc:
        out["stream"] = refusal(exc)
        mid = refit(views, truth)
    else:
        policies["stream"] = stream
        mid = stream.score
    try:
        policies["hybrid"] = H.calibrate_hybrid(base, mid, views, truth, lam_mid=MID,
                                                control_views=controls, **kw)
    except trust.NullControlError as exc:
        out["hybrid"] = refusal(exc)
    reference = H.calibrate_hybrid(base, mid, views, truth, lam_mid=math.inf, **kw)
    end_only = H.HybridPrefixGuard(base, mid, STEP, math.inf, base.commit_score.threshold, frame_timing=TIMING)
    return policies, end_only, reference.sheet["lam_end"]


def validate(row, vs):
    words = row["text"].split() if row["text"] else []
    truth = row["truth"].split()
    wrong = False
    k = 0
    for e in row["events"]:
        v = vs[e["checkpoint"]]
        prev, k = k, e["n_words_committed"]
        require(k > prev and k-prev == e["words_added"] and list(v.words[:k]) == words[:k])
        require(e["at_end"] == v.at_end and e["n_frames"] == v.n_frames)
        wrong |= words[:k] != truth[:k] or (e["complete"] and k != len(truth))
    require(k == len(words) and len(row["events"]) == row["n_commits"])
    if k:
        require(wrong != prefix_outcome(row["text"], row["truth"], row["complete"])["correct"])


def metrics(p, arm, rows, guard, ends, durations):
    if arm == "single":
        sheet = guard.sheet.to_dict()
        guarantee, controls = guarantee_from_sheet(sheet), controls_from_sheet(sheet)
    else:
        sheet = guard.sheet
        guarantee = guard.guarantee()
        controls = dict(passed=all(c["passed"] for c in sheet["controls"]), results=sheet["controls"])
    require({c["name"] for c in sheet["controls"]} == {"uniform", "shuffled"})
    require(all(c["n"] == 300 and c["allowed"] == 15 and c["passed"] for c in sheet["controls"]))
    keys = ("feasible", "threshold", "commit_threshold", "lam_mid", "lam_end", "lam_mid_used",
            "ltt_empirical_risk", "ltt_p_value", "ltt_commit_rate", "n_fit", "n_fit_rows",
            "n_policy", "n_ltt", "n_certify", "ltt_commits", "ltt_wrong_commits", "controls")
    result = dict(calibration={k: sheet[k] for k in keys if k in sheet})
    for label, read_cost in (("primary", True), ("no_read", False)):
        score = p.P527.score(rows, guarantee, controls, durations, read=read_cost)
        result[label] = {k: score[k] for k in ("value", "ci", "status", "n_commits", "n_wrong_commits",
                                               "measured_wrong_commit", "measured_wrong_commit_cp95")}
    c = result["primary"]
    n = c["n_commits"]
    require(n == sum(r["action"] == "commit" for r in rows))
    result["n_trials"] = len(rows)
    result["above_alpha"] = c["measured_wrong_commit"] > .05
    result["clear_violation"] = c["measured_wrong_commit_cp95"][0] > .05
    result["wrong_given_commit"] = c["n_wrong_commits"]/n if n else None
    result["events"] = sum(r.get("n_commits", int(r["action"] == "commit")) for r in rows)
    result["conflicts"] = sum(r.get("n_conflicts", 0) for r in rows)
    result["mid_trials"] = sum(any(not e["at_end"] for e in r.get("events", [])) for r in rows)
    result["end_trials"] = n if arm == "single" else sum(
        any(e["at_end"] for e in r["events"]) for r in rows)
    result["latency"] = p.P527.latency(rows, ends, durations)
    result["latency"]["first_right_word"] = p.first_word_latency(rows, ends, durations)
    return result


def contrast(p, rows, arms, durations, first, second):
    if first not in rows or second not in rows:
        return dict(verdict="unavailable")
    if any(arms[k]["primary"]["value"] is None for k in (first, second)):
        return dict(verdict="not certified")
    out = {}
    for name, cost in (("primary", True), ("no_read", False)):
        pair = p.P527.paired(rows[second], rows[first], durations, read=cost)
        for arm, key in ((first, "b"), (second, "a")):
            require(abs(arms[arm][name]["value"] - pair[key]) < 1e-8)
        out[name] = pair
    c = out["primary"]
    ok = all(arms[k]["primary"]["status"] == "certified" and
             arms[k]["primary"]["measured_wrong_commit"] <= .05 for k in (first, second))
    diff, hw = c["diff"], c["diff_half_width"]
    out["verdict"] = ("failed safety or certification" if not ok else first if diff > hw else
                      second if diff < -hw else "unclear")
    if (first, second) == ("hybrid", "single"):
        out["non_inferior"] = ok and c["diff_ci95"][0] > -.25
    x, y = (arms[k]["latency"]["right_committed_words"] for k in (first, second))
    out["earlier"] = x["median"] < y["median"] if x and y else None
    return out


def replay(p, folder, files, decode, progress):
    prev = p.P527
    prev.TIMING = TIMING
    require(_split(480) == (120, 180, 180))
    cal = list(trials(folder, False))
    require(len(cal) == 480)
    xs = [x for x, *_ in cal]
    truth = [t for _, t, *_ in cal]
    phones = [B.phonemes_to_symbols([B.VOCAB[j] for j in ids]) for _, _, ids, _ in cal]
    try:
        base = trust.calibrate(xs, truth, alpha=.05, delta=.1, seed=0, frame_period=.08,
                               vocab=list(B.SYMBOL_VOCAB), blank=0, input_scale="log_probs",
                               decode_fn=decode, stream_texts=phones, decoder_name="p5-24-t12-v2",
                               modality="intracortical", name="p5-24-t12-v2-prefix",
                               confidence="learned", commit_unit="prefix", audit_text=False)
    except trust.NullControlError as exc:
        return dict(single=refusal(exc), stream="blocked", hybrid="blocked")
    require((base.sheet.n_fit, base.sheet.n_policy, base.sheet.n_ltt) == (120, 180, 180))
    arms = {}
    counts = Counter()

    def views(x, scale, stage):
        budget()
        vs = S.stream_views(base, x, STEP, scale)
        counts[stage] += len(vs)
        counts[stage+"_items"] += 1
        if counts[stage+"_items"] % 10 == 0:
            progress(stage, counts[stage+"_items"])
        return vs

    train = [views(x, None, "calibration") for x in xs]
    controls = [(name, views(x, scale, name)) for name, x, scale in S.null_control_inputs(base, xs, 300, (0, 527))]
    require(Counter(k for k, _ in controls) == {"uniform": 300, "shuffled": 300})
    budget()
    guards, ref, threshold = fit(base, xs, truth, train, controls, arms)
    del train, controls, cal, xs
    progress("frozen", 0)
    rows = {k: [] for k in ["single", *guards]}
    durations, ends = [], []
    same_end = 0
    for i, (x, text, ids, seconds) in enumerate(trials(folder, True)):
        y = prev.norm(text)
        vs = views(x, None, "test")
        r = base._decide_quiet(x)
        rows["single"].append(dict(action=r.action, text=r.text, truth=y, complete=r.complete,
                                   n_words_committed=r.n_words_committed))
        one = prev.decide_with(ref, vs, str(i), y)
        same_end += int((r.action == "commit") == (one["action"] == "commit")
                        and prev.norm(r.text) == prev.norm(one["text"])
                        and (r.action != "commit" or r.complete == one["complete"]))
        for arm, g in guards.items():
            row = prev.decide_with(g, vs, str(i), y)
            validate(row, vs)
            rows[arm].append(row)
        durations.append(seconds)
        ends.append(prev.word_ends(x, ids, len(y.split())))
    require(len(durations) == 400)
    historical = read(files["reference"])
    require(len(historical) == 400)
    matched = 0
    for i, (old, new) in enumerate(zip(historical, rows["single"], strict=True)):
        require(old["i"] == i and old["truth"] == new["truth"])
        matched += int(old["action"] == new["action"] and prev.norm(old["text"]) == prev.norm(new["text"]))
    for arm, guard in dict(single=base, **guards).items():
        budget()
        arms[arm] = metrics(p, arm, rows[arm], guard, ends, durations)
    pairs = {a+"-"+b: contrast(p, rows, arms, durations, a, b)
             for a, b in (("hybrid", "single"), ("stream", "single"), ("hybrid", "stream"))}
    return dict(arms=arms, contrasts=pairs, checkpoints=counts, seconds=sum(durations),
                aligned=sum(e is not None for e in ends), historical_matches=matched,
                end_only_matches=same_end, end_only_ltt=threshold,
                single_threshold=base.sheet.to_dict()["commit_threshold"])


def main():
    require(sys.argv[1:] == ["--reviewed"] and sys.flags.isolated and sys.dont_write_bytecode and __debug__)
    require(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            and all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    start = time.monotonic()
    budget(True)
    console = sys.stderr

    def progress(label, n):
        print(label, n, round(time.process_time()), budget(), file=console, flush=True)

    with redirect_stdout(None), redirect_stderr(None):
        cfg, files, bt = verify()
        p = module(P28/"run.py")
        progress("loading", 0)
        decoder = make_decoder(cfg, files, bt)
        progress("base", 0)
        result = replay(p, Path(cfg["derived_dir"]), files, decoder, progress)
        result.update(peak_bytes=budget(), cpu_seconds=time.process_time(), wall_seconds=time.monotonic()-start)
        output = json.dumps(result, allow_nan=False, indent=2)
    print(output)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"Incomplete ({type(exc).__name__}). No study output.") from None
