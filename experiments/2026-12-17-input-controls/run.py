"""Registered, offline neural controls. All per-trial artifacts stay in private TEMP."""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
import pickle
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from fidetype.benchmark import scorecard as sc, tracks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = HERE.parent
BASE = "c3af4ac23ee15a443cde3aa1c083c611a3e5ba27"
V2 = "2026-11-13-confirmatory-t12-v2"
P6 = EXP / "2026-11-16-p6-02-scorer"
BT = EXP / "2026-11-10-b2t25-trust"
P14 = EXP / "2026-11-16-p14-03-replay-validation"
T12, HW = "b2t24-t12", "willett-hw"
KINDS = ("real", "shuffled", "zeros")
MODEL = "willett-hw-v2"
LETTERS = "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
ARCHIVE = "b2t24-t12__t12v2__guard"
CODE = [HERE / "run.py", HERE / "plan.md"]
PINS = dict(re.findall(r"^\| (.*?) \| ([0-9a-f]{64}) \|$", CODE[1].read_text("utf8"), re.M))


class Stop(Exception):
    """A non-sensitive failure label."""


def check(condition, label):
    if not condition:
        raise Stop(label)


def read(path):
    return json.loads(path.read_bytes())


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def pinned(path, expected):
    check(digest(path) == expected, "input digest")
    return path


def temp_path(path):
    path = Path(path).absolute()
    base = Path(tempfile.gettempdir()).resolve()
    check(path.resolve() == path and not path.is_symlink() and path != base
          and path.is_relative_to(base) and not path.is_relative_to(ROOT), "private TEMP path")
    return path


def save(path, payload):
    temp_path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(encode(payload))
    Path(tmp.name).replace(path)


def memory_bytes():
    import ctypes as ct

    # PROCESS_MEMORY_COUNTERS starts with two DWORDs followed by eight SIZE_Ts.
    class Counters(ct.Structure):
        _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32), ("peak", ct.c_size_t),
                    ("current", ct.c_size_t), ("other", ct.c_size_t * 6)]

    state = (ct.c_uint64 * 8)()
    state[0] = ct.sizeof(state)
    counters = Counters(ct.sizeof(Counters))
    check(ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(counters), counters.size),
          "working set unavailable")
    check(ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(state)), "available RAM unknown")
    return state[2], counters.current, counters.peak


def capacity():
    available, current, peak = memory_bytes()
    limit = 4 * 2**30
    check(0 < current <= peak < limit, "peak working set")
    # Only the resident bytes are already excluded from available physical RAM.
    check(available > (limit - current) + 5 * 2**29, "RAM margin")


def batch(folder, phase, number, binding, compute):
    """Reuse only a complete session with a matching run identity and checksum."""
    capacity()
    path = folder / f"{phase}-{number:02d}.json"
    identity = [phase, number, binding]
    if path.exists():
        obj = read(path)
        check(obj["identity"] == identity and
              obj["sha256"] == hashlib.sha256(encode([identity, obj["rows"]])).hexdigest(),
              "session checkpoint mismatch")
        return obj["rows"]
    rows = compute()
    save(path, dict(identity=identity, rows=rows, sha256=hashlib.sha256(encode([identity, rows])).hexdigest()))
    print(phase, number + 1, "complete", flush=True)
    return rows


def inventory(root, arm, truth_pins):
    source = root / "derived/p6-02-scorer"
    track = T12 if arm == "t12" else HW
    truth = pinned(source / f"truth/{track}.jsonl", truth_pins[arm])
    if arm == "t12":
        pool = root / "derived" / V2
        inputs = sorted(pool.glob("t12.*.npz"))
        check(len(inputs) == 24, "session count")
        inputs += [pool / "texts.json", pool / "logprobs-meta.json"]
        sub = source / "submissions" / ARCHIVE
        pinned(sub / "units.jsonl", PINS["T12 guard units"])
        inputs += [sub / p for p in ("submission.json", "units.jsonl", "controls/shuffled.jsonl",
                                     "controls/zeros.jsonl")]
    else:
        inputs = sorted((root / LETTERS).glob("*/sentences.mat"))
        check(len(inputs) == 10, "session count")
        inputs.append(source / "submissions/willett-hw__rnn-published__guard/units.jsonl")
    return dict(arm=arm, truth=digest(truth), files=[digest(p) for p in inputs])


