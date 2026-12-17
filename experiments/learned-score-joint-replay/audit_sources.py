"""Read-only P5-26 inventory. Emits aggregates and file hashes, never an admission token."""
import contextlib
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import pickle
import pickletools
import re
import sqlite3
import sys
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prepare_t15 as prep
import replay
from fidetype.trust.commit_score import FEATURES
from fidetype.trust.calibration import TemperatureScaler
from fidetype.trust.dropin import _Codec
from fidetype.adapters.ctc_logits import to_log_probs

check = prep.require


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=prep.unique_object)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def session_order(source):
    prep_file = HERE.parent / "2026-11-13-m4-01-02-lookahead/results/prep.json"
    expected = [row["session"] for row in read(prep_file)["sessions"]]
    sessions = read(source / "sessions.json")
    check(len(expected) == 45 and expected == sorted(set(expected)) == sessions,
          "historical session order")
    return sessions


def historical_order(source, sessions, texts, part):
    order = []
    total = 0
    for session in sessions:
        check(Path(session).name == session, "session path")
        labels = texts[session][part]
        with zipfile.ZipFile(source / (session + ".npz")) as z:
            # NumPy accepts both a field and its .npy spelling. Check the
            # original directory before resolving any field by name.
            names = z.namelist()
            fields = set(names)
            check(len(fields) == len(names) and all(re.fullmatch(r"[A-Za-z0-9_]+\.npy", k)
                                                     for k in names), "ambiguous session archive")
            with z.open(f"{part}_n.npy") as stream:
                count = np.lib.format.read_array(stream, allow_pickle=False)
            check(count.shape == () and count.dtype.kind in "iu", "integer scalar count")
            n = count.item()
            with z.open(f"{part}_known.npy") as stream:
                mask = np.lib.format.read_array(stream, allow_pickle=False)
            check(n == len(labels) and mask.dtype == bool and mask.shape == (n,), "known-label mask")
            total += n
            for i in np.flatnonzero(mask):
                check(f"{part}_ph{i}.npy" in fields and isinstance(labels[i], str), "missing source fields")
                order.append((f"{session}|{part}|{i}|L0", labels[i]))
    return order, total


def archive(folder, part, order):
    meta = read(folder / f"decode-m4-13-long0-{part}.json")
    check(meta["step"] == 115000 and meta["checkpoint_sha256"] == prep.CHECKPOINT and
          meta["part"] == part and meta["n_items"] == len(order) == prep.SIZES[part], "decode identity")
    path = folder / f"logprobs-m4-13-long0-{part}.npz"
    with zipfile.ZipFile(path) as source:
        check(sorted(source.namelist()) == sorted(k + ".npy" for k, _ in order), "archive membership")
        for member in source.infolist():
            with source.open(member) as stream:
                check(np.lib.format.read_magic(stream) == (1, 0), "unexpected NPY version")
                shape, _, dtype = np.lib.format.read_array_header_1_0(stream)
                check(len(shape) == 2 and shape[0] > 0 and shape[1] == 41 and dtype.kind == "f",
                      "log probability header")
    return sha(path)


def cache_probe(path, groups):
    """Exact-key lookups only. No LLM call, reductions, classification or label scoring."""
    check(path.is_file() and not any(Path(str(path) + ext).exists() for ext in ("-wal", "-shm", "-journal")),
          "cache absent or active")
    digest = sha(path)
    with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
        con.execute("PRAGMA query_only=ON")
        check([r[1] for r in con.execute("PRAGMA table_info(scores)")] == ["k", "v"], "score schema")
        found = {}
        for group, keys in groups.items():
            values = []
            for key in keys:
                rows = con.execute("SELECT v FROM scores WHERE k=? COLLATE BINARY", (key,)).fetchall()
                check(len(rows) <= 1, "duplicate cache key")
                value = json.loads(rows[0][0]) if rows else None
                check(not rows or (type(value) in (int, float) and math.isfinite(value)), "invalid cache value")
                values.append(value)
            found[group] = values
        n = con.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
    check(digest == sha(path), "cache changed")
    return dict(sha256=digest, rows=n, hits={g: sum(x is not None for x in v) for g, v in found.items()}), found


