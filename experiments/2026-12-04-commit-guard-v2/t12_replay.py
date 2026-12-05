r"""Commit guard v2: the out-of-sample check on T12 (plan.md section 9), CPU only, secondary.

Our own code, Apache-2.0. It runs the frozen guard of plan.md 3a with the rules 3b-3g (floor 0.90, n_min 3, 1-word
cap, ACI monitor, e-process alarm, precision e-alarm) on the saved T12 log-prob streams. No value is fitted on T12.
One decoder version (F type): A3 cannot roll back; no learning. Users U1, seeds 2 and 3 (only the user coins differ).

It refuses to run until the runner is frozen: cg2.py, config.json, this file, plan.md and amendment-1.md must be
committed with no local changes and on origin/main, and the library word cap must be committed (exit 4). Then it
checks the pre-registered SHA-256 values (frozen guard files and the T12 files; a mismatch = label T-X) and the
input (41 phoneme tokens in the order of fidetype.adapters.b2t25.VOCAB, 80 ms frames, the trial counts of 9a).

Per session 5-24 (1-based, in date order), in file order: check block = the 40 ``val`` items + the first 5 ``pool``
items; phase C = the last 35 ``pool`` items (700 in total). Truth: ``texts.json`` through the T15 normaliser
(``b2t25.normalize_words``, then single spaces). Word route: the E2 word route of the frozen guard; the T12 v2 route
(Tatoeba word trigram, beta 2.0) runs as a descriptive shadow if its files are present. Null substitute (descriptive):
100 uniform + 100 frame-shuffled streams per session through the frozen guard.

Reads (read only): <bci-data>/derived/2026-11-13-confirmatory-t12-v2/{logprobs.npz, logprobs-meta.json, texts.json},
<bci-data>/derived/p15-cg/guard. Writes: per-item records in <bci-data>/derived/p15-cg2-t12 only; aggregates (no
text) in results/t12.json. Repeating a full run reuses its first aggregate. A custom output folder,
--diagnostic, --no-null or --no-shadow saves a separate run under the output folder's diagnostics/ directory.

Run (repo root, CPU; after the freeze; a GPU job may run in parallel)::

    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-04-commit-guard-v2\t12_replay.py
"""

from __future__ import annotations

import os
import sys

for _v in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[_v] = "-1"
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import hashlib  # noqa: E402
import math  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402
import zlib  # noqa: E402
from contextlib import ExitStack  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cg2  # noqa: E402

import numpy as np  # noqa: E402
from filelock import FileLock  # noqa: E402

E = cg2.E
B = E.B
CFG = cg2.merged_config()
FROZEN_FILES = ["cg2.py", "config.json", "t12_replay.py", "plan.md", "amendment-1.md"]
OK, REFUSED, WAITING, FAULT = 0, 2, 4, 5
T12_LABELS = ("T-X", "T-V", "T-F", "T-P", "T-Q")


def normalise(text: str) -> str:
    """The T15 normaliser (the text rule of the T15 store: b2t25.normalize_words, then single spaces)."""
    return E.norm(B.normalize_words(str(text)))


def frozen_gate() -> tuple[int, str]:
    """plan.md 9b / 13 step 6: the replay runs only with the frozen (committed and pushed) runner."""
    ok, why = cg2.code_committed(FROZEN_FILES)
    if not ok:
        return WAITING, f"the runner is not frozen: {why}"
    ok, why = cg2.library_cap_committed()
    if not ok:
        return WAITING, why
    return OK, "frozen"


def registered_digest(source: Path, snapshot: Path | None) -> str | None:
    """Hash the entire source. Retain exactly the bytes consumed later by either replay route."""
    with ExitStack() as stack:
        try:
            reader = stack.enter_context(source.open("rb"))
        except OSError:
            return None
        writer = stack.enter_context(snapshot.open("xb")) if snapshot is not None else None
        digest = hashlib.sha256()
        while True:
            try:
                chunk = reader.read(1 << 20)
            except OSError:
                return None
            if not chunk:
                break
            digest.update(chunk)
            if writer is not None:
                writer.write(chunk)
        return digest.hexdigest()


