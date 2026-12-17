"""Read-only comparison of the two input routes on P11-21 X2 windows."""
from __future__ import annotations

from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
TOL = 1e-9


class MemoReader(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) not in {("numpy", "dtype"), ("numpy._core.multiarray", "scalar"),
                                  ("numpy.core.multiarray", "scalar")}:
            raise ValueError("unexpected memo type")
        return super().find_class(module, name)


def memo(path):
    with path.open("rb") as stream:
        return MemoReader(stream).load()


def load_analyser(derived):
    path = ROOT / "experiments/2026-11-21-p11-16-emg-prefix-confidence/run.py"
    spec = importlib.util.spec_from_file_location("p1116run", path)
    p = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = p
    spec.loader.exec_module(p)
    m = p.m14()
    r = m.p1111()
    # Avoid own() helpers that create directories even on reads. Start
    # A16 empty, loading only the existing no-LM competitor cache.
    p.own = lambda *_: ROOT / "experiments/2026-12-16-p11-27-memo/absent.pkl"
    r.DEC.load_cache = lambda: r.DEC.cache.update(memo(derived / "p11-11/nbest.pkl"))
    an = p.make_analyser()
    if an.memo:
        raise ValueError("expected empty analysis memo")
    return m, r, an


def guard_input(vocab):
    from fidetype.adapters.ctc_logits import vocab_from_list
    from fidetype.trust.dropin import TrustGuard, _Codec
    from fidetype.trust.frozen import FrozenTrustConfig

    seen = []
    codec = _Codec("logits", {"modality": "emg", "name": "probe", "version": "1"},
                   vocab_from_list(vocab, 0), 0.01, "log_probs")
    guard = TrustGuard(FrozenTrustConfig(commit_gate={"min_chars": 1}), codec,
                       decode_fn=lambda x: seen.append(x) or [], audit_text=False)

    def capture(x):
        seen.clear()
        result = guard.decide(x)
        if not seen and len(x) > guard._layer.streaming.max_frames and result.action == "withhold":
            return None
        if len(seen) != 1:
            raise ValueError("expected one decode callback")
        return seen.pop()

    return capture


def windows(derived, vocab):
    from fidetype.adapters import emg2qwerty as adapter

    root = derived / "p11-20"
    rows = json.loads((root / "prompts-ab.json").read_bytes())
    mm = {}
    for row in rows:
        i, session = row["i"], row["j"]
        if type(i) is not int or session not in ("a", "b"):
            raise ValueError("unexpected source")
        key = i, session
        if key not in mm:
            mm[key] = np.load(root / "lp" / f"u{i}-{session}-real.npy", mmap_mode="r", allow_pickle=False)
        yield adapter.merge_to_key_ctc(mm[key][row["lo"]:row["end"]], vocab)


def native(a):
    if a is None:
        return None, ()
    if a["status"] != "ok":
        return a["status"], ()
    return a["status"], tuple(a["native"])


def refs(derived, stage, keys):
    workers = []
    for worker in range({20: 4, 21: 2, 23: 2}[stage]):
        data = memo(derived / f"p11-{stage}/feat-w{worker}.pkl")
        workers.append({k: native(data[k]) for k in keys.intersection(data)})
        del data
    return workers


def decode(m, r, vocab, x):
    # P11-14 Analyser.analyse up to native, before no-LM competitors and signals.
    x = np.asarray(x, np.float64)
    if not m.p1112().gate_pass(x):
        return None, ()
    decoder = m.p1107().make_dec(vocab, m.DECODERS["FL"])
    decoder.push(x)
    merged = {}
    for hyp in decoder.nbest(None, eos=True):
        text = r.resolve("".join(vocab[q] for q in hyp.tokens))
        merged[text] = float(np.logaddexp(merged.get(text, -np.inf), hyp.score))
    ranked = sorted(merged.items(), key=lambda item: (-item[1], item[0]))[:m.NBEST_OUT]
    if not ranked or r.oov_gate(ranked[0][0]):
        return "oov", ()
    return "ok", tuple((t, s) for t, s in ranked if t)