def plain_memo(path):
    """Only allow the literal data opcodes of the historical word decoder memo."""
    allowed = set(("PROTO FRAME BINGET LONG_BINGET MEMOIZE EMPTY_LIST EMPTY_DICT SHORT_BINUNICODE "
                   "SHORT_BINBYTES BINFLOAT MARK SETITEMS APPEND APPENDS STOP").split())
    check(path.stat().st_size < 32 << 20, "memo size")
    raw = path.read_bytes()
    for op, _, pos in pickletools.genops(raw):
        check(op.name in allowed, "nonliteral memo opcode")
    check(pos == len(raw) - 1, "trailing memo data")
    memo = pickle.loads(raw)  # All object construction, globals and execution opcodes rejected above.
    check(type(memo) is dict and all(type(k) is bytes and len(k) == 20 for k in memo), "memo keys")
    return memo, hashlib.sha256(raw).hexdigest()


def controls(xs, rng):
    """P5-23 drop-in order after the caller has consumed the split permutation."""
    ix = rng.integers(0, len(xs), size=300)
    for i in ix:
        shape = xs[i].shape
        yield "uniform", np.full(shape, -math.log(shape[1])) + .05 * rng.standard_normal(shape)
    for i in ix:
        lp = to_log_probs(xs[i], "log_probs")
        yield "shuffled", lp[rng.permutation(len(lp))]


def lookup(memo, guard, orders, derived, rng):
    """Reconstruct cache addresses only. Never call the decoder or a scoring head."""
    codec = _Codec.from_dict(guard["input"])
    scaler = TemperatureScaler()
    scaler.temperature = guard["config"]["frame_temperature"]

    def candidates(x, scale):
        lp = scaler.transform_stream(codec.stream(x, scale)).log_probs
        # Historical xkey uses SHA-1 internally. Never export a trial key.
        key = hashlib.sha1(np.ascontiguousarray(lp, dtype=np.float32).tobytes()).digest()
        check(key in memo, "native word input absent")
        return memo[key]

    top = {}
    for part, folder in (("val_select", "trust-reruns-m4-13"), ("val_eval", "m4-13")):
        path = derived / folder / f"logprobs-m4-13-long0-{part}.npz"
        with np.load(path, allow_pickle=False) as z:
            xs = [z[k].astype(np.float32) for k, _ in orders[part]]
        top[part] = []
        for x in xs:
            nb = candidates(x, "log_probs")
            top[part].append(" ".join(nb[0]["text"].split()) if nb else "")
        if part == "val_select":
            hits = dict(uniform=0, shuffled=0)
            for name, x in controls(xs, rng):
                candidates(x, "logits" if name == "uniform" else "log_probs")
                hits[name] += 1
    return top, hits


