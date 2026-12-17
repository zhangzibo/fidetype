"""Full calibration rank test. Private checkpoints, aggregate stdout. See plan.md."""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import itertools
import json
import math
import os
import pickle
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DER = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "derived"
POOL = DER / "pooled-guard-check"
SNAP = POOL / "src-8dde818"
OLD = DER / "cal-scores-label-nulls/e2q-groupctl"
ARMS = {"S": 1, "SL": 2}
TOTALS = {"S": [448, 333, 298], "SL": [503, 398, 332]}
SEEDS = range(1, 21)
GROUPS = range(1, 501)
LTT = tuple(np.random.default_rng(0).permutation(1224)[765:].tolist())


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(f):
    return json.loads(f.read_bytes())


def write(f, data):
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, allow_nan=False), encoding="utf8")
    tmp.replace(f)


def rank(real, groups):
    check(len(real) == 20 and len(groups) == 500 and all(len(g) == 20 for g in groups), "incomplete rank")
    check(all(type(v) is int and 0 <= v <= 459 for row in [real, *groups] for v in row), "invalid count")
    totals = np.array([sum(g) for g in groups])
    above = int(sum(totals > sum(real)))
    ties = int(sum(totals == sum(real)))
    num = 1 + above + ties
    return dict(real_mean=sum(real) / 20, random_mean=float(totals.mean() / 20),
                random_p5_p95=np.percentile(totals / 20, [5, 95]).tolist(),
                above=above, ties=ties, numerator=num, denominator=501, p=num / 501,
                identity=num / 501 < .01)


def source(ref, folder):
    return subprocess.check_output(["git", "show", f"{ref}:experiments/{folder}/run.py"], cwd=ROOT)


def definitions():
    # Only the producer's pure permutation functions and E2Q.calibrate.
    # Its module-level setup would clear the CPU masks.
    tree = ast.parse(source("d6b93e4", "2026-11-25-pooled-guard-check"))
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "E2Q")
    body = [x for x in tree.body + cls.body if isinstance(x, ast.FunctionDef)
            and x.name in ("null_labels", "build_texts", "same", "calibrate", "derangement")]
    ctl = ast.parse(source("d6b93e4", "2026-11-30-cal-scores-label-nulls"))
    body += [x for x in ctl.body if isinstance(x, ast.FunctionDef) and x.name == "shuffled_groups"]
    tree.body = body
    env = {"np": np}
    exec(compile(tree, "historical", "exec"), env)
    return SimpleNamespace(**env)


def snapshot():
    check("fidetype" not in sys.modules, "must start in an isolated process")
    files = subprocess.check_output(["git", "ls-tree", "-r", "8dde818", "src/fidetype"], cwd=ROOT)
    expected = {}
    for line in files.decode().splitlines():
        meta, path = line.split("\t")
        if path.endswith(".py"):
            expected[SNAP / path[4:]] = meta.split()[2]
    check(set(expected) == set((SNAP / "fidetype").rglob("*.py")), "snapshot inventory differs")
    for f, digest in expected.items():
        data = f.read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == digest,
              "snapshot hash mismatch")
    sys.path.insert(0, str(SNAP))
    from fidetype.trust import dropin
    check(Path(dropin.__file__).resolve().is_relative_to(SNAP.resolve()), "wrong SDK")