def difference(a, b):
    """All corresponding ranks, signed as b minus a. Never align unrelated texts."""
    if a[0] != b[0] or [t for t, _ in a[1]] != [t for t, _ in b[1]]:
        raise ValueError("status or ordered text mismatch")
    delta = np.array([float(y) - float(x) for (_, x), (_, y) in zip(a[1], b[1])])
    if not np.isfinite(delta).all():
        raise ValueError("invalid score")
    return delta


def compare(stats, observed, predicted):
    if observed.shape != predicted.shape:
        raise ValueError("rank mismatch")
    residual = np.abs(observed - predicted)
    stats["windows"] += 1
    stats["ranks"] += observed.size
    stats["changed_windows"] += int(np.any(np.abs(observed) > TOL))
    stats["changed_ranks"] += int(np.sum(np.abs(observed) > TOL))
    stats["max_delta"] = max(stats["max_delta"], float(np.abs(observed).max(initial=0)))
    stats["residual_windows"] += int(np.any(residual > TOL))
    stats["residual_ranks"] += int(np.sum(residual > TOL))
    stats["nonzero_residuals"] += int(np.count_nonzero(residual))
    stats["max_residual"] = max(stats["max_residual"], float(residual.max(initial=0)))


def first_writers(derived):
    """First P11-20 M draw per active worker, before TrustGuard calibration."""
    import hashlib

    rows = json.loads((derived / "p11-20/prompts-ab.json").read_bytes())
    session_a = [i for i, row in enumerate(rows) if row["j"] == "a"]
    output = {}
    for worker, draw in ((1, 1), (3, 2)):
        record = json.loads((derived / f"p11-20/draw-M{draw:02}.json").read_bytes())
        seed = int(hashlib.sha256(f"p11-20|emg|m|{draw}".encode()).hexdigest()[:8], 16)
        order = np.random.default_rng(seed).permutation(len(session_a))
        info = record["draw_info"]
        digest = hashlib.sha256(json.dumps(order.tolist()).encode()).hexdigest()[:16]
        if (record["status"] != "guard" or seed != record["seed"] or digest != info["sha_desired"]
                or sum(info["split"]) != len(order)):
            raise ValueError("unexpected first draw")
        fit, policy, _ = info["split"]
        output[worker] = {session_a[j] for j in order[:fit + policy]}
    return output


def prediction(delta, shared, tuned, *, raw_key):
    """A shared key retains its first writer. Distinct keys keep both routes."""
    direct = tuned if shared else raw_key
    return np.zeros_like(delta) if direct else delta