def hash_checks(cfg: dict, derived: Path, snapshots: dict[Path, Path] | None = None) -> dict:
    """Sections 3a, 7c(8) and 9c include the E2 checkpoint even though T12 never loads it."""
    snapshots = snapshots or {}
    files = {}
    for k, want in cfg["frozen"]["sha256"].items():
        files[k] = (cg2.resolve(k), want)
    for name, want in cfg["t12"]["sha256"].items():
        files[f"t12/{name}"] = (derived / name, want)
    out = {}
    for key, (path, want) in files.items():
        h = registered_digest(path, snapshots.get(path))
        out[key] = {"sha256": h, "ok": h == want}
    return out


def layout(keys, texts: dict, T: dict) -> dict:
    """Sessions in date order (sorted names), the trial counts of plan.md 9a, and the block / phase-C keys of the
    used sessions. ``ok`` False with ``why`` if a count differs (-> T-X)."""
    if not isinstance(texts, dict):
        return {"ok": False, "why": "invalid texts.json"}
    names = sorted(texts)
    keyset = set(keys)
    expected_streams = 0
    if len(names) != int(T["n_sessions"]):
        return {"ok": False, "why": f"{len(names)} sessions, expected {T['n_sessions']}"}
    sess = []
    for j, s in enumerate(names, start=1):
        parts = texts[s]
        if not isinstance(parts, dict) or any(
            not isinstance(parts.get(p), list) or not all(isinstance(t, str) for t in parts[p])
            for p in ("val", "pool")
        ):
            return {"ok": False, "why": f"session {j}: invalid truth text layout"}
        nv, npool = len(parts["val"]), len(parts["pool"])
        expected_streams += nv + npool
        grp = T["counts_small"] if T["counts_small"]["sessions"][0] <= j <= T["counts_small"]["sessions"][1] \
            else T["counts_large"]
        if (nv, npool) != (int(grp["val"]), int(grp["pool"])):
            return {"ok": False, "why": f"session {j}: val {nv} / pool {npool}, expected "
                                        f"{grp['val']} / {grp['pool']}"}
        missing = [f"{s}|{p}|{i}" for p, n in (("val", nv), ("pool", npool)) for i in range(n)
                   if f"{s}|{p}|{i}" not in keyset]
        if missing:
            return {"ok": False, "why": f"session {j}: {len(missing)} log-prob streams missing"}
        lo, hi = T["sessions_used"]
        if lo <= j <= hi:
            block = [(f"{s}|val|{i}", "val", i) for i in range(int(T["block_val"]))] + \
                    [(f"{s}|pool|{i}", "pool", i) for i in range(int(T["block_pool"]))]
            phc = [(f"{s}|pool|{i}", "pool", i) for i in range(int(T["block_pool"]),
                                                               int(T["block_pool"]) + int(T["phase_c_pool"]))]
            sess.append({"index": j, "name": s, "block": block, "phase_c": phc})
    if len(keys) != expected_streams:
        return {"ok": False, "why": "unexpected log-prob stream count"}
    return {"ok": True, "sessions": sess, "not_used": [j for j in range(1, len(names) + 1)
                                                        if not T["sessions_used"][0] <= j <= T["sessions_used"][1]]}


def input_ok(lp, T: dict) -> bool:
    return bool(getattr(lp, "ndim", 0) == 2 and lp.shape[0] > 0 and lp.dtype.kind in "fiu"
                and lp.shape[1] == int(T["n_vocab"]) == len(B.VOCAB)
                and np.all(np.isfinite(lp)))


def meta_ok(meta: dict | None, T: dict) -> tuple[bool, str]:
    """80 ms frames: decoder stride 4 x 20 ms bins (logprobs-meta.json); parts val + pool; 1,760 streams."""
    if not isinstance(meta, dict) or not isinstance(meta.get("config"), dict):
        return False, "missing or invalid metadata config"
    stride = meta["config"].get("stride")
    if stride != float(T["frame_s"]) / 0.02:
        return False, "unexpected frame period"
    if meta.get("parts") != ["val", "pool"]:
        return False, "unexpected metadata parts"
    return True, "ok"