def grid_fit(pipe, items):
    """Grid outcomes depend only on action and candidates for this one-attempt user."""
    from fidetype.trust.policy import DEFAULT_GRID, DecisionPolicy, PolicyConfig, fit_thresholds
    from fidetype.eval.ewpm import correct_words_strict

    cfg = pipe.config
    base = cfg.policy_config or PolicyConfig()
    check(cfg.max_attempts == 1 and cfg.use_guard and cfg.grid is None and not cfg.offer_words
          and not base.offer_words and base.commit_max_set is None, "unsupported grid")
    cache = {}
    rows = []

    def simulate(**kw):
        policy = DecisionPolicy(replace(base, **kw))
        out = pipe.run_items(items, policy, cache)
        rows.append([(r.time_s, correct_words_strict(r), r.wrong_commit, r.silent_error) for r in out])
        return len(rows) - 1

    abstain = simulate(commit_p=math.inf, abstain_risk=0., offer_max_k=0, final_fallback="abstain")
    commit = simulate(commit_p=0., abstain_risk=math.inf, commit_max_risk=1.)
    fallback = {(k, f): simulate(commit_p=math.inf, abstain_risk=math.inf, offer_max_k=k, final_fallback=f)
                for k in DEFAULT_GRID["offer_max_k"] for f in DEFAULT_GRID["final_fallback"]}
    inputs = [cache[id(it), 0].inputs for it in items]
    risk = np.array([x.guard_risk for x in inputs])
    p = np.array([x.p_top1 for x in inputs])
    check(np.all((0 <= risk) & (risk <= 1) & (0 <= p) & (p <= 1)), "invalid policy inputs")
    # Empty n-best abstains in every simulated row, including the forced commit.
    configs = list(itertools.product(*DEFAULT_GRID.values()))
    check(list(DEFAULT_GRID) == ["commit_p", "commit_max_risk", "offer_max_k", "abstain_risk", "final_fallback"]
          and len(configs) == 1980, "grid changed")
    col = lambda j: np.array([v[j] for v in configs])[:, None]
    other = np.array([fallback[k, f] for _, _, k, _, f in configs])[:, None]
    action = np.where(risk >= col(3), abstain, np.where((p >= col(0)) & (risk <= col(1)), commit, other))
    idx = (action, np.arange(len(items)))
    ts, words, wrong, silent = np.asarray(rows).transpose(2, 0, 1)
    seconds = [sum(row.tolist()) for row in ts[idx]]
    w = words[idx].sum(axis=1)
    errors = wrong[idx].mean(axis=1)
    quiet = silent[idx].mean(axis=1)
    metrics = iter(dict(ewpm=60 * int(w[i]) / t if t > 0 else 0.,
                        wrong_commit_rate=float(errors[i]), silent_error_rate=float(quiet[i]))
                   for i, t in enumerate(seconds))
    result = fit_thresholds(lambda pc: next(metrics), DEFAULT_GRID, cfg.max_wrong_commit,
                            base=base, max_silent_error=cfg.max_silent_error)
    pipe.policy = DecisionPolicy(result.config)
    from dataclasses import asdict
    pipe.fit_report.update(policy_config=asdict(result.config), policy_fit_feasible=result.feasible,
                           val_ewpm=result.metrics["ewpm"], val_wrong_commit_rate=result.metrics["wrong_commit_rate"])


class Invariants:
    """Per-process cache. Only inputs, streams and pre-calibration decodes survive a draw."""

    def __init__(self):
        self.streams = {}
        self.nbest = {}
        self.nulls = []
        self.templates = None

    def controls(self, guard, inputs, kind, rng, n_trials, rate, null_inputs):
        check(kind == "logits" and n_trials == len(null_inputs) == 300 and rate == .05, "control design")
        if self.templates is None:
            # Materialize the exact uniform, shuffled and user draws once in SDK order.
            def capture(x, input_scale=None):
                self.nulls.append(self.original(guard._codec, x, input_scale))
                return SimpleNamespace(action="withhold")

            self.templates = self.generate(SimpleNamespace(_codec=guard._codec, _decide_quiet=capture),
                                           inputs, kind, rng, n_trials, rate, null_inputs)
        check(len(self.nulls) == 900, "control count")
        out = []
        self.flags = {}
        for i, template in enumerate(self.templates):
            actions = [guard._result(*guard._final_gated(st)).action for st in self.nulls[i*300:(i+1)*300]]
            flags = "".join({"commit": "C", "offer": "O", "withhold": "-"}[a] for a in actions)
            self.flags[template.name] = flags
            out.append(replace(template, n_commit=flags.count("C"), n_offer=flags.count("O")))
        return out

    @contextmanager
    def installed(self):
        from fidetype.trust import dropin as d
        from fidetype.eval.harness import TrustPipeline

        self.original = d._Codec.stream
        self.generate = d._run_controls
        factory = d._decode_fn_for

        def stream(codec, x, input_scale=None):
            key = id(x), input_scale
            if key not in self.streams:
                self.streams[key] = x, self.original(codec, x, input_scale)
            original, st = self.streams[key]
            check(x is original, "input key reused")
            return st

        def make(fn, lex=None):
            decode = factory(fn, lex)

            def cached(st):
                if id(st) not in self.nbest:
                    self.nbest[id(st)] = st, decode(st)
                obj, nb = self.nbest[id(st)]
                check(obj is st, "stream key reused")
                return nb
            return cached

        def layer_call(guard, layer, st):
            check(layer.components.frame_scaler.temperature == 1., "frame temperature changed")
            layer.new_item("default")
            nb = layer.decode_fn(st)  # also sets the SDK's learned-score feature inputs
            return layer._decide_nbest(layer._session("default"), nb, True, True, "frames", {},
                                       layer.clock(), None)

        with (patch.object(TrustPipeline, "_fit_policy", grid_fit),
              patch.object(d, "_decode_fn_for", make), patch.object(d, "_run_controls", self.controls),
              patch.object(d._Codec, "stream", stream),
              patch.object(d._Codec, "events", lambda codec, x, scale=None: (stream(codec, x, scale), None)),
              patch.object(d.TrustGuard, "_run_layer", layer_call)):
            yield

