"""Adapters for the original trust and F2 methods. Keep model outputs in RAM."""
import atexit
from collections import Counter
from contextlib import nullcontext
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace
from unittest.mock import patch

from inputs import EXP, PREP, read, require

COMMON = EXP / "2026-11-17-trust-reruns-m4-13/common.py"
RUNNERS = dict(bt="2026-11-10-b2t25-trust", replay="2026-11-16-p14-03-replay-validation",
               previous="2026-11-17-p14-21-edit8-rows", precision="2026-11-16-p5-02-precision",
               updates="2026-11-17-p15-03-f1-m4-13", f="2026-11-16-f2-e3-llm-grounding",
               h="2026-11-16-p15-06-halluc-bound", b="2026-11-16-p15-07-halluc-bench",
               variant="2026-11-17-f2-m4-13")


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def noop(*args, **kwargs):
    pass


def original():
    # Some old modules create directories or change BLAS settings on import.
    # Use an isolated copy of the environment and suppress their mkdir calls.
    with patch.object(os, "environ", dict(os.environ)), patch.object(Path, "mkdir", noop):
        k = module("common", COMMON)
        atexit.unregister(k._report_peak)
        t = module("edit8_t15", PREP / "t15.py")
        scripts = {}
        for key, folder in RUNNERS.items():
            m = module("edit8_" + key, EXP / folder / "run.py")
            m.log = noop
            scripts[key] = m
    require(not k.is_dry() and not scripts["variant"].STUB and scripts["f"].NULL_TRIALS == 300,
            "smoke overrides forbidden")
    return SimpleNamespace(k=k, t=t, **scripts)


def decoder(bt, edit):
    best = bt.load_json("tune.json")["best"]
    require((best["lm_weight"], best["edit_penalty"], best["word_bonus"]) == (1, 12, 3)
            and edit in (8, 12), "word point")
    # No fallback to building counts from a sentence corpus.
    counts = Counter(read(Path(bt.CONFIG["word_counts_cache"])))
    with patch.object(bt, "word_counts", lambda: counts):
        d = bt.Decoders([], dict(lm_weight=1., edit_penalty=float(edit), word_bonus=3.))
    require((d.wdec.lm_weight, d.wdec.edit_penalty, d.wdec.word_bonus) == (1, edit, 3), "decoder")
    return d


def staged(path):
    return nullcontext(path if path.name.startswith("guard-") else SimpleNamespace(write_text=noop))


def precision(r, dec, data, scratch):
    p = r.precision
    p.OWN, p._staged = scratch, staged
    cal, held = data["m4-13"]
    split = dict(calibration="val_select (even-index val trials), m4-13 log-probs",
                 held_out="val_eval (odd-index val trials), m4-13 log-probs")
    cpm = r.bt.load_json("prep.json")["speech_rate_125k"]["chars_per_min"]
    adapter = SimpleNamespace(data_t15=lambda: (cal[:3], held[:3], dec, cpm, split),
                              data_t12=None, make_decode_fn=r.replay.make_decode_fn)
    return p.run_set("t15", adapter)


def updates(r, dec, data, scratch, step):
    u = r.updates
    u.OWN = scratch
    with patch.object(u.K, "load_t15", lambda source, **kw: data[source]):
        challengers = u.load_decoders()
    fn = r.replay.make_decode_fn(dec)

    def one(seed, user):
        ledger, verify = u.ProvenanceLedger(), u.verify
        with patch.object(u, "ProvenanceLedger", lambda path: ledger), \
                patch.object(u, "verify", lambda path, **kw: verify(ledger.entries, **kw)):
            row = u.run_one(seed, user, challengers, fn)
        require(row["ledger_verify_ok"] and row["every_proposal_decided"]
                and row["guard_unchanged_on_reject"], "update invariant")
        return row

    return {f"s{s}-{user}": step(f"s{s}-{user}", lambda: one(s, user))
            for s in (0, 1) for user in u.USERS}


class Memo(dict):
    flush = noop

    @property
    def new(self):
        return len(self)


def language(f):
    from fidetype.lm.llm import LlamaCppLLM
    cfg = f.CFG["llm"]
    llm = LlamaCppLLM(cfg["path"], n_threads=1, n_gpu_layers=0, n_ctx=cfg["n_ctx"],
                     seed=f.SEED, max_tokens=cfg["max_tokens"])
    return f.CachedScorer(llm, Memo()), f.CachedRewriter(llm, Memo())


class GuardFiles:
    """Only guards go to fresh scratch. Both dependent stages use our RAM n-best."""
    def __init__(self, root):
        self.root = root

    def __truediv__(self, name):
        if name.startswith("trials-"):
            return SimpleNamespace(write_text=noop)
        if name == "base-nbest-t15.pkl":
            return SimpleNamespace(exists=lambda: False, read_bytes=lambda: pickle.dumps({}))
        require(name.startswith("guard-"), "unexpected output")
        return self.root / name


def top(items):
    return items[0]["text"] if items else ""