def truth_rows(root, track, expected):
    path = pinned(root / f"derived/p6-02-scorer/truth/{track}.jsonl", expected)
    truth = sc.read_truth(path, track)
    check(set(truth) == set(sc.scored_entries(tracks.load_split(track))), "truth roster")
    check(len(path.read_bytes().splitlines()) == len(truth) + 1, "duplicate truth")
    for r in truth.values():
        text = r["payload"] if track == T12 else r["payload"].rsplit("|", 1)[0]
        check(r["text"] == text and math.isfinite(r["neural_s"]) and r["neural_s"] > 0,
              "truth payload")
        if track == HW:
            check(r["neural_s"] == int(r["payload"].rsplit("|", 1)[1]) * .01, "duration")
    return truth


def definitions(path, names, **env):
    # Old module initializers write logs, create folders or reset thread counts.
    nodes = [n for n in ast.parse(path.read_bytes()).body
             if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    check({n.name for n in nodes} == set(names), "producer definitions")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), env)
    return env


def row_builder(guard):
    original = definitions(P6 / "run.py", ["guard_row", "decide"], SC=sc)

    def row(key, lp):
        check(lp.ndim == 2 and len(lp) and np.isfinite(lp).all(), "invalid log probabilities")
        result = original["decide"](guard, lp, key)
        guard.audit_log.clear()
        return original["guard_row"](key, result)
    return row


def variants(x, *, key=None, index=None):
    check((key is None) != (index is None), "one seed source")
    check(x.ndim == 2 and len(x) > 0 and np.isfinite(x).all(), "invalid input")
    if key is not None:
        seed = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)
    else:
        raw = hashlib.sha256(f"p14-41|0|test|{index}|timeshuf".encode()).digest()
        seed = int.from_bytes(raw[:8], "little")
    order = np.random.default_rng(seed).permutation(len(x))
    return x, x[order], np.zeros_like(x)


def signature(row):
    return row["action"], tuple(x["text"] for x in row["nbest"]), row["offer_k"]


def verify_rows(rows, keys):
    check(len(rows) == len(keys) and {r["unit"] for r in rows} == set(keys), "paired units")
    for r in rows:
        check(r["action"] in ("commit", "offer", "abstain") and r["nbest"], "invalid action")


def counts(rows):
    actions = Counter(r["action"] for r in rows)
    return {a: actions[a] for a in ("commit", "offer", "abstain")}


def card(folder, name, manifest, truth, arms, keys, *, split=None):
    capacity()
    for rows in arms.values():
        verify_rows(rows, keys)
    check(set(arms) == set(KINDS) and bool(keys) and set(keys) <= set(truth), "missing conditions")
    # A fresh folder prevents stale streams, controls or manifests from being scored.
    stage = Path(tempfile.mkdtemp(dir=folder)) / name
    sc.write_submission(stage, manifest, arms["real"], {k: arms[k] for k in KINDS[1:]})
    capacity()
    result = sc.score(manifest["track"], stage, truth, B=2000, seed=0, split=split)
    capacity()
    check(result["coverage"]["n_covered"] == len(keys), "scored coverage")
    check(all(result["controls"][k]["status"] in ("pass", "fail") for k in (*KINDS[1:], "null_commit")),
          "incomplete control")
    # Only allow aggregate fields. The full scorer output and submission stay private.
    public = {k: result[k] for k in ("track", "entry_id", "coverage", "ci", "status", "controls")}
    public.update(cer=result["metrics"]["cer"], actions={k: counts(v) for k, v in arms.items()})
    return public