def t12_label(per_seed: dict, code_ok: bool, T: dict, alpha: float = 0.05) -> dict:
    """plan.md 9c, in this order: T-X, T-V, T-F, T-P, T-Q."""
    m = int(T["min_commits"])
    if not code_ok:
        return {"label": "T-X", "why": "input check, hash check or a code check failed"}
    if any(r["commits"] < m for r in per_seed.values()):
        return {"label": "T-V", "why": f"commits < {m} on a seed"}
    if any((r["lb95"] or 0.0) > alpha for r in per_seed.values()):
        return {"label": "T-F", "why": "LB95 of wrong / commits > 0.05 on a seed"}
    if all(r["cp95_precision"] is not None and r["cp95_precision"] < alpha and r["cp95_per_item"] is not None
           and r["cp95_per_item"] <= alpha for r in per_seed.values()):
        return {"label": "T-P", "why": "both seeds: >= 70 commits, CP95 precision < 0.05, per-item CP95 <= 0.05"}
    return {"label": "T-Q", "why": "inconclusive: the interval includes 0.05"}


def replay_seed(streams, texts_n: dict, lay: dict, guard, tap, cfg: dict, seed: int, user: str = "U1") -> dict:
    """One seed: per session the block LTT (forced, one version: no update tests, no null controls), then phase C
    with both alarms and the ACI monitor. ``texts_n``: key -> normalised truth."""
    u = cfg["users"][user]
    puser = cg2.PrefixFeedbackUser(cg2.FeedbackUser(p_notice=u["p_notice"], p_retype=u["p_retype"],
                                                    p_sloppy=u["p_sloppy"]))
    q = float(cfg["q_lower"][user])
    lam1 = cg2.lam_of(guard.commit_score.threshold)
    loop = cg2.make_loop(cfg, None, f"t12-{user}-s{seed}", lam1, q)
    k = int(cfg["loop"]["offer_k"])
    sessions, recs = [], []
    checks = {"n_min": True, "floor": True, "one_word": True, "aci_threshold": True}
    for s in lay["sessions"]:
        loop.start_session(s["name"])
        bv = [cg2.prefix_out(guard, tap, streams(key), k) for key, _, _ in s["block"]]
        ent = [cg2.fw_entry(o, texts_n[key], cg2.gate_ok(loop, o)) for o, (key, _, _) in zip(bv, s["block"])]
        loop.force_version("t12-v2-final", (), ent, "T12 replay: one version, no update tests (plan.md 9b)")
        cert = dict(loop.cert)
        certified = bool(loop.certified and loop.accepted)
        if certified:
            checks["n_min"] &= cert["n_block_commits"] >= int(cfg["guard_rule"]["n_min"])
            checks["floor"] &= cert["lambda_session"] >= float(cfg["guard_rule"]["floor"]) - 1e-12
        commits = wrong = 0
        alarms = []
        for j, (key, part, i) in enumerate(s["phase_c"]):
            idx = len(s["block"]) + j
            o = cg2.prefix_out(guard, tap, streams(key), k)
            truth = texts_n[key]
            mode = loop.can_commit
            dec = loop.decide(o["score"], text_ok=bool(o["top1"]), text=o["top1"] or None, guard_risk=o["risk"])
            expect = bool(mode and cg2.gate_ok(loop, o) and math.isfinite(o["score"])
                          and o["score"] >= loop.lambda_session)
            checks["aci_threshold"] &= dec.commit == expect
            rng = np.random.default_rng([seed, cg2.USER_ID[user], s["index"], idx])
            if dec.commit:
                kk = cg2.committed_words(o["mono"], dec.threshold)
                checks["one_word"] &= kk == 1
                fb, info = puser.respond_prefix(o["words"], kk, truth, o["offered"], rng)
                commits += 1
                wrong += int(fb.true_loss > 0)
            else:
                fb = puser.base.respond_offer(o["offered"], truth, rng)
            ea, ee = loop.monitor.alarmed, loop.e_alarm.alarmed
            loop.observe(dec, fb.observed_commit_loss if dec.commit else None)
            if loop.monitor.alarmed and not ea:
                alarms.append("e-process")
            if loop.e_alarm.alarmed and not ee:
                alarms.append("precision")
            recs.append({"session": s["index"], "key": key, "commit": bool(dec.commit), "score": o["score"],
                         "risk": o["risk"], "top1": o["top1"], "truth": truth, "true_loss": fb.true_loss,
                         "observed_loss": fb.observed_commit_loss})
        sessions.append({"session": s["index"], "certified": certified, "reason": cert["reason"],
                         "lambda_session": cert["lambda_session"], "walk_end": cert["walk_end"],
                         "n_block_commits": cert["n_block_commits"], "commits": commits, "wrong": wrong,
                         "alarms": alarms})
    n = sum(len(s["phase_c"]) for s in lay["sessions"])
    kc, w = sum(x["commits"] for x in sessions), sum(x["wrong"] for x in sessions)
    aci = cg2.aci_identity(loop.aci)
    checks["aci_identity"] = aci["holds"]
    return {"seed": seed, "items": n, "commits": kc, "wrong": w, "precision": w / kc if kc else None,
            "cp95_precision": cg2.cp_upper(w, kc), "lb95": cg2.cp_lower(w, kc), "per_item": w / n if n else None,
            "cp95_per_item": cg2.cp_upper(w, n), "sessions": sessions, "certified_sessions":
            sum(x["certified"] for x in sessions), "checks": checks, "code_ok": all(checks.values()),
            "aci": aci, "_records": recs}