def audit(root):
    head = replay.frozen_head()
    guard = read(replay.GUARD)
    check(tuple(head.features) == tuple(FEATURES) and len(head.features) == 13
          and guard["sheet"]["config_id"] == replay.CONFIG_ID, "learned score identity")
    p = HERE.parent / "2026-11-18-p5-23-learned-confidence/results/results.json"
    original = read(p)["stages"]["t15"]["result"]
    tune = read(HERE.parent / "2026-11-10-b2t25-trust/results/tune.json")["best"]
    check(original["info"]["word_decoder"] == {k: tune[k] for k in ("lm_weight", "edit_penalty", "word_bonus")},
          "decoder settings")
    rng = np.random.default_rng(0)
    perm = rng.permutation(722).tolist()
    for field, indices in (("score_fit_sha", perm[:451]), ("certify_sha", perm[451:])):
        check(hashlib.sha256(json.dumps(sorted(indices)).encode()).hexdigest()[:16] == original["split"][field],
              "split identity")
    derived = root / "derived"
    source = derived / "m4-01-02-lookahead"
    sessions = session_order(source)
    texts = read(source / "texts.json")
    labels, counts, hashes, orders = {}, {}, {}, {}
    for part, folder in (("val_select", "trust-reruns-m4-13"), ("val_eval", "m4-13")):
        order, total = historical_order(source, sessions, texts, part)
        check(total == {"val_select": 722, "val_eval": 704}[part], "source position count")
        orders[part] = order
        check(len({key.split("|")[0] for key, _ in order}) == 41, "validation sessions")
        hashes[part] = archive(derived / folder, part, order)
        labels[part] = [text for _, text in order]
        counts[part] = dict(positions=total, known=len(order))

    decisions = derived / "p5-23/decisions-p5-23-t15-m4-13-learned.json"
    rows = read(decisions)
    check(len(rows) == len(labels["val_eval"]) and all(
        row["i"] == i and row["truth"] == labels["val_eval"][i] and isinstance(row["top1"], str)
        and row["top1"] == " ".join(row["top1"].split()) for i, row in enumerate(rows)), "decision alignment")
    hashes["decisions"] = sha(decisions)
    assets = read(HERE.parents[1] / "src/fidetype/pretrained/manifests/t15-m4-13.json")
    expected = {entry["name"]: entry["sha256"] for entry in assets["files"] if entry["role"] == "text"}
    for name, relative in (("checkpoint", "runs/m4-13-long0/best.pt"),
                           ("lexicon", "lexicon/cmudict/cmudict.dict"),
                           ("counts", "lm/eng_tatoeba_word_counts.json"),
                           ("char_lm", "lm/eng_tatoeba_6gram_mkn.npz"),
                           ("gguf", "models/qwen2.5-1.5b-instruct-gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf")):
        hashes[name] = sha(root / relative)
        if name in ("lexicon", "counts", "char_lm"):
            check(hashes[name] == expected[Path(relative).name], "word asset digest")
    check(hashes["checkpoint"] == prep.CHECKPOINT and hashes["gguf"] == prep.QWEN, "weight identity")
    historical = read(HERE.parent / "2026-11-17-f2-m4-13/results/results-t15.json")
    check(historical["config"]["llm"]["sha256"] == prep.QWEN, "historical Qwen identity")
    f2 = derived / "f2-reruns-m4-13"
    anchor = read(f2 / "p15-05/guard-t15-A0_ngram.json")
    check(anchor["config"]["frame_temperature"] == guard["config"]["frame_temperature"], "frame scale")
    memo, hashes["word_memo"] = plain_memo(f2 / "p15-05/base-nbest-t15.pkl")
    top, hits = lookup(memo, guard, orders, derived, rng)
    check(top["val_eval"] == [r["top1"] for r in rows], "memo evaluation identity")
    keys = dict(fit=[" ".join(labels["val_select"][i].split()) for i in perm[:180]],
                policy=[top["val_select"][i] for i in perm[180:451]],
                ltt=[top["val_select"][i] for i in perm[451:]], evaluation=top["val_eval"])
    db = {}
    db["p15-05"], first = cache_probe(f2 / "p15-05/llm-cache.sqlite", keys)
    db["p15-06"], second = cache_probe(f2 / "p15-06/llm-cache.sqlite", keys)
    return dict(admitted=False, counts=counts, file_sha256=hashes, ordered_features=len(head.features),
                control_memo_hits=hits, memo_entries=len(memo), matching_eval_top=len(rows),
                eval_feature_rows=sum("features" in row for row in rows),
                eval_zero_cutoff_rows=sum("zero_cutoff_action" in row for row in rows),
                runtime=importlib.metadata.version("llama-cpp-python"), caches=db,
                identical_lookups=first == second)


if __name__ == "__main__":
    try:
        check(sys.flags.isolated and sys.dont_write_bytecode and
              all(os.getenv(k) == "-1" for k in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES"))
              and os.getenv("OMP_NUM_THREADS") == "1", "CPU settings")
        print(json.dumps(audit(Path(os.getenv("FIDETYPE_BCI_DATA") or "~/bci-data").expanduser().resolve()),
                         indent=2, allow_nan=False))
    except Exception as exc:
        # Suppress private paths and source contents, even on malformed input.
        import traceback
        frame = [f for f in traceback.extract_tb(exc.__traceback__) if Path(f.filename).name == "audit_sources.py"][-1]
        raise SystemExit(f"Inventory stopped at line {frame.lineno} ({type(exc).__name__})") from None