def t12_guard(root):
    from fidetype import trust
    from fidetype.adapters import b2t25 as B
    from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
    from fidetype.lm.phoneme_words import PhonemeWordDecoder, PronLexicon, unigram_logprobs
    from fidetype.streams.spec import NeuralTextStream

    cfg = read(EXP / V2 / "config.json")
    config = read(BT / "config.json")
    config["char_lm"] = pinned(root / "lm/eng_tatoeba_6gram_mkn.npz", PINS["Character LM"])
    config["cmudict"] = pinned(root / "lexicon/cmudict/cmudict.dict", PINS["Pronunciation dictionary"])
    wc = Counter(read(pinned(root / "lm/eng_tatoeba_word_counts.json", PINS["Word counts"])))
    env = definitions(BT / "run.py", ["Decoders", "build_lexicon"], CONFIG=config, re=re, B=B,
                      CharNgramLM=CharNgramLM, ctc_prefix_beam_search=ctc_prefix_beam_search,
                      PhonemeWordDecoder=PhonemeWordDecoder, PronLexicon=PronLexicon,
                      unigram_logprobs=unigram_logprobs, word_counts=lambda: wc, np=np, math=math)
    decoder = env["Decoders"]([], cfg["word_decoder_tuned"])
    capacity()
    module("wordlm", EXP / V2 / "wordlm.py")
    with pinned(root / "lm/eng_tatoeba_word3_kn.pkl", PINS["T12 word LM"]).open("rb") as f:
        lm = pickle.load(f)
    capacity()
    char = decoder.lm.score_sentence
    decoder.wdec.sentence_lm = lambda text: char(text) + cfg["word_lm"]["beta"] * lm.score_sentence(text)
    decoder.wdec.clear_caches()
    fn = definitions(P14 / "run.py", ["make_decode_fn"], __name__="p1403run", B=B, np=np, math=math,
                     hashlib=hashlib, NeuralTextStream=NeuralTextStream)["make_decode_fn"](decoder)
    guard = trust.load(P6 / "results/guard-t12.json", decode_fn=fn, audit_text=False)
    capacity()
    check(guard.config_id == "tcfg-da682400ae229448", "T12 guard")
    return guard


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    sys.modules[name] = obj
    spec.loader.exec_module(obj)
    return obj


