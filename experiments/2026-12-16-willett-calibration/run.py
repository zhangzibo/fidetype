"""Whole-block recalibration. See plan.md. No model inference or raw inputs."""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from itertools import combinations
from pathlib import Path
from runpy import run_path as _run_path
from unittest.mock import patch

if __name__ == "__main__":
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"

import numpy as np

import fidetype
import fidetype.trust as ft
from fidetype.adapters.ctc_logits import vocab_from_list
from fidetype.benchmark.safe_wpm import controls_from_sheet, guarantee_from_sheet, safe_wpm
from fidetype.eval.harness import TrustPipeline
from fidetype.lm.ngram import CharNgramLM
from fidetype.pretrained import _xbody
from fidetype.pretrained.lmreadout import LOGIT_INPUTS, LmReadout, ScoreGate, gate_from_dict, quantile_lo
from fidetype.trust import dropin
from fidetype.trust.offer_gate import OfferGate, lm_beam_direction
from fidetype.utils.binomial import clopper_pearson

_staged = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["staged"]

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "03ce019c549d0c8b7d3de0a5c6683f32bba84c2d"
REGISTRATION = "7a3270b1"
LM = "eng_tatoeba_6gram_mkn_noWillett"
VOCAB = list(_xbody.VOCAB)
ARMS = {"builtin": ("fidetype-willett-hw-v2", "2"), "lm": ("fidetype-willett-hw-v2-lm-f", "1")}
KINDS = ("real", "timeshuf", "zero", "frameshuf", "uniform")
TIMING = "neural time = 10 ms bins of the sentence window (go cue to sentence end + up to 1 s tail)"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def save(path, data):
    with _staged(path) as _tmp:
        _tmp.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf8")
    return digest(path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def structural(sizes):
    for seed in range(10000):
        p = np.random.default_rng(seed).permutation(sum(sizes))
        groups = np.empty_like(p)
        groups[p] = np.repeat(np.arange(3), sizes)
        order, *counts = dropin._group_split(p, groups, seed)
        if np.array_equal(order, p) and tuple(counts) == sizes:
            return seed, p, groups.tolist()
    raise ValueError("no structural permutation")


def allocation(rows, widths=(10, 5, 12, 19)):
    regular, small, medium, large = widths
    blocks = {}
    for i, row in enumerate(rows):
        blocks.setdefault(row["session"], []).append(i)
    by_size = {}
    for block in blocks.values():
        by_size.setdefault(len(block), []).append(block)
    require({n: len(b) for n, b in by_size.items()} == {regular: 7, small: 1, medium: 1, large: 1}, "block sizes")
    common = by_size[regular]
    return sum(common[:4] + by_size[small] + by_size[medium] + by_size[large] + common[4:], [])


def check_metadata(meta, sessions, counts):
    seen = set()
    for split, n in counts.items():
        rows = meta[split]
        require(len(rows) == n and list(dict.fromkeys(r["session"] for r in rows)) == sessions, "sessions")
        previous = (-1, -1)
        for r in rows:
            s, t = r["session"], r["trial"]
            key = r["key"]
            pos = sessions.index(s), t
            require(pos > previous and t >= 0 and key == f"{s}|sentences|{t}" and key not in seen, "trial")
            require(r["T"] > 0 and r["truth"] and set(r["truth"]) <= set(VOCAB), "metadata")
            previous = pos
            seen.add(key)
    for i, s in enumerate(sessions):
        blocks = {k: {r["block"] for r in meta[k] if r["session"] == s} for k in counts}
        val = meta["val_blocks"][str(i)]
        rest = blocks["pool"] | {val}

        def rank(b):
            return hashlib.sha256(f"fidetype-p15-08-2026-11-19|val|{i}|{b}".encode()).hexdigest()

        require(blocks["val"] == {val} and val not in blocks["pool"] and min(rest, key=rank) == val, "val")
        if "test" in counts:
            last = meta["test_blocks"][str(i)]
            require(blocks["test"] == {last} and last > max(rest), "test block")


class Files:
    def __init__(self, root):
        self.root = root
        self.hashes = {}
        self.frozen = False

    def file(self, name):
        require(self.frozen or not name.startswith("lp_test_"), "test before freeze")
        path = self.root / name
        require(path.resolve().parent == self.root.resolve(), "unexpected file location")
        h = digest(path)
        require(self.hashes.setdefault(name, h) == h, "changed input")
        return path

    def arrays(self, split, kind, rows):
        with np.load(self.file(f"lp_{split}_{kind}.npz"), allow_pickle=False) as z:
            require(sorted(z.files) == sorted(f"arr_{i}" for i in range(len(rows))), "array indices")
            for i, r in enumerate(rows):
                x = z[f"arr_{i}"]
                require(x.dtype == np.float32 and x.shape == (r["T"], len(VOCAB)), "score shape")
                require(np.isfinite(x).all() and np.max(abs(np.exp(x.astype(float)).sum(1) - 1)) <= .001,
                        "log probabilities")
                yield x


def provenance(files, manifest):
    by_role = {f["role"]: f for f in manifest["files"]}
    require(read(files.file("export.json"))["weights_sha256"] == by_role["weights"]["sha256"], "export")
    require(read(files.file("lp.json"))["split_equal_p15_08"] is True, "split")
    report = read(files.file("lm-report.json"))
    require(report["pass"] and report["LM0"]["pass"] and report["LMc"]["pass"]
            and report["LMa_exact_in_lm_text"] == report["LMb_containment_in_lm_text"] == 0, "LM checks")
    name = LM + ".npz"
    require(manifest["readouts"]["lm"]["lm_file"] == by_role["text"]["name"] == name, "LM name")
    path = files.file(name)
    require(report["sha256"] == by_role["text"]["sha256"] == files.hashes[name], "LM digest")
    return path


def fit_gate(xs, ts, positions, extra):
    real, null = ([a[i].astype(float) for i in positions] for a in (xs, ts))
    gate = ScoreGate.fit("logit", real, .01, null=null)
    scores = [gate.score(x) for x in null]
    expected = {(d, i) for d in range(1, 11) for i in range(len(xs))}
    for row in extra:
        key = row["d"], row["i"]
        require(key in expected, "draw index")
        expected.remove(key)
        z = np.array([row[k] for k in LOGIT_INPUTS])
        require(np.isfinite(z).all(), "draw features")
        if row["i"] in positions:
            scores.append(float(gate.intercept + np.dot(gate.coef, (z - gate.mean) / gate.scale)))
    require(not expected and len(scores) == 11 * len(real), "missing draws")
    lo, _ = quantile_lo([gate.score(x) for x in real], scores, q=.03, null_q=.99)
    return gate.with_lo(lo)


def select(xs, indices):
    return [xs[i] for i in indices]


def calibrate(arm, xs, texts, ts, vocab, decode, structure, sizes):
    """Observe actual group order and harness slices without changing the SDK."""
    seed, p, groups = structure
    fit, grid, ltt = sizes
    split_fn, fit_fn = dropin._group_split, TrustPipeline.fit
    policy_fn, risk_fn = TrustPipeline._fit_policy, TrustPipeline.calibrate_commit
    observed = {}

    def split(*args):
        result = split_fn(*args)
        require(np.array_equal(result[0], p) and result[1:] == sizes, "group permutation")
        observed["order"] = True
        return result

    def train(pipe, train_rows, val_rows):
        require(len(train_rows) == fit and len(val_rows) == grid + ltt, "fit partition")
        observed["val"] = list(map(id, val_rows))
        return fit_fn(pipe, train_rows, val_rows)

    def policy(pipe, rows):
        observed["grid"] = list(map(id, rows))
        return policy_fn(pipe, rows)

    def risk(pipe, rows):
        observed["ltt"] = list(map(id, rows))
        result = risk_fn(pipe, rows)
        observed["bound"] = result.bound
        return result

    name, version = ARMS[arm]
    with (patch.object(dropin, "_group_split", split), patch.object(TrustPipeline, "fit", train),
          patch.object(TrustPipeline, "_fit_policy", policy), patch.object(TrustPipeline, "calibrate_commit", risk)):
        try:
            return ft.calibrate(xs, texts, alpha=.05, delta=.1, input_kind="logits", vocab=vocab,
                                blank=0, input_scale="log_probs", frame_period=.01, null_inputs=ts,
                                decoder_name=name, decoder_version=version, modality="intracortical",
                                name=f"p14-133-{arm}", seed=seed, groups=groups, audit_text=False,
                                language="en", null_trials=300, decode_fn=decode)
        except ft.NullControlError as exc:
            exc.study_bound = observed["bound"]
            raise
        finally:
            if sys.exc_info()[0] in (None, ft.NullControlError):
                require(observed["order"] and observed["grid"] == observed["val"][:grid]
                        and observed["ltt"] == observed["val"][grid:], "harness partition")


def suppress_only(before, after):
    require(before == after or (before, after) == ("offer", "withhold"), "gate changed decision")


def recheck(g, xs, ts, ltt):
    # Trace the actual recheck inputs. Replay every control ungated, even when totals agree.
    decide, gates = g._decide_quiet, g.offer_gates
    seen = []

    def traced(x, input_scale=None):
        if len(seen) < len(ltt):
            require(x is xs[ltt[len(seen)]], "recheck membership")
        seen.append(None)
        g.set_offer_gate([])
        try:
            before = decide(x, input_scale).action
        finally:
            g.set_offer_gate(gates)
        result = decide(x, input_scale)
        suppress_only(before, result.action)
        return result

    with patch.object(g, "_decide_quiet", traced):
        result = ft.recheck_offer_control(g, xs, null_inputs=ts)
    require(len(seen) == len(ltt) + 600 + len(ts), "recheck length")
    return result


def candidate(arm, xs, texts, ts, vocab, make_readout, structure, sizes, scratch):
    seed, p, _ = structure
    s, ltt = p[:-sizes[2]], p[-sizes[2]:]
    ro = make_readout()
    decode = ro.decode_fn() if arm == "lm" else None
    try:
        g = calibrate(arm, xs, texts, ts, vocab, decode, structure, sizes)
    except ft.NullControlError as exc:
        bound = getattr(exc, "study_bound", None)
        return None, {"status": "refused", "controls": [c.to_dict() for c in exc.report],
                      "sheet": exc.sheet.to_dict() if exc.sheet else None,
                      "bound": bound if bound is not None and math.isfinite(bound) else None,
                      "rules": {"R-cal": False}, "pool": None, "test": None, "package_predicate": False}
    sh = g.sheet
    require(sh.seed == seed and (sh.n_fit, sh.n_policy, sh.n_ltt) == sizes, "sheet split")
    require({c.name: c.n for c in sh.controls} == {"uniform": 300, "shuffled": 300, "user": len(ts)}
            and sh.null_max_commit_rate == .05, "controls")
    rules = {"R-cal": all(c.passed for c in sh.controls)}
    rec = {"status": "no S offers", "rules": rules, "sheet": sh.to_dict(), "config_id": g.config_id,
           "risk_control": g.config.to_dict()["risk_control"], "pool": None, "test": None,
           "package_predicate": False}
    coherence = []
    g.collect_offer_features = True
    for i in s:
        if g._decide_quiet(xs[i]).action == "offer":
            coherence.append(float(g.last_offer_features["coherence"]))
    g.collect_offer_features = False
    if not coherence:
        rules["R-S"] = False
        return None, rec
    require(np.isfinite(coherence).all(), "coherence")
    coh = OfferGate("coherence", min(coherence))
    g.set_offer_gate([coh])
    controls = dropin._run_controls(g, select(xs, s), "logits", np.random.default_rng(5454),
                                    300, .05, select(ts, s))
    rec["S"] = dropin.offer_control(len(s), len(coherence), controls, rate=.05)
    rec["S"]["basis"] = "fit plus grid, coherence alone"
    rules["R-S"] = rec["S"]["passed"]
    gates = [coh, OfferGate("lm_beam_direction", 0., lm_name=LM, readout=ro)]
    g.set_offer_gate(gates)
    path = scratch / f"{arm}.json"
    with _staged(path) as _tmp:
        g.save(_tmp)
    restored = make_readout()
    h = ft.load(path, offer_gate=False, audit_text=False,
                decode_fn=restored.decode_fn() if arm == "lm" else None)
    a, b = read(path)["offer_gate"]
    h.set_offer_gate([OfferGate.from_dict(a), OfferGate.from_dict(b, readout=restored)])
    require(h.guard_id == g.guard_id, "guard identity")
    commits = wrong = 0
    for i in p:
        g.set_offer_gate([])
        before = g._decide_quiet(xs[i])
        g.set_offer_gate(gates)
        after = g._decide_quiet(xs[i])
        replay = h._decide_quiet(xs[i])
        suppress_only(before.action, after.action)
        require(after.action == replay.action, "reload action")
        if i in ltt and replay.action == "commit":
            commits += 1
            wrong += int(not h.is_right(replay, texts[i]))
    require((commits, wrong) == (sh.ltt_commits, sh.ltt_wrong_commits), "LTT counts")
    oc = recheck(h, xs, ts, ltt)
    rules["R-OC"] = oc["passed"] and oc["commits_match_sheet"]
    rec.update(status="frozen", guard_id=h.guard_id, sha256=digest(path), tau=min(coherence),
               recheck=oc, ltt={"n": len(ltt), "commits": commits, "wrong": wrong})
    return (h, restored), rec


def pool_check(g, ro, stream, rules):
    gates = g.offer_gates
    removed = reversed_offers = n = 0
    max_coh = max_direction = 0.
    changes_ok = True
    for x in stream:
        n += 1
        values = []
        for rev, z in enumerate((x, np.ascontiguousarray(x[::-1]))):
            g.set_offer_gate(gates[:1])
            g.collect_offer_features = True
            before = g._decide_quiet(z).action
            c = float(g.last_offer_features["coherence"])
            g.collect_offer_features = False
            v = float(lm_beam_direction(g._last_lp, ro))
            require(math.isfinite(c) and math.isfinite(v), "pool scores")
            values.append((c, v))
            g.set_offer_gate(gates)
            after = g._decide_quiet(z).action
            expected = "withhold" if before == "offer" and v < 0 else before
            changes_ok &= after == expected
            if rev:
                reversed_offers += after == "offer"
            else:
                removed += before == "offer" and after != "offer"
        (c, v), (cr, vr) = values
        max_coh = max(max_coh, abs(c - cr))
        max_direction = max(max_direction, abs(v + vr))
    rules["R-P1"] = reversed_offers <= n // 20
    rules["R-P2"] = removed <= n // 20
    rules["R-C"] = changes_ok and max(max_coh, max_direction) <= 1e-9
    return dict(n=n, reverse_offers=reversed_offers, removed=removed, max_coherence_change=max_coh,
                max_antisymmetry_error=max_direction, changes_ok=changes_ok)


def stimulus(cache, kind, i):
    if kind in KINDS[:3]:
        return cache[kind][i]
    lp = cache["real"][i]
    h = hashlib.sha256(f"p14-41|0|test|{i}|{kind}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(h[:8], "little"))
    if kind == "frameshuf":
        return lp[rng.permutation(len(lp))]
    require(kind == "uniform", "control kind")
    z = np.full(lp.shape, -math.log(lp.shape[1])) + .05 * rng.standard_normal(lp.shape)
    return (z - np.log(np.exp(z).sum(1, keepdims=True))).astype(np.float32)


def evaluate(g, lm, rows, cache, rules):
    n = len(rows)
    limit = n // 20
    table, emitted = {}, {}
    cm, right = [], []
    gates = g.offer_gates
    for kind in KINDS:
        counts = Counter()
        for i, row in enumerate(rows):
            x = stimulus(cache, kind, i)
            g.set_offer_gate([])
            before = g._decide_quiet(x).action
            g.set_offer_gate(gates)
            result = g._decide_quiet(x)
            suppress_only(before, result.action)
            counts[result.action] += 1
            counts["removed"] += before != result.action
            if lm is not None:
                counts["emissions"] += bool(lm.text(x))
            if kind == "real":
                cm.append(result.action == "commit")
                right.append(bool(cm[-1] and g.is_right(result, row["truth"])))
        if lm is not None:
            emitted[kind] = counts["emissions"]
        table[kind] = dict(n=n, commits=counts["commit"], offers=counts["offer"],
                           withholds=counts["withhold"], removed=counts["removed"],
                           wrong=counts["commit"] - (sum(right) if kind == "real" else 0))
    real, frame = table["real"], table["frameshuf"]
    control = dropin.ControlResult("shuffled", "frame shuffle", n, frame["commits"], limit, frame["offers"])
    oc = dropin.offer_control(n, real["offers"], [control], rate=.05)
    oc["basis"] = "final test"
    bounded = ("timeshuf", "zero", "uniform")
    rules["R-null"] = all(table[k]["commits"] <= limit for k in KINDS[1:])
    rules["R-off"] = (oc["passed"] and all(table[k]["offers"] <= limit for k in bounded)
                      and (any(cm) or real["removed"] <= limit))
    if lm is not None:
        rules["R-gate"] = n - emitted["real"] <= limit and all(emitted[k] <= limit for k in bounded)
    wpm = safe_wpm(cm, right, [len(r["truth"].split()) for r in rows], [len(r["truth"]) for r in rows],
                   [r["T"] * .01 for r in rows], guarantee=guarantee_from_sheet(g.sheet),
                   controls=controls_from_sheet(g.sheet), timing=TIMING, B=2000, seed=0, metric_version="0.1")
    wrong, commits = real["wrong"], real["commits"]
    return dict(counts=table, lm_emissions=emitted, frame_rule=oc, safe_wpm=wpm, above_alpha=wrong > limit,
                errors_per_trial=wrong / n, errors_per_commit=wrong / commits if commits else None,
                trial_ci=clopper_pearson(wrong, n, ndigits=None),
                commit_ci=clopper_pearson(wrong, commits, ndigits=None) if commits else None)


def overlaps(meta, order, sizes):
    fit, grid, _ = sizes
    roles = {"pool": meta["pool"], "test": meta["test"], "fit": select(meta["val"], order[:fit]),
             "grid": select(meta["val"], order[fit:fit + grid]), "ltt": select(meta["val"], order[fit + grid:])}
    prompts = {k: {" ".join(r["truth"].split()) for r in rows} for k, rows in roles.items()}
    return {f"{a}/{b}": len(prompts[a] & prompts[b]) for a, b in combinations(roles, 2)}


def study(files, scratch, manifest, stage):
    sizes = (30, 27, 49)
    structure = structural(sizes)
    seed, p, groups = structure
    lm_path = provenance(files, manifest)
    meta = read(files.file("items.json"))
    sessions = manifest["architecture"]["sessions"]
    require(len(sessions) == 10 and meta["split_equal_p15_08"] is True, "metadata provenance")
    counts = {"pool": 781, "val": sum(sizes)}
    check_metadata(meta, sessions, counts)
    order = allocation(meta["val"])
    slots = select(order, np.argsort(p))
    require(select(slots, p) == order, "slot mapping")
    split_hash = save(scratch / "split.json", dict(seed=seed, slots=slots, groups=groups))
    stage("C5")
    val = meta["val"]
    xs, ts = [list(files.arrays("val", kind, val)) for kind in KINDS[:2]]
    with files.file("val_ts_extra_features.jsonl").open(encoding="utf8") as stream:
        gate = fit_gate(xs, ts, order[:-sizes[-1]], map(json.loads, stream))
    gate_file = scratch / "C5.json"
    gate_hash = save(gate_file, gate.to_dict())
    lm = CharNgramLM.load(lm_path)
    settings = manifest["readouts"]["lm"]["settings"]

    def readout():
        require(digest(gate_file) == gate_hash, "C5 changed")
        return LmReadout(VOCAB, lm, settings, gate_from_dict(read(gate_file)), blank=0)

    vocab = vocab_from_list(VOCAB, blank=0, vocab_type="char", vocab_id=manifest["output"]["vocab_id"])
    inputs = [select(z, slots) for z in (xs, [r["truth"] for r in val], ts)]
    guards, records = {}, {}
    report = dict(registration=REGISTRATION, sdk=PIN, seed=seed, split_sha256=split_hash,
                  gate_sha256=gate_hash, arms=records, hashes=files.hashes, packaged=False)
    for arm in ARMS:
        stage("calibration " + arm)
        guards[arm], records[arm] = candidate(arm, *inputs, vocab, readout, structure, sizes, scratch)
        save(scratch / f"{arm}-calibration.json", records[arm])
    report["freeze_sha256"] = save(scratch / "freeze.json", report)
    files.frozen = True
    stage("alignment")
    check_metadata(meta, sessions, dict(counts, test=80))
    report["shared_distinct_prompts"] = overlaps(meta, order, sizes)
    for arm, pair in guards.items():
        if pair is None:
            continue
        g, ro = pair
        rec = records[arm]
        stage("pool " + arm)
        rec["pool"] = pool_check(g, ro, files.arrays("pool", "real", meta["pool"]), rec["rules"])
        save(scratch / f"{arm}-pool.json", rec["pool"])
    if any(guards.values()):
        stage("test inputs")
        cache = {k: list(files.arrays("test", k, meta["test"])) for k in KINDS[:3]}
        for arm, pair in guards.items():
            if pair is None:
                continue
            stage("test " + arm)
            g, ro = pair
            rec = records[arm]
            result = evaluate(g, ro if arm == "lm" else None, meta["test"], cache, rec["rules"])
            rec["test"] = result
            rec["package_predicate"] = bool(all(rec["rules"].values()) and g.sheet.feasible
                                            and result["counts"]["real"]["commits"] > 0
                                            and (result["safe_wpm"]["value"] or 0) > 0)
            save(scratch / f"{arm}-evaluation.json", rec)
    report["commit_side_exercised"] = any(r["test"] and r["test"]["counts"]["real"]["commits"]
                                          for r in records.values())
    stage("aggregation")
    save(scratch / "summary.json", report)


def budget():
    if sys.platform == "win32":
        import ctypes as ct
        counters = (ct.c_size_t * 12)()
        kernel = ct.WinDLL("kernel32")
        fn = kernel.K32GetProcessMemoryInfo
        require(fn(ct.c_void_p(-1), ct.byref(counters), ct.sizeof(counters)), "memory check")
        peak = counters[1]  # Two DWORDs precede PeakWorkingSetSize on 64-bit Windows.
        require(ct.sizeof(ct.c_size_t) == 8, "64-bit Windows required")
        state = (ct.c_uint64 * 8)()
        state[0] = ct.sizeof(state)
        require(kernel.GlobalMemoryStatusEx(ct.byref(state)) and state[2] > 2.5 * 2**30, "RAM pressure")
    else:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    require(peak < 4 * 2**30 and time.process_time() < 36000, "resource limit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation-reviewed", action="store_true", required=True,
                        help="Attest that independent review passed for this implementation")
    parser.parse_args()
    require(sys.flags.isolated and os.environ.get("OMP_NUM_THREADS") == "1"
            and all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")),
            "isolated CPU environment required")
    require(Path(fidetype.__file__).resolve().parent == ROOT / "src/fidetype", "SDK path")
    for args in (["merge-base", "--is-ancestor", REGISTRATION, "HEAD"],
                 ["diff", "--quiet", REGISTRATION, "--", str(HERE / "plan.md")],
                 ["diff", "--quiet", PIN, "--", "src/fidetype", "experiments/2026-11-29-p14-65-willett-hw-v2/run.py"]):
        subprocess.run(["git", *args], cwd=ROOT, check=True)
    budget()
    root = Path(os.environ.get("FIDETYPE_BCI_DATA", "").strip() or "~/bci-data").expanduser().resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    require(not any(temp.is_relative_to(base) for base in (ROOT, root)), "scratch location")
    scratch = Path(tempfile.mkdtemp(prefix="whole-block-", dir=temp))
    print("Private scratch", scratch.name, flush=True)

    def stage(label):
        save(scratch / "stage.json", dict(stage=label, cpu_seconds=time.process_time()))
        budget()

    original = dropin.TrustGuard._decide_quiet

    def checked(*args, **kwargs):
        budget()
        return original(*args, **kwargs)

    stage("provenance")
    manifest = read(ROOT / "src/fidetype/pretrained/manifests/willett-hw-v2.json")
    with patch.object(dropin.TrustGuard, "_decide_quiet", checked):
        study(Files(root / "derived/p14-65"), scratch, manifest, stage)
    stage("complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"Stopped ({type(exc).__name__}). Check the last private stage record.") from None