def null_substitute(streams, lay: dict, guard, lam_by_session: dict, cfg: dict) -> dict:
    """plan.md 9b (descriptive): 100 uniform + 100 frame-shuffled streams per session through the frozen guard;
    commits at s_1 >= lambda_session (and the gate) in certified sessions."""
    T = cfg["t12"]
    loop = cg2.make_loop(cfg, None, "t12-null", None, 1.0)
    out = {"uniform": 0, "shuffled": 0, "n_uniform": 0, "n_shuffled": 0}
    for s in lay["sessions"]:
        lam = lam_by_session.get(s["index"], math.inf)
        rng = np.random.default_rng([int(T["null_seed"]), s["index"]])
        keys = [key for key, _, _ in s["block"] + s["phase_c"]]
        for kind, n in (("uniform", int(T["null_uniform"])), ("shuffled", int(T["null_shuffled"]))):
            for _ in range(n):
                lp = streams(keys[int(rng.integers(len(keys)))])
                if kind == "uniform":
                    x = np.full(lp.shape, -math.log(lp.shape[1])) + 0.05 * rng.standard_normal(lp.shape)
                    x = x - np.log(np.exp(x).sum(1, keepdims=True))
                else:
                    x = lp[rng.permutation(lp.shape[0])]
                o = cg2.prefix_out(guard, None, x, 1)
                out[f"n_{kind}"] += 1
                if math.isfinite(lam) and cg2.gate_ok(loop, o) and o["mono"].size and o["score"] >= lam:
                    out[kind] += 1
    return out