def measured(pipe, evaluate, refs, f, previous):
    """Observe the held-out top read in run_arm without changing a guard's input."""
    old, current, base = [], [], []
    apply, run = pipe.grounding.apply, pipe.run
    first = None

    def observe(items, *args, **kwargs):
        nonlocal first
        first = top(items)
        return apply(items, *args, **kwargs)

    class Last(dict):
        def __getitem__(self, key):
            value = super().__getitem__(key)
            if key == "items":
                current.append(top(value))
                old.append(first if first is not None and value else top(value))
                base.append(top(self["base"]))
            return value

    def track(*args, **kwargs):
        nonlocal first
        first = None
        result = run(*args, **kwargs)
        pipe.last = Last(pipe.last)
        return result

    with patch.object(pipe.grounding, "apply", observe), patch.object(pipe, "run", track):
        row = evaluate()
    require(row["status"] == "ok" and len(old) == len(refs)
            and f.wer(refs, current) == row["wer"], "arm refusal or top-1 accounting")
    row.update(sorted_wer=row["wer"], sorted_sentence_acc=row["sentence_acc"],
               wer=f.wer(refs, old), sentence_acc=sum(a == b for a, b in zip(old, refs)) / len(refs),
               wer_half_width=previous.hw_ratio([f.word_errors(a, b) for a, b in zip(refs, current)],
                                                [len(t.split()) for t in refs]))
    if "top1_changed_vs_base" in row:
        row["top1_changed_vs_base"] = sum(a != b for a, b in zip(old, base))
    return row


def cards(b, pipe, ids, held, controls, scratch):
    # Keep the original saved guards, grounding settings and fluency threshold
    # in both conditions. Refill missing pure model outputs through this decoder.
    hb = b.HB
    baseline = read(b.OUT / "results.json")["t15"]
    p5 = read(EXP / RUNNERS["f"] / "results/results-t15.json")
    with patch.object(b, "P5_ROOT", GuardFiles(scratch)), patch.object(b, "P6_ROOT", scratch):
        frozen = b.FrozenPipeline("t15", pipe.dec.lex, p5, pipe.scorer)
    frozen.base_nbest = pipe.base_nbest
    results = {}
    for name in b.SYSTEMS:
        records, ident = b.run_system("t15", name, frozen, ids, *held[:2], controls)
        require(ident == baseline["systems"][name]["guard_config_id"], "saved guard identity")
        pipe.scorer.score([" ".join(v.text.split()) for v in records if v.committed and v.text])
        table = hb.TableFluency(pipe.scorer.store, p5["prep"]["fluent_logp_per_word"],
                                name="Qwen2.5-1.5B-Instruct Q4_K_M (P15-05/06 cache)")
        results[name] = {}
        for mode, fl in (("llm", table), ("conservative", hb.ConservativeFluency())):
            outcomes = hb.to_outcomes(records, fl, dataset=baseline["dataset"], system=name,
                                      meta=dict(guard_config_id=ident, seed=b.SEED))
            results[name][mode] = hb.score_outcomes(outcomes, protocol="0.1", alpha_wrong=.05, alpha_fluent=.01)
        require(not table.missing, "fluency coverage")
    return results


def f2(r, source, dec, data, ids, controls, scratch, step):
    f, h = r.f, r.h
    cal, held = (row[:3] for row in data[source])
    f.OWN = GuardFiles(scratch)
    sc, rw = language(f)
    pipe = f.Pipeline("t15", dec, sc, rw)
    pipe.save_base = noop
    p5 = dict(arms={}, prep=step("prep", lambda: f.stage_prep("t15", pipe, cal)))
    pipe.fluent_thr = p5["prep"]["fluent_logp_per_word"]

    def primary(name, path):
        row = measured(pipe, lambda: f.run_arm("t15", pipe, name, f.ARMS[name], cal, held, f.CFG["alpha"]),
                       held[1], f, r.previous)
        if name != "A0_ngram":
            row["frame_temperature_matches_ground_prep"] = abs(row["frame_temperature"] - pipe.frame_T) < 1e-9
        return dict(row=row, guard=read(path))

    for name in ["A0_ngram"] + [a for a in f.ARMS if a != "A0_ngram"]:
        guard = scratch / f"guard-t15-{name}.json"
        result = step("p5-" + name, lambda: primary(name, guard))
        p5["arms"][name] = result["row"]
        if not guard.exists():
            guard.write_bytes(json.dumps(result["guard"]).encode())
        if name == "A0_ngram":
            temp = result["row"]["frame_temperature"]
            gp = step("ground", lambda: f.stage_ground_prep("t15", pipe, cal, temp))
            p5["ground_prep"] = gp
            pipe.grounding.tau, pipe.lam, pipe.frame_T = gp["tau"], gp["llm_weight"], gp["frame_temperature"]

    h.SET, h.SRC, h.OWN, h.P5RES, h._staged = "t15", f.OWN, scratch, p5, staged
    hp = h.Pipeline(dec, sc, rw)
    hp.base_nbest, hp.save_extra = pipe.base_nbest, noop
    names = h.CFG["arms_primary"] + h.CFG["arms_secondary"]
    if source == "m4-13":
        names += [a + "@single" for a in h.CFG["arms_primary"]]
    with patch.object(h, "calibrate_arm", h.calibrate_arm), patch.object(h, "set_data", h.set_data):
        # Install the original V-single adapter once, with no legacy I/O.
        r.variant.patch_p15_06(h, "t15", f.OWN, scratch, None, "")
        arms = {name: step("p6-" + name, lambda: measured(
            hp, lambda: h.run_arm(hp, name, cal, held), held[1], f, r.previous)) for name in names}
    out = {"p15-05": p5, "p15-06": {"arms": arms}}
    if source == "m4-12":
        out["p15-07"] = step("cards", lambda: cards(r.b, pipe, ids, held, controls, scratch))
    return out