def t12_model(root, runtime):
    sys.path.insert(0, str(temp_path(runtime)))
    import torch

    check(Path(torch.__file__).resolve().is_relative_to(runtime.resolve()) and torch.__version__ == "2.9.1+cpu"
          and torch.version.cuda is None and torch.version.hip is None, "CPU torch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    capacity()
    td = module("t12_training", EXP / V2 / "train_decoder.py")
    path = pinned(root / "runs/t12-v2-final/best.pt", PINS["T12 best.pt"])
    ck = torch.load(path, map_location="cpu", weights_only=False)
    capacity()
    sessions, cfg = ck["sessions"], ck["config"]
    model = td.GRUDecoder(len(sessions), cfg["n_in"], cfg["hidden"], cfg["gru_layers"], cfg["dropout"],
                          cfg["patch"], cfg["stride"], cfg["smooth_sd_bins"])
    model.load_state_dict(ck["model"])
    model.eval()
    capacity()

    @torch.inference_mode()
    def forward(features, index):
        x = torch.from_numpy(features).unsqueeze(0)
        if x.shape[1] < cfg["patch"]:
            x = torch.nn.functional.pad(x, (0, 0, 0, cfg["patch"] - x.shape[1]))
        return model(x, torch.tensor([index])).log_softmax(-1)[0].numpy().astype(np.float32)

    return list(sessions), forward


def historical_rows(path, truth):
    rows = [json.loads(s) for s in path.read_bytes().splitlines()[1:]]
    verify_rows(rows, truth)
    return {r["unit"]: r for r in rows}


def t12_cached(lp, key, row, expected):
    check(lp.ndim == 2 and lp.shape[1] == 41 and np.isfinite(lp).all(), "cached T12 shape")
    perm = variants(lp, key=key)[1]
    rows = [row(key, v) for v in (lp, perm, np.full_like(lp, math.log(1 / 41)))]
    for replay, saved in zip(rows, expected, strict=True):
        check(signature(replay) == signature(saved[key]), "original decision replay")
    return rows


def t12_trial(x, index, lp, key, forward, row):
    check(x.dtype == np.float16 and x.ndim == 2 and x.shape[1] == 512, "feature header")
    outputs = [forward(v, index) for v in variants(x.astype(np.float32), key=key)]
    check(all(y.shape == lp.shape and np.isfinite(y).all() for y in outputs), "CPU forward")
    return [row(key, y) for y in outputs], float(np.max(np.abs(lp - outputs[0])))


def by_kind(records):
    return {k: [r[i] for r in records] for i, k in enumerate(KINDS)}


def compare(rows, original):
    differences = Counter(top1=0, candidates=0, action=0, offer_size=0)
    for row in rows:
        act, choices, k = signature(row)
        old, texts, size = signature(original[row["unit"]])
        differences.update(top1=int(choices[0] != texts[0]), candidates=int(choices != texts),
                           action=int(act != old), offer_size=int(k != size))
    return dict(differences)


def check_history(replayed, archived):
    check(replayed["actions"]["real"] == dict(commit=17, offer=863, abstain=0), "real counts")
    check(abs(replayed["cer"]["value"] - archived["metrics"]["cer"]["value"]) <= 1e-12,
          "original CER")
    for kind in KINDS[1:]:
        a, b = replayed["controls"][kind], archived["controls"][kind]
        check(a["status"] == b["status"] and all(np.allclose(a[k], b[k], rtol=0, atol=1e-12)
              for k in ("cer_control", "cer_gap", "cer_gap_ci")), "stand-in CER")
    check(replayed["controls"]["null_commit"] == archived["controls"]["null_commit"], "stand-in null")


def t12(root, folder, identity, truth, runtime):
    cache = root / "derived" / V2
    sub = root / "derived/p6-02-scorer/submissions" / ARCHIVE
    manifest = read(sub / "submission.json")
    check(manifest["decoder"]["version"] == PINS["T12 best.pt"][:12]
          and manifest["guarantee"]["config_id"] == "tcfg-da682400ae229448", "submission identity")
    original = [historical_rows(sub / p, truth) for p in
                ("units.jsonl", "controls/shuffled.jsonl", "controls/zeros.jsonl")]
    archived = read(ROOT / f"benchmark/results/v0.2/{ARCHIVE}.json")
    check(read(cache / "logprobs-meta.json")["checkpoint_sha256"] == PINS["T12 best.pt"], "metadata")
    texts = read(cache / "texts.json")
    capacity()
    sessions, forward = t12_model(root, runtime)
    capacity()
    check(sessions == sorted(texts) == sorted(p.stem for p in cache.glob("t12.*.npz"))
          and len(sessions) == 24, "session order")
    decode = row_builder(t12_guard(root))
    all_keys = []
    groups = []
    for session in sessions:
        keys = []
        for i, text in enumerate(texts[session]["pool"]):
            key = tracks.id_hash(T12, f"{session}|test|{i}")
            check(truth[key]["text"] == text and truth[key]["group"] == session, "T12 reference")
            keys.append(key)
        groups.append(keys)
        all_keys.extend(keys)
    check(len(all_keys) == len(truth) == 880 and set(all_keys) == set(truth), "T12 coverage")
    path = pinned(cache / "logprobs.npz", PINS["T12 logprobs.npz"])
    with np.load(path, allow_pickle=False) as z:
        check(len(z.files) == len(set(z.files)) and
              {k for k in z.files if "|pool|" in k} ==
              {f"{s}|pool|{i}" for s, keys in zip(sessions, groups) for i in range(len(keys))}, "pool logits")

        def replay_session(si, cpu):
            s, keys = sessions[si], groups[si]
            results = []
            with np.load(cache / f"{s}.npz", allow_pickle=False) as data:
                check(len(data.files) == len(set(data.files)) and int(data["pool_n"]) == len(keys)
                      and {k for k in data.files if k.startswith("pool_X")} ==
                      {f"pool_X{i}" for i in range(len(keys))}, "pool features")
                for i, key in enumerate(keys):
                    capacity()
                    lp = z[f"{s}|pool|{i}"].astype(np.float32)
                    if cpu:
                        x = data[f"pool_X{i}"]
                        check(len(x) * .02 == truth[key]["neural_s"], "T12 duration")
                        results.append(t12_trial(x, si, lp, key, forward, decode))
                    else:
                        results.append(t12_cached(lp, key, decode, original))
            return results

        baseline = [row for i in range(24) for row in
                    batch(folder, "baseline", i, identity, lambda: replay_session(i, False))]
        control = card(folder, "historical", manifest, truth, by_kind(baseline), truth)
        check_history(control, archived)
        pairs = [pair for i in range(24) for pair in
                 batch(folder, "cpu", i, identity, lambda: replay_session(i, True))]
    rows = by_kind([p[0] for p in pairs])
    diff = compare(rows["real"], original[0])
    review = any(diff.values())
    basis = {"shuffled": "Normalized neural rows permuted within trial before GRU preprocessing.",
             "zeros": "Zero normalized neural features before GRU preprocessing."}
    man = dict(manifest, decoder=dict(manifest["decoder"], name="T12 v2 CPU neural controls"),
               controls=basis, notes="Paired CPU variant. Historical attribution requires real-output parity.")
    if review:
        man["guarantee"] = {"method": "none"}
    result = card(folder, "cpu-guard", man, truth, rows, truth)
    ac = {k: [dict(r, action="commit", nbest=r["nbest"][:1]) for r in v] for k, v in rows.items()}
    always = dict(man, policy={"name": "always commit top-1"}, guarantee={"method": "none"})
    return dict(guard=result, always_commit=card(folder, "cpu-always", always, truth, ac, truth),
                reference=control, max_abs_error=max(p[1] for p in pairs), disagreements=diff,
                cpu_variant_requires_review=review, cer_change=result["cer"]["value"] - control["cer"]["value"])


def assignment(items, si):
    from fidetype.pretrained.readers import willett_test_block

    last = willett_test_block(items)
    rest = {it.extra["block"] for it in items} - {last}
    val = min(rest, key=lambda b: hashlib.sha256(f"fidetype-p15-08-2026-11-19|val|{si}|{b}".encode()).digest())
    return last, val


def join_hw(meta, truth, published):
    counts_by_split = {}
    seen = set()
    held = {}
    for part, n in (("pool", 781), ("val", 106), ("test", 80)):
        rows = meta[part]
        check(len(rows) == n, "handwriting split size")
        units = set()
        for i, r in enumerate(rows):
            s, t = r["session"], r["trial"]
            key = tracks.id_hash(HW, f"{s}|{t}")
            check(type(t) is int and t >= 0 and key not in seen and r["key"] == f"{s}|sentences|{t}",
                  "ambiguous handwriting join")
            seen.add(key)
            units.add(key)
            if part == "test" and key in truth:
                held[i] = key
        counts_by_split[part] = (len(units & set(truth)), len(units & published))
    check(len(truth) == 254 and len(published) == 81 and published <= set(truth)
          and counts_by_split == {"pool": (193, 49), "val": (34, 5), "test": (27, 27)}, "track intersection")
    check(sorted(Counter(truth[k]["group"] for k in held.values()).values()) == [7, 10, 10], "held groups")
    return held


def hw_model(root, cache):
    from fidetype import pretrained as pt

    manifest = pt.load_manifest(MODEL)
    files = pt.resolve_files(manifest, cache_dir=root / "pretrained", roles=("weights",))
    for f in manifest.raw["files"]:
        if f["role"] == "guard":
            paths = list((cache / "release").rglob(f["name"]))
            check(len(paths) == 1, "release guard")
            files[f["name"]] = pinned(paths[0], f["sha256"])
        if f["role"] == "text":
            pinned(cache / f["name"], f["sha256"])
    return pt.RUNTIMES[manifest.runtime](manifest, files, cache_dir=root / "pretrained", weights=cache)


def check_regenerated(model, item, index, frozen):
    for x, lp in zip(variants(item.x, index=index), frozen, strict=True):
        actual = model.log_probs(x, item.session).astype(np.float32)
        check(actual.shape == lp.shape and np.isfinite(actual).all()
              and np.allclose(actual, lp, rtol=0, atol=1e-5), "handwriting replay mismatch")


def hw(root, folder, identity, truth):
    from contextlib import ExitStack
    from fidetype.pretrained import readers
    from fidetype.pretrained._xbody import VOCAB

    cache = root / "derived/p14-65"
    capacity()
    model = hw_model(root, cache)
    capacity()
    guard = model.guard()
    capacity()
    check(len(guard.offer_gates) == 2, "both offer gates")
    decode = row_builder(guard)
    meta = read(pinned(cache / "items.json", PINS["Willett items"]))
    splits = read(pinned(root / "derived/p15-08/willett/splits.json", PINS["Willett splits"]))
    check(meta["split_equal_p15_08"] is True, "block roles")
    sub = root / "derived/p6-02-scorer/submissions/willett-hw__rnn-published__guard/units.jsonl"
    lines = sub.read_bytes().splitlines()
    published = {json.loads(line)["unit"] for line in lines[1:]}
    check(len(lines) == len(published) + 1, "duplicate published unit")
    held = join_hw(meta, truth, published)
    sessions = model.manifest.architecture["sessions"]
    check(len(sessions) == len(set(sessions)) == 10, "handwriting sessions")
    offset = Counter()
    results = []
    with ExitStack() as stack:
        banks = []
        for kind in ("real", "timeshuf", "zero"):
            name = f"lp_test_{kind}"
            bank = stack.enter_context(np.load(pinned(cache / (name + ".npz"), PINS["Willett " + name])))
            check(sorted(bank.files) == sorted(f"arr_{i}" for i in range(80)), "handwriting archive")
            banks.append(bank)
        for si, session in enumerate(sessions):
            capacity()
            items = [it for it in readers.read_willett_session(root / LETTERS / session)
                     if it.truth and set(it.truth) <= set(VOCAB[1:])]
            capacity()
            last, val = assignment(items, si)
            for part, block in (("test_blocks", last), ("val_blocks", val)):
                check(block == meta[part][str(si)] == int(splits[part][str(si)]), "handwriting split")
            trials = []
            for item in items:
                b = item.extra["block"]
                part = "test" if b == last else "val" if b == val else "pool"
                i = offset[part]
                offset[part] += 1
                rec = meta[part][i]
                check(item.key == rec["key"] and b == rec["block"] and item.truth == rec["truth"]
                      and len(item.x) == rec["T"] and not item.extra["excluded"], "raw identity")
                if part == "test":
                    trials.append((i, item))

            def replay():
                out = []
                for i, item in trials:
                    capacity()
                    arrays = [bank[f"arr_{i}"] for bank in banks]
                    check(all(a.shape == (len(item.x), len(VOCAB)) and a.dtype == np.float32
                              for a in arrays), "handwriting shape")
                    if i in held:
                        check_regenerated(model, item, i, arrays)
                    out.append([decode(held.get(i, "outside"), a) for a in arrays])
                return out

            results.extend(batch(folder, "handwriting", si, identity, replay))
    check(offset == {"pool": 781, "val": 106, "test": 80}, "all split roles")
    full = by_kind(results)
    for kind, n in zip(KINDS, (77, 0, 0)):
        check(counts(full[kind]) == dict(commit=0, offer=n, abstain=80-n), "original guard counts")
    arms = by_kind([results[i] for i in held])
    manifest = sc.manifest_dict(
        HW, {"name": "Handwriting v2 neural controls", "weights_licence": "CC0-1.0",
             "version": model.weights_sha256[:12],
             "training_data": ["Handwriting training pool, excluding validation and last blocks"]},
        policy={"name": "Built-in guard with both offer gates"}, regime="other",
        coverage={"subset": "27/254 held out by both splits, three sessions. Separate from published RNN."},
        controls={"shuffled": "Time-permuted raw crossing counts before model normalization.",
                  "zeros": "Zero crossing counts before model normalization."},
        notes="Up to 100 extra same-block bins after writing. Track duration excludes this context. No speed claim.")
    return card(folder, "handwriting-v2", manifest, truth, arms, set(held.values()))


def preflight():
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.platform == "win32", "isolated Windows CPU")
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        check(os.environ.get(k) == "1", "single thread")
    check(all(os.environ.get(k) == "-1" for k in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES")), "device masks")
    check(Path(sc.__file__).resolve().is_relative_to(ROOT / "src"), "SDK source")
    capacity()
    for ref, files in [(BASE, [ROOT / "src/fidetype", P6 / "run.py", P6 / "results/guard-t12.json",
                               BT / "run.py", BT / "config.json", P14 / "run.py", EXP / V2,
                               ROOT / f"benchmark/results/v0.2/{ARCHIVE}.json"]), ("HEAD", CODE)]:
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            check(subprocess.check_output(["git", "ls-tree", ref, "--", rel], cwd=ROOT), "unregistered source")
            subprocess.run(["git", "diff", "--quiet", ref, "--", rel], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("willett", "t12"))
    parser.add_argument("--scratch", required=True, type=Path, help="existing private TEMP folder for this arm")
    parser.add_argument("--truth-pins", type=Path, required=True, help="private TEMP JSON with t12 and willett")
    parser.add_argument("--torch-dir", type=Path, help="verified TEMP CPU runtime for T12")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--inventory-only", action="store_true")
    mode.add_argument("--reviewed-and-coordinated", action="store_true")
    parser.add_argument("--verified-inventory-sha256", help="digest supplied by independent inventory verifier")
    args = parser.parse_args()
    preflight()
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser().resolve()
    folder = temp_path(args.scratch)
    check(folder.is_dir() and not folder.is_relative_to(root), "private output")
    inv = temp_path(folder / "inventory.json")
    if args.inventory_only:
        check(not inv.exists(), "existing inventory")
        save(inv, inventory(root, args.arm, read(temp_path(args.truth_pins))))
        print("Private inventory ready for independent verification")
        return
    h = args.verified_inventory_sha256
    check(h and re.fullmatch("[0-9a-f]{64}", h), "independent inventory digest required")
    approved = read(pinned(inv, h))
    check(approved == inventory(root, args.arm, read(temp_path(args.truth_pins))), "changed input inventory")
    track = T12 if args.arm == "t12" else HW
    truth = truth_rows(root, track, approved["truth"])
    binding = [h, *map(digest, CODE), np.__version__, sys.version]
    if track == T12:
        check(args.torch_dir is not None, "missing CPU runtime")
        report = t12(root, folder, binding, truth, args.torch_dir)
    else:
        report = hw(root, folder, binding, truth)
    save(folder / "aggregate.json", report)
    print("Aggregate ready for review in private TEMP")


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        sys.exit(f"Stopped: {exc}")
    except Exception as exc:
        import traceback

        frames = traceback.extract_tb(exc.__traceback__)
        lines = [f.lineno for f in frames if Path(f.filename).resolve() == Path(__file__).resolve()]
        sys.exit(f"Stopped: {type(exc).__name__} at runner lines {lines}")