def shadow_route(streams, texts_n, lay, guard_path: Path, cfg: dict) -> dict:
    """The T12 v2 route (Tatoeba word trigram, beta 2.0) as a descriptive shadow: the frozen guard with that route,
    certification per session and phase-C commits (no user, no alarms). Not run if its files are missing."""
    try:
        import fidetype.pretrained as ftp

        route = ftp.load("t12-v2").guard()._user_decode
        if route is None:
            raise RuntimeError("the t12-v2 guard has no decode route")
    except Exception as ex:  # noqa: BLE001
        return {"run": False, "why": f"{type(ex).__name__}: {str(ex)[:200]}"}
    tap = E.NBestTap(route)
    g = cg2.ft.load(guard_path, decode_fn=tap)
    loop = cg2.make_loop(cfg, None, "t12-shadow", None, 1.0)
    commits = wrong = cert_n = 0
    for s in lay["sessions"]:
        loop.start_session(s["name"])
        ent = [cg2.fw_entry(o, texts_n[key], cg2.gate_ok(loop, o)) for o, (key, _, _) in
               zip([cg2.prefix_out(g, tap, streams(key), 1) for key, _, _ in s["block"]], s["block"])]
        c = cg2.certify(ent, cfg["loop"]["alpha"], cfg["loop"]["delta"], cg2.walk_grid(cfg["guard_rule"]["floor"]),
                        cfg["guard_rule"]["n_min"])
        if not c["certified"]:
            continue
        cert_n += 1
        for key, _, _ in s["phase_c"]:
            o = cg2.prefix_out(g, tap, streams(key), 1)
            if cg2.gate_ok(loop, o) and o["mono"].size and o["score"] >= c["lambda_session"]:
                commits += 1
                wrong += int(not cg2.first_word_right(o["words"], texts_n[key]))
    return {"run": True, "certified_sessions": cert_n, "commits": commits, "wrong": wrong,
            "cp95_precision": cg2.cp_upper(wrong, commits)}


def input_fault(T, hashes, reason):
    return {"label": t12_label({}, False, T), "why": [reason], "hashes": hashes}


def validate_inputs(streams, texts, meta, T, hashes):
    """Return the layout or a terminal input fault, including for streams outside the replay sessions."""
    if hashes is not None and not all(v["ok"] for v in hashes.values()):
        return input_fault(T, hashes, "registered digest mismatch or unreadable file")
    mok, mwhy = meta_ok(meta, T)
    if not mok:
        return input_fault(T, hashes, mwhy)
    keys = list(streams.keys())
    lay = layout(keys, texts, T)
    if not lay["ok"]:
        return input_fault(T, hashes, lay["why"])
    try:
        for key in keys:
            if not input_ok(streams(key), T):
                return input_fault(T, hashes, "invalid log-prob stream")
    except (OSError, ValueError, TypeError, KeyError, EOFError, zipfile.BadZipFile, zlib.error,
            NotImplementedError, RuntimeError):
        return input_fault(T, hashes, "unreadable log-prob stream")
    return lay


def run(streams, texts: dict, meta: dict | None, guard, tap, route_vocab, cfg: dict, hashes: dict | None,
        guard_path: Path | None = None, null: bool = True, shadow: bool = True) -> dict:
    """The whole replay on loaded inputs (``streams(key)`` -> log-probs). Returns the aggregates and the records."""
    lay = validate_inputs(streams, texts, meta, cfg["t12"], hashes)
    if "label" in lay:
        return lay
    return replay_validated(streams, texts, lay, guard, tap, route_vocab, cfg, hashes, guard_path, null, shadow)


def replay_validated(streams, texts, lay, guard, tap, route_vocab, cfg, hashes, guard_path, null, shadow):
    T = cfg["t12"]
    texts_n = {f"{s}|{p}|{i}": normalise(t) for s in texts for p in ("val", "pool")
               for i, t in enumerate(texts[s].get(p, []))}
    per, records = {}, {}
    for seed in T["seeds"]:
        r = replay_seed(streams, texts_n, lay, guard, tap, cfg, int(seed), T["user"])
        records[seed] = r.pop("_records")
        per[seed] = r
        if not r["code_ok"]:
            res = input_fault(T, hashes, f"code check failed on seed {seed}")
            res.update(per_seed=per, _records=records)
            return res
    first = per[T["seeds"][0]]
    lam = {x["session"]: x["lambda_session"] for x in first["sessions"]}
    phc = [key for s in lay["sessions"] for key, _, _ in s["phase_c"]]
    oov = sum(1 for key in phc if texts_n[key] and texts_n[key].split()[0] not in route_vocab)
    out = {"label": t12_label(per, True, T), "why": [], "hashes": hashes,
           "sessions_used": [s["index"] for s in lay["sessions"]], "sessions_not_used": lay["not_used"],
           "phase_c_items": len(phc), "oov_first_word_share": oov / len(phc) if phc else None,
           "per_seed": per, "null_substitute": (null_substitute(streams, lay, guard, lam, cfg) if null else None),
           "shadow_t12_v2_route": (shadow_route(streams, texts_n, lay, guard_path, cfg)
                                   if shadow and guard_path is not None else {"run": False, "why": "not asked"}),
           "note": "secondary pre-registered check (plan.md 9); never changes the core or harm labels; the two "
                   "seeds differ only in the user coins, so the second seed is not independent evidence"}
    out["_records"] = records
    return out