def run(derived):
    from collections import defaultdict
    from fidetype.adapters.ctc_logits import to_log_probs

    m, r, an = load_analyser(derived)
    capture = guard_input(an.KV)
    vocab = m.p1107().vocab98()

    def key(x):
        return r.window_key(x) + "|FL"

    keys = [key(x) for x in windows(derived, vocab)]
    if len(set(keys)) != len(keys) or len(keys) != 2442:
        raise ValueError("unexpected X2 cohort")
    direct = refs(derived, 21, set(keys))
    if direct[0] != direct[1] or len(direct[0]) != len(keys):
        raise ValueError("incomplete or conflicting X2 references")
    guarded = [key(to_log_probs(x, "log_probs").astype(np.float32)) for x in windows(derived, vocab)]
    all_keys = set(keys + guarded)
    if len(set(guarded)) != len(keys) or len(all_keys) != 2 * len(keys) - sum(k == g for k, g in zip(keys, guarded)):
        raise ValueError("cross-window key collision")
    first = first_writers(derived)
    workers = {stage: refs(derived, stage, all_keys) for stage in (20, 23)}
    # P11-23 loads the four P11-20 workers in ascending order. Keep
    # separate copies as well as the effective last-writer references.
    merged = {stage: {k: v for w in ws for k, v in w.items()} for stage, ws in workers.items()}
    if workers[20][0] or workers[20][2]:
        raise ValueError("unexpected session keys outside M workers")
    if any(not set(guarded) <= w.keys() for w in (workers[20][1], workers[20][3], *workers[23])):
        raise ValueError("missing guard keys")
    stats = defaultdict(Counter)
    counts = Counter()
    for i, (x, k, g) in enumerate(zip(windows(derived, vocab), keys, guarded, strict=True)):
        if i % 200 == 0:
            print("windows checked", i, file=sys.stderr, flush=True)
        y = capture(x)
        stream = to_log_probs(x, "log_probs").astype(np.float32)
        if y is None:
            # No callback on streaming overflow. Check the two no-signal
            # outcomes separately, without crediting a decoder invocation.
            if m.p1112().gate_pass(x) or m.p1112().gate_pass(stream):
                raise ValueError("overflow with usable evidence")
            counts["overflow"] += 1
            y = stream
        if not np.array_equal(y, stream) or key(y) != g:
            raise ValueError("guard transform differs")
        shared = k == g
        counts["shared_key"] += int(shared)
        counts["changed_input"] += int(not np.array_equal(x, y))
        # Use the original X2 analyser on every collision. For distinct keys,
        # only the native prefix is needed, with no competitor or signal fit.
        def fresh(z):
            if shared:
                return native(an.analyse(np.asarray(z, np.float64), "FL"))
            return decode(m, r, an.KV, z)

        a, b = fresh(x), fresh(y)
        original = direct[0][k]
        predicted = difference(a, b)
        zero = np.zeros_like(predicted)
        compare(stats["direct"], difference(original, a), zero)
        observed = difference(original, merged[23][k])
        # Worker 3 is last in the P11-23 import loop.
        expected = prediction(predicted, shared, i in first[3], raw_key=True)
        compare(stats["X2"], observed, expected)
        if shared:
            compare(stats["shared"], observed, expected)
            compare(stats["ignoring_first_writer"], observed, predicted)
            counts["direct_first_scored"] += int(i in first[3] and bool(a[1]))
            counts["empty_shared"] += int(not a[1])
        else:
            compare(stats["distinct"], observed, zero)
        for stage, ws in workers.items():
            compare(stats[f"{stage}_guard"], difference(original, merged[stage][g]),
                    prediction(predicted, shared, i in first[3], raw_key=False))
            for j, w in enumerate(ws):
                if not w:
                    continue
                tuned = i in first[j if stage == 20 else 3]
                if k in w:
                    compare(stats[f"{stage}_w{j}_rawkey"], difference(original, w[k]),
                            prediction(predicted, shared, tuned, raw_key=True))
                if g in w:
                    compare(stats[f"{stage}_w{j}_guard"], difference(original, w[g]),
                            prediction(predicted, shared, tuned, raw_key=False))
        counts["worker_disagreement"] += int(workers[20][1][g] != workers[20][3][g])
        counts["inherited"] += int(merged[20][g] == merged[23][g])
    return {"counts": dict(counts), "comparisons": dict(stats)}


def readonly(event, args):
    if event in {"os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.system", "os.truncate",
                 "subprocess.Popen", "socket.connect"}:
        raise PermissionError("read-only analysis")
    if event == "open":
        name, _, flags = args
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            raise PermissionError("read-only analysis")
        if isinstance(name, (str, bytes)) and "raw" in Path(os.fsdecode(name)).parts:
            raise PermissionError("raw input disabled")


if __name__ == "__main__":
    if not sys.flags.isolated or not sys.dont_write_bytecode or any(
        os.environ.get(k) != v for k, v in (("OMP_NUM_THREADS", "1"), ("CUDA_VISIBLE_DEVICES", "-1"),
                                             ("HIP_VISIBLE_DEVICES", "-1"))
    ):
        raise SystemExit("require isolated -I -B CPU settings")
    sys.addaudithook(readonly)
    sys.path.insert(0, str(ROOT / "src"))
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    try:
        result = run(root / "derived")
    except Exception as exc:
        # Keep user data out of exceptions and terminal logs.
        import traceback
        print(type(exc).__name__, [(s.name, s.lineno) for s in traceback.extract_tb(exc.__traceback__)],
              file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result, indent=2, allow_nan=False))