class Arrays(pickle.Unpickler):
    def find_class(self, module, name):
        check((module, name) in {("numpy._core.multiarray", "_reconstruct"), ("numpy", "ndarray"),
                                ("numpy", "dtype")}, "unexpected saved object")
        return super().find_class(module, name)


def saved(f):
    with f.open("rb") as stream:
        return Arrays(stream).load()


def prepare():
    # Bypass historical own() helpers, including their mkdir calls.
    path = HERE.parent / "2026-11-20-p11-12-emg-nosignal-gate/run.py"
    spec = importlib.util.spec_from_file_location("p1112run", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    r = m.p1111()
    r.own = r.OWN.joinpath
    p9 = r.p1109()
    p9.own = p9.OWN.joinpath
    rows, _ = r.split_rows(r.prompts())
    tune = read(r.OWN / "tune.json")
    r.DEC.cache.update(saved(r.OWN / "nbest.pkl"))
    def missing_beam(*args):
        raise ValueError("missing original decoder output")

    r.beam_nbest = missing_beam
    r.DEC.load_lm_lex()
    r.DEC.w, r.DEC.c = float(tune["w"]), float(tune["c"])
    m.GATE.update({k: read(m.OWN / "gate.json")[k] for k in m.GATE})
    w = p9.Windows()
    real = [w.get(row) for row in rows]
    nulls = {i: w.get(rows[i], "shuffled") for i in r.null_pick(len(rows))}
    users = np.array([row["i"] for row in rows])
    check(len(rows) == 1224 and len(set(users)) == 8 and len(nulls) == 300, "wrong calibration pool")

    def get(i, kind="real"):
        return real[i] if kind == "real" else nulls[i]

    return SimpleNamespace(R=r, m12=m, m14=None, cal=list(range(len(rows))), tune=tune,
                           users=users, truths=[r.intended_truth(row) for row in rows], W=SimpleNamespace(get=get))


def draws(api, data, base, arm, kind, index, count):
    random = kind == "NWr"
    rng = np.random.default_rng([20261201 if random else 20261125, index,
                                 3 if kind == "NP" else 2, ARMS[arm]])
    users = data.users
    comm = base["comm"]
    if random:
        users = api.shuffled_groups(users, comm, rng)
        check(np.array_equal(np.sort(users[comm]), np.sort(data.users[comm]))
              and np.array_equal(users[~comm], data.users[~comm]), "group sizes")
    for _ in range(count):
        if kind == "real":
            yield list(data.truths), None
            continue
        labels = api.null_labels("NP" if kind == "NP" else "NW", base["right"], comm, users, rng)
        texts = api.build_texts(data.truths, base["top1"], comm, base["right"], labels, data.users, rng)
        check(np.array_equal([c and api.same(t, tr) for c, t, tr in zip(comm, base["top1"], texts)],
                             labels & comm), "incorrect relabeling")
        yield texts, labels


def finite(v):
    return float(v) if math.isfinite(v) else None


def counts(flags, n):
    # Character i records the final action for LTT position i in seed-0 order.
    check(isinstance(flags, str) and len(flags) == n and set(flags) <= set("CWO-"), "LTT flags")
    return flags.count("C") + flags.count("W"), flags.count("W")


@contextmanager
def capture_ltt(inputs, texts, order):
    """Observe the SDK's in-sample check, including the sheet built before a refusal."""
    from fidetype.trust import dropin as d

    quiet = d.TrustGuard._decide_quiet
    sheet = d.GuaranteeSheet
    flags = []
    evidence = {}

    def observe(guard, x, *args, **kwargs):
        check(len(flags) < len(order), "extra LTT input")
        index = order[len(flags)]
        check(inputs[index] is x, "LTT order mismatch")
        result = quiet(guard, x, *args, **kwargs)
        if result.action == "commit":
            flags.append("C" if guard.is_right(result, d._norm_text(texts[index])) else "W")
        else:
            flags.append({"offer": "O", "withhold": "-"}[result.action])
        return result

    def record(*args, **kwargs):
        sh = sheet(*args, **kwargs)
        check(not evidence and sh.n_ltt == len(order), "unexpected LTT sheet")
        encoded = "".join(flags)
        commits, wrong = counts(encoded, sh.n_ltt)
        check((commits, wrong) == (sh.ltt_commits, sh.ltt_wrong_commits), "LTT sheet mismatch")
        evidence.update(ltt_flags=encoded, ltt_commits=commits, ltt_wrong=wrong, n_ltt=len(order))
        return sh

    with patch.object(d.TrustGuard, "_decide_quiet", observe), patch.object(d, "GuaranteeSheet", record):
        yield evidence


def recalibrate(api, data, cache, arm, texts, labels):
    import fidetype.trust as ft
    cache.flags = {}
    try:
        with capture_ltt([data.W.get(i) for i in data.cal], texts, LTT) as evidence:
            g = api.calibrate(data, arm, texts, labels)
    except ft.NullControlError as exc:
        rec = dict(status="refused", certified=False, ltt_commits=0, pre_refusal=evidence)
        controls = exc.report
    else:
        sh = g.sheet
        check((sh.n_fit, sh.n_policy, sh.n_ltt) == (306, 459, 459), "wrong split")
        rec = dict(status="guard", config_id=g.config_id, commit_threshold=finite(sh.commit_threshold),
                   lambda_hat=finite(sh.lambda_hat), feasible=bool(sh.feasible), **evidence,
                   certified=bool(math.isfinite(sh.commit_threshold) and sh.ltt_commits >= 1))
        controls = sh.controls
    rec["flags"] = cache.flags
    rec["controls"] = {c.name: [int(c.n_commit), int(c.n)] for c in controls}
    validate(rec)
    return rec


def validate(rec):
    check(set(rec["flags"]) == set(rec["controls"]) == {"uniform", "shuffled", "user"}, "missing controls")
    for k, flags in rec["flags"].items():
        check(len(flags) == 300 and set(flags) <= set("CO-")
              and rec["controls"][k] == [flags.count("C"), 300], "control counts")
    refused = any(v[0] > 15 for v in rec["controls"].values())
    check(rec["status"] == ("refused" if refused else "guard"), "control verdict")
    if refused:
        check(rec["ltt_commits"] == 0 and rec["certified"] is False, "refusal rank contribution")
        check("pre_refusal" in rec and "ltt_flags" not in rec, "missing pre-refusal evidence")
        evidence = rec["pre_refusal"]
    else:
        check("pre_refusal" not in rec, "unexpected pre-refusal evidence")
        evidence = rec
    commits, wrong = counts(evidence.get("ltt_flags"), len(LTT))
    check(evidence.get("n_ltt") == len(LTT) and evidence.get("ltt_commits") == commits
          and evidence.get("ltt_wrong") == wrong, "LTT counts")
    return 0 if refused else commits


def archived(arm, kind, j):
    if kind == "NWr":
        f = OLD / f"{arm}-NWr-{j:02d}.json"
    else:
        f = POOL / "e2q/runs" / f"{arm}-{kind}-{j:02d}.json"
    return read(f)


def match(rec, arm, kind, j):
    old = archived(arm, kind, j)
    identity = (dict(arm=arm, null="NW-random-groups", grouping=j) if kind == "NWr"
                else dict(arm=arm, null=kind, seed=j))
    check(all(old[k] == v for k, v in identity.items()), "archive key mismatch")
    for k in old.keys() - identity.keys() - {"seconds", "reason"}:
        check(rec[k] == old[k], f"replay mismatch {arm} {kind} {j} {k}")


def checked(f, stamp, arm, kind, j, count):
    record = read(f)
    check(record["key"] == [stamp, arm, kind, j] and len(record["rows"]) == count, "checkpoint mismatch")
    for draw, row in enumerate(record["rows"], 1):
        check(row.get("draw") == draw, "missing, reordered or duplicate draw")
        row["ltt_commits"] = validate(row)
    if kind != "NWr" or j <= 20:
        match(record["rows"][0], arm, kind, j)
    return record["rows"]


def verify(root, stamp):
    real = {}
    for arm in ARMS:
        def load(kind, j):
            return checked(root / f"verify-{arm}-{kind}-{j}.json", stamp, arm, kind, j, 1)[0]
        shipped = {"S": "tcfg-3875f995e4c256fb", "SL": "tcfg-0cd6e9578e965f42"}
        check(load("real", 0)["config_id"] == shipped[arm], "shipped config mismatch")
        check([sum(load(k, j)["ltt_commits"] for j in SEEDS) for k in ("NW", "NP", "NWr")]
              == TOTALS[arm], "historical totals")
        real[arm] = [load("NW", j)["ltt_commits"] for j in SEEDS]
    return real


def execute(stage, root):
    stamp = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if stage != "verify":
        verified = verify(root, stamp)
    if stage == "summary":
        summary = {}
        for arm in ARMS:
            real = verified[arm]
            groups = [checked(root / f"{arm}-{j}.json", stamp, arm, "NWr", j, 20) for j in GROUPS]
            summary[arm] = rank(real, [[rec["ltt_commits"] for rec in rows] for rows in groups])
            summary[arm]["refusals"] = sum(rec["status"] == "refused" for rows in groups for rec in rows)
        print(json.dumps(summary, indent=2))
        return
    snapshot()
    api, data, cache = definitions(), prepare(), Invariants()
    from fidetype.utils.power import keep_awake
    with keep_awake() as held, cache.installed():
        check(held, "keep-awake unavailable")
        for arm in ARMS if stage == "verify" else (stage,):
            base = saved(POOL / "e2q" / f"base-{arm}.pkl")
            check(sum(base["comm"]) == 976 and np.array_equal(base["right"], [
                c and api.same(t, tr) for c, t, tr in zip(base["comm"], base["top1"], data.truths)
            ]), "base mismatch")
            jobs = ([("real", 0)] + list(itertools.product(("NW", "NP", "NWr"), SEEDS))
                    if stage == "verify" else [("NWr", j) for j in GROUPS])
            for kind, j in jobs:
                count = 1 if stage == "verify" else 20
                f = root / (f"verify-{arm}-{kind}-{j}.json" if stage == "verify" else f"{arm}-{j}.json")
                if not f.exists():
                    started = time.perf_counter()
                    rows = []
                    for texts, labels in draws(api, data, base, arm, kind, j, count):
                        if (root / "STOP").exists():
                            raise SystemExit(3)
                        rows.append(dict(draw=len(rows) + 1, **recalibrate(api, data, cache, arm, texts, labels)))
                    elapsed = time.perf_counter() - started
                    write(f, dict(key=[stamp, arm, kind, j], rows=rows, seconds=elapsed))
                    print(arm, kind, j, count, round(elapsed, 3), flush=True)
                checked(f, stamp, arm, kind, j, count)
    if stage == "verify":
        verify(root, stamp)
        print("Both historical replays passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("verify", "S", "SL", "summary"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__, "use isolated -I -B")
    check(all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))
          and all(os.getenv(k) == "-1" for k in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES")), "CPU masks")
    out = args.root.resolve()
    check(out.parent == Path(tempfile.gettempdir()).resolve() and out.name.startswith("es-rank-")
          and out.is_dir() and not out.is_relative_to(ROOT) and not out.is_relative_to(DER.resolve()), "scratch")
    execute(args.stage, out)