class NpzStreams:
    """``streams(key)`` -> float32 log-probs, read on demand from logprobs.npz."""

    def __init__(self, z):
        self.z = z

    def __call__(self, key):
        arr = self.z[key]
        if not isinstance(arr, np.ndarray) or arr.dtype.kind not in "fiu":
            raise ValueError("invalid log-prob array type")
        return arr.astype(np.float32, copy=False)

    def keys(self):
        return list(self.z.files)


def word_route_and_vocab():
    """The E2 word route (decode_fn) and the words of its lexicon."""
    sys.path.insert(0, str(cg2.ROOT / "experiments" / "2026-11-17-trust-reruns-m4-13"))
    import common as K

    wdec, _ = K.word_decoder()
    m14 = K.load_module("p14_03_run", cg2.ROOT / "experiments/2026-11-16-p14-03-replay-validation/run.py")
    return m14.make_decode_fn(wdec), set(wdec.lex.words)


def replay_files(cfg, null, shadow, snapshot_dir):
    T = cfg["t12"]
    derived = cg2.resolve(T["derived"])
    gpath = cg2.resolve(cfg["frozen"]["guard_dir"]) / cfg["frozen"]["start_guard"]
    archive, truth = derived / "logprobs.npz", derived / "texts.json"
    snapshots = {p: snapshot_dir / p.name for p in (gpath, archive, truth)}
    hashes = hash_checks(cfg, derived, snapshots)
    if not all(v["ok"] for v in hashes.values()):
        return input_fault(T, hashes, "registered digest mismatch or unreadable file")

    with ExitStack() as stack:
        try:
            meta = E.read_json(derived / "logprobs-meta.json")
            texts = E.read_json(snapshots[truth])
            z = np.load(snapshots[archive], allow_pickle=False)
            if not isinstance(z, np.lib.npyio.NpzFile):
                return input_fault(T, hashes, "invalid log-prob archive")
            streams = NpzStreams(stack.enter_context(z))
        except (OSError, ValueError, EOFError, zipfile.BadZipFile):
            return input_fault(T, hashes, "unreadable T12 input")
        lay = validate_inputs(streams, texts, meta, T, hashes)
        if "label" in lay:
            return lay

        cg2.ALLOW_LOCAL_CAP_STANDIN = False
        route, vocab = word_route_and_vocab()
        tap = E.NBestTap(route)
        try:
            guard = cg2.ft.load(snapshots[gpath], decode_fn=tap)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError):
            return input_fault(T, hashes, "unreadable frozen guard")
        return replay_validated(streams, texts, lay, guard, tap, vocab, cfg, hashes, snapshots[gpath], null, shadow)


def write_replay(out, null, shadow, diagnostic):
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".t12-inputs-", dir=out) as scratch:
        res = replay_files(CFG, null, shadow, Path(scratch))
    for seed, rr in res.pop("_records", {}).items():
        E.save_items(rr, out / f"items-s{seed}.jsonl")
    res.update(seconds=round(time.time() - t0, 1), time=time.strftime("%Y-%m-%dT%H:%M:%S"),
               runner_commit=cg2.code_committed(FROZEN_FILES)[1])
    if diagnostic:
        res["diagnostic"] = {"null_requested": null, "shadow_requested": shadow}
    E.save_json(res, out / "t12.json")
    return res


class FrozenResultError(ValueError):
    """An existing aggregate cannot be used for publication."""


def read_result(path):
    try:
        res = E.read_json(path)
    except ValueError as ex:
        raise FrozenResultError("unreadable frozen T12 aggregate") from ex
    if not isinstance(res, dict) or not isinstance(res.get("label"), dict) or (
        res["label"].get("label") not in T12_LABELS or "diagnostic" in res
    ):
        raise FrozenResultError("invalid frozen T12 aggregate")
    return res


def move_if_absent(source, dest):
    """Atomically claim a name on the same volume. Raise FileExistsError if another writer won."""
    if os.name == "nt":
        os.rename(source, dest)  # Windows rename fails when the destination exists.
    else:
        os.link(source, dest)
        source.unlink()


def publish_aggregate(source, dest):
    """Install complete bytes with create-if-absent semantics, even across private output roots/volumes."""
    res = read_result(source)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".t12-publish-", dir=dest.parent) as scratch:
            staged = Path(scratch) / "t12.json"
            with source.open("rb") as reader, staged.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
                writer.flush()
                os.fsync(writer.fileno())
            try:
                move_if_absent(staged, dest)
            except FileExistsError:
                pass  # Another root published its complete aggregate first.
    if read_result(dest) != res:
        raise FrozenResultError("the two frozen T12 aggregates disagree")
    return res


def canonical_result(out):
    """Publish one completed replay. A retry finishes interrupted publication before inspecting inputs."""
    private, public = out / "t12.json", cg2.RESULTS / "t12.json"
    pending = out / ".t12-pending"
    with FileLock(out / ".t12.lock"):
        if not (private.exists() or public.exists() or pending.exists()):
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                bundle = Path(tmp) / "bundle"
                write_replay(bundle, null=True, shadow=True, diagnostic=False)
                bundle.rename(pending)
        if pending.exists():
            aggregate = pending / private.name
            if aggregate.exists() and private.exists() and read_result(aggregate) != read_result(private):
                raise FrozenResultError("pending and private T12 aggregates disagree")
            # Publish records first. After an interruption a link may exist under both names.
            for path in pending.glob("items-s*.jsonl"):
                dest = out / path.name
                try:
                    move_if_absent(path, dest)
                except FileExistsError:
                    if not path.samefile(dest) and cg2.sha256_file(path) != cg2.sha256_file(dest):
                        raise FrozenResultError("pending and private T12 records disagree")
                    path.unlink()
            if aggregate.exists():
                publish_aggregate(aggregate, private)
                aggregate.unlink()
            pending.rmdir()

        if private.exists():
            return publish_aggregate(private, public)
        return publish_aggregate(public, private)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Commit guard v2: T12 out-of-sample replay (CPU)")
    ap.add_argument("--out", default=str(cg2.resolve(CFG["t12_out"])))
    ap.add_argument("--no-null", action="store_true")
    ap.add_argument("--no-shadow", action="store_true")
    ap.add_argument("--diagnostic", action="store_true", help="save a separate replay under diagnostics/")
    a = ap.parse_args(argv)
    code, why = frozen_gate()
    if code:
        print(why, file=sys.stderr)
        return code
    out = Path(a.out).resolve()
    if not E.check_out(out, cg2.DERIVED, own="p15-cg2-t12"):
        print(f"never write into {out}", file=sys.stderr)
        return REFUSED
    out.mkdir(parents=True, exist_ok=True)
    diagnostic = a.diagnostic or a.no_null or a.no_shadow or out != cg2.resolve(CFG["t12_out"]).resolve()
    if diagnostic:
        root = out / "diagnostics"
        root.mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="t12-", dir=root))
        res = write_replay(out, not a.no_null, not a.no_shadow, diagnostic=True)
    else:
        try:
            res = canonical_result(out)
        except FrozenResultError as ex:
            print(str(ex), file=sys.stderr)
            return REFUSED
    E.Log(out / "run.log")(f"T12 label {res['label']} ({out / 't12.json'})")
    return OK if res["label"]["label"] != "T-X" else FAULT


if __name__ == "__main__":
    raise SystemExit(main())
