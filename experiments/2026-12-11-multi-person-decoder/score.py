"""CPU scoring for the completed D1 core run. Only aggregate results leave memory."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from runpy import run_path as _run_path

for name, value in (("OMP_NUM_THREADS", "1"), ("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1")):
    os.environ[name] = value

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpdlib as L

sys.path.insert(0, str(HERE.parent / "2026-12-04-commit-guard-v2"))

PLAN = "1971de03d61d220cc17a017cb5683558d9ceef89e813a62c453ae3b42a8583cf"
CONTROL = "6c149820f42198f0950ee1d4206ae66029c20f7a2512260f51b13343d0eba60d"
DROP = "1dffd6e5e58103d6eb58f2970ea49a86a67831e6770bfe7266d065d1ab9b77a2"
# Canonical JSON of the runner's session_roles.json at 96d2474b (plan sections 4 and 9c).
SESSION_ROLES = "d5048f7f29320947ec49051b185e29a67654f77fe083031944a84f38d936878a"


_replace = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["replace"]  # Windows retry


class ScoreFault(ValueError):
    """A frozen input or scoring invariant failed."""


def require(ok, reason):
    if not ok:
        raise ScoreFault(reason)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_plan():
    for name, pin in (
        ("preregistration.md", PLAN),
        ("p19-11-t15-control-preregistration.md", CONTROL),
        ("drop_score.json", DROP),
    ):
        raw = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        require(
            hashlib.sha256(raw).hexdigest() == pin == (HERE / (name + ".sha256")).read_text().split()[0],
            "registered digest mismatch: " + name,
        )
    require(read(HERE / "config.json")["preregistration_sha256"] == PLAN, "runner plan pin mismatch")
    require(not list(HERE.rglob("*amend*.md")), "new amendment requires scorer review")


def guard_counts(wrong, commits, items):
    require(0 <= wrong <= commits <= items, "invalid guard counts")
    result = L.condition_label(commits, wrong, items)
    return dict(**result, items=items, precision=1 - wrong / commits if commits else None)


def precision_gate(entries):
    return L.strict_gate([s for s, _ in entries], [not right for _, right in entries])["threshold"]


def calibration(entries):
    scores = np.array([s for s, _ in entries])
    y = np.array([v for _, v in entries], dtype=bool)
    require(np.all((0 <= scores) & (scores <= 1)), "invalid eligible score")
    bins = np.minimum((10 * scores).astype(int), 9)
    ece = sum(abs(np.sum(y[bins == b] - scores[bins == b])) for b in range(10))
    pos = int(y.sum())
    auc = None
    if 0 < pos < len(y):
        auc = float((rankdata(scores)[y].sum() - pos * (pos + 1) / 2) / (pos * (len(y) - pos)))
    high = {}
    for t in (0.90, 0.95, 0.99):
        sub = y[scores >= t]
        high[f"{t:.2f}"] = dict(
            n=len(sub), wrong=int((~sub).sum()), error=float((~sub).mean()) if len(sub) else None
        )
    return dict(n=len(y), ece=float(ece / len(y)) if len(y) else None, auroc=auc, high=high)


def paired_difference(pairs):
    """Pool counts within sampled sessions, using the same session draw for both arms and every seed."""
    counts = np.stack(list(pairs.values()))
    require(counts.ndim == 3 and counts.shape[2] == 3 and np.all(counts >= 0), "invalid paired counts")
    diffs = counts[:, :, 0] - counts[:, :, 1]
    den = counts[:, :, 2]
    if np.any(den.sum(axis=1) == 0):
        return None
    session_den = den.sum(axis=0)
    session_diff = diffs.sum(axis=0)
    draw = np.random.default_rng(0).integers(0, len(session_den), size=(10_000, len(session_den)))
    sampled_den = session_den[draw].sum(axis=1)
    if np.any(sampled_den == 0):
        return None
    lower, upper = np.percentile(session_diff[draw].sum(axis=1) / sampled_den, [5, 95])
    bounds = dict(delta=float(session_diff.sum() / session_den.sum()), lower=float(lower), upper=float(upper))
    return dict(**bounds, per_seed=dict(zip(map(str, pairs), (diffs.sum(axis=1) / den.sum(axis=1)).tolist())))


def conjunction(results):
    if "N" in results or not results:
        return "N"
    return "pass" if all(r == "pass" for r in results) else "fail"


def hypotheses(cells, states):
    rows = {}
    qualifiers = set()

    def compare(left, right, k, metric, margin, rule, seeds=(1, 2)):
        pairs = {}
        for seed in seeds:

            def uid(arm):
                return L.unit_id(arm, None if arm == "OFULL" else k, seed)

            a, b = uid(left), uid(right)
            if "cut" in (states.get(a), states.get(b)):
                continue
            if a not in cells or b not in cells:
                return dict(result="N")
            x, y = [cells[u]["decoder"]["primary"] for u in (a, b)]
            require(x.keys() == y.keys(), "unpaired sessions")
            off = {"PER": 0, "WER": 2}[metric]
            values = []
            for s in sorted(x):
                require(x[s][off + 1] == y[s][off + 1], "unpaired truth totals")
                values.append([x[s][off], y[s][off], x[s][off + 1]])
            pairs[seed] = values
        diff = paired_difference(pairs) if pairs else None
        if diff is None:
            return dict(result="N")
        if len(pairs) < len(seeds) and rule == "sign":
            qualifiers.add(f"1 seed at K = {k}")
        if rule == "parity":
            ok = diff["upper"] < margin
        else:
            ok = diff["upper"] < 0 and diff["delta"] <= margin
            if rule == "sign":
                ok = ok and max(diff["per_seed"].values()) < 0
        return dict(result="pass" if ok else "fail", **diff)

    def group(name, comps):
        rows[name] = dict(result=conjunction([r["result"] for r in comps.values()]), comparisons=comps)

    rows["H0"] = compare("J", "Z", 200, "PER", -0.10, "gain")
    for metric, suffix in (("PER", ""), ("WER", "-W")):
        group("H1" + suffix, {str(k): compare("J", "O", k, metric, -0.03, "sign") for k in (25, 50, 100)})
        group("H2" + suffix, {b: compare("J", b, 200, metric, -0.02, "sign") for b in ("L", "LLONG")})
        rows["descriptive" + suffix] = {
            "J-O-200": compare("J", "O", 200, metric, -0.03, "sign"),
            **{f"J-L-{k}": compare("J", "L", k, metric, -0.02, "sign") for k in (25, 50, 100)},
        }
    rows["H3"] = compare("J", "OFULL", 200, "PER", 0.05, "parity", (1,))
    rows["H4"] = {"result": "N"}
    core = [rows[h]["result"] for h in ("H0", "H1", "H2")]
    if "N" in core:
        decoder = "M-N"
    else:
        decoder = next((v for r, v in zip(core, ("M-V", "M-0", "M-T")) if r == "fail"), "M-P")
    if rows["H3"]["result"] == "pass":
        qualifiers.add("+parity")
    parity = [
        k
        for k in sorted(L.KS)
        if (r := compare("J", "OFULL", k, "PER", 0.05, "parity", (1,))).get("delta", 1) <= 0.05
    ]

    def per(uid):
        if uid in cells:
            values = np.sum(list(cells[uid]["decoder"]["primary"].values()), axis=0)
            if values[1]:
                return float(values[0] / values[1])

    z, j, sh = map(per, ("Z", "J-200-s1", "JSHUF-200-s1"))
    share = (z - sh) / (z - j) if None not in (z, j, sh) and z != j else None
    labels = [c["guard"]["label"] for c in cells.values()]
    missing = [
        u
        for u, state in states.items()
        if not u.startswith("LSHUF") and state != "cut" and (state != "done" or u not in cells)
    ]
    failures = [u for u, cell in cells.items() if cell["guard"]["label"] == "T-F"]
    complete = bool(labels) and not missing
    # Section 9b: any observed T-F means HG1 fails (G-F). A missing cell cannot remove an observed failure,
    # so HG1 = fail even when complete is False. Without a T-F, missing cells give N (section 9).
    hg1 = "fail" if failures else "N" if not complete else "pass"
    nonvacuous = sum(c["guard"]["commits"] >= 10 for c in cells.values())
    rows["HG1"] = dict(
        result=hg1,
        complete=complete,
        missing=missing,
        observed_failures=failures,
        nonvacuous=nonvacuous,
        abstention_only=hg1 == "pass" and not nonvacuous,
    )
    coverage, calibrated = [], []
    for uid in ("J-200-s1", "J-200-s2"):
        if uid not in cells:
            coverage.append("N")
            calibrated.append("N")
            continue
        coverage.append("pass" if cells[uid]["guard"]["label"] == "T-P" else "fail")
        cal = cells[uid]["calibration"]
        high = cal["high"]["0.99"]
        calibrated.append(
            "too few items"
            if high["n"] < 30
            else "pass"
            if cal["ece"] <= 0.10 and high["error"] <= 0.05
            else "fail"
        )
    hg2 = conjunction(coverage)
    rows["HG2"] = dict(result=hg2, seeds=coverage)
    rows["HG3"] = dict(result=conjunction(calibrated), seeds=calibrated)
    guard = (
        "G-X"
        if "T-X" in labels
        else "G-F"
        if failures
        else "G-N"
        if "N" in (hg1, hg2)
        else "G-P"
        if hg2 == "pass"
        else "G-V"
    )
    return dict(
        **{"E-O12": cells.get("OFULL-s1", {}).get("guard", {"label": "N"})},
        decoder_label=decoder,
        guard_label=guard,
        qualifiers=sorted(qualifiers),
        hypotheses=rows,
        D2="N",
        smallest_observed_parity_k=min(parity, default=None),
        label_free_share=share,
    )


def load_items(data, roles, normalize):
    """Construct the exact writer keys in chronological order, independent of archive member order."""
    cfg = read(HERE / "config.json")
    expected = cfg["t12"]["expected"]
    totals = roles["totals"]
    rows = roles["rows"]
    require(
        all(totals.get(k) == v for k, v in expected.items())
        and totals.get("decode_items") == expected["gate_pool"] + expected["test"],
        "registered role totals mismatch",
    )
    canonical = json.dumps(roles, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(canonical).hexdigest() == SESSION_ROLES, "registered role manifest mismatch")

    def directory(key):
        return data / cfg[key].removeprefix("<bci-data>/")

    t12, t15 = directory("t12_derived"), directory("t15_derived")
    target = read(t12 / "texts.json")
    source = read(t15 / "texts.json")
    source_order = read(t15 / "sessions.json")
    require(len(set(source_order[:8])) == 8, "missing source sessions")
    overlap = {normalize(t) for s in source_order[:8] for t in source[s]["train"]}
    fit_file = read(directory("p19_06_fit_set"))
    fit = {tuple(k) for k in fit_file["fit"] + fit_file["stop"]}
    require([r["name"] for r in rows] == sorted(target) and len(rows) == 24, "session manifest mismatch")
    items = {}
    for j, r in enumerate(rows):
        s = r["name"]
        require(r["session"] == j + 1, "session order mismatch")
        fresh = 0
        index = 0
        with np.load(t12 / (s + ".npz"), allow_pickle=False) as z:
            for part in ("train", "val", "pool"):
                if j < 16 and part == "train":
                    continue
                texts = target[s][part]
                count = r[part]
                known = z[part + "_known"]
                require(len(texts) == len(known) == count == int(z[part + "_n"]), "partition size mismatch")
                for i, text in enumerate(texts):
                    truth = normalize(text)
                    ph = z[f"{part}_ph{i}"].tolist() if known[i] else None
                    require(ph is None or (ph and all(0 < p < 41 for p in ph)), "invalid phoneme targets")
                    fitted = (j, part, i) in fit
                    fresh += int(index >= 45 and part == "train" and not fitted)
                    items[f"{s}|{part}|{i}"] = dict(
                        session=j + 1,
                        part=part,
                        i=i,
                        gate_pool=j < 16,
                        truth=truth,
                        ph=ph,
                        overlap=truth in overlap,
                        fit=fitted,
                    )
                    index += 1
        if j >= 16:
            require(fresh == r["fresh_phase_c"], "fresh-item membership count mismatch")
    require(len(items) == roles["totals"]["decode_items"], "decode set size mismatch")
    return items


def file_hash(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_states(out):
    require(
        (out / "DONE").is_file() and not any((out / f).exists() for f in ("FAULT", "BUDGET_STOP", "FAILED")),
        "scoring requires a completed core run",
    )
    cfg = read(HERE / "config.json")
    checks = read(out / "checks.json")
    pins = {k: v[1] for k, v in cfg["frozen"].items()}
    pins.update(preregistration=PLAN, preregistration_sidecar=PLAN)
    require(
        not checks["input_problems"]
        and all(checks["hashes"][k] == {"ok": True, "sha256": v} for k, v in pins.items()),
        "runner input or hash check failed",
    )
    states = read(out / "execution.json")["units"]
    units = L.core_units()
    require(set(states) == {u["id"] for u in units}, "unexpected unit inventory")
    budget = read(out / "budget.json")
    kept = set(budget["kept"])
    cuts = set(states) - kept
    prefixes = [set()]
    for _, ids in L.cut_groups(L.KS):
        prefixes.append(prefixes[-1].union(ids))
    require(budget["fits"] and kept <= set(states) and cuts in prefixes, "invalid core budget")
    for u in units:
        uid = u["id"]
        state = states[uid]
        require(
            state in ("done", "failed", "N", "cut") and (state == "cut") == (uid in cuts),
            "invalid execution state",
        )
        if state == "done" and u["after"]:
            require(states[u["after"]] == "done", "unfinished prerequisite")
        d = out / "models" / uid
        markers = {
            v
            for v, f in (("done", "done.json"), ("failed", "failed.json"), ("N", "skipped.json"))
            if (d / f).exists()
        }
        require(markers == (set() if state == "cut" else {state}), "unit marker mismatch")
    return states


class CpuCap(Exception):
    pass


def score_archive(out, u, items, engine, deadline=None):
    d = out / "models" / u["id"]
    rec = read(d / "done.json")
    require(all(u[k] == rec[k] for k in ("id", "arm", "k", "seed")), "unit identity mismatch")
    require(file_hash(d / "final.pt") == rec["final_sha256"], "final model hash mismatch")
    path = d / "lp.npz"
    require(file_hash(path) == rec["lp_sha256"], "log-probability archive hash mismatch")
    with np.load(path, allow_pickle=False) as streams:
        require(
            len(streams.files) == len(items) == rec["n_decoded"] and set(streams.files) == items.keys(),
            "decode key set mismatch",
        )
        cfg, decode = engine

        def bounded_view(lp):
            if deadline is not None and time.monotonic() >= deadline:
                raise CpuCap()
            return decode(lp)

        return score_unit(streams, items, u["seed"] or 1, (cfg, bounded_view))


def run(out, item_loader, engine_factory, deadline=None):
    verify_plan()
    if (out / "BUDGET_STOP").is_file() and not any((out / x).exists() for x in ("FAULT", "FAILED", "DONE")):
        states = {u["id"]: "N" for u in L.core_units()}
        return dict(**hypotheses({}, states), units=states, conditions={}, plan_sha256=PLAN)
    states = read_states(out)
    if not any(v == "done" and not u.startswith("LSHUF") for u, v in states.items()):
        return dict(**hypotheses({}, states), units=states, conditions={}, plan_sha256=PLAN)
    items, engine = item_loader(), engine_factory(out)
    cells = {}

    def priority(u):
        if u["arm"] in ("J", "L", "O") and u["k"] in (200, 100):
            return 0
        return 1 if u["arm"] in ("Z", "OFULL", "LLONG") else 2

    for u in sorted(L.core_units(), key=priority):
        uid = u["id"]
        if states[uid] != "done" or u["arm"] == "LSHUF":
            continue
        if deadline is not None and time.monotonic() >= deadline:
            states[uid] = "CPU cap"
            continue
        reset = getattr(engine[1], "reset", None)
        if reset is not None:
            reset()
        try:
            cell = score_archive(out, u, items, engine, deadline)
        except CpuCap:
            states[uid] = "CPU cap"
            continue
        cell["rates"] = {}
        for subset, sessions in cell["decoder"].items():
            counts = np.sum(list(sessions.values()), axis=0)
            cell["rates"][subset] = {
                m: float(e / n) if n else None
                for m, e, n in zip(("PER", "WER", "CER"), counts[::2], counts[1::2])
            }
        cells[uid] = cell
    return dict(
        **hypotheses(cells, states),
        units=states,
        conditions=cells,
        plan_sha256=PLAN,
        drop_ltt_report_only=0.92,
        threshold_floor=0.90,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="completed runner directory")
    parser.add_argument("--summary", type=Path, default=HERE / "results" / "summary.json")
    args = parser.parse_args(argv)
    data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    configured = data / read(HERE / "config.json")["out"].removeprefix("<bci-data>/")
    if args.out.resolve() != configured.resolve():
        print("Scoring requires the configured run directory.", file=sys.stderr)
        return 2
    if not any((args.out / name).is_file() for name in ("DONE", "FAULT", "FAILED", "BUDGET_STOP")):
        print("Scoring requires a terminal run.", file=sys.stderr)
        return 2

    def items():
        from t12_replay import normalise

        return load_items(data, read(HERE / "results/session_roles.json"), normalise)

    try:
        summary = run(args.out, items, make_engine, time.monotonic() + 24 * 3600)
        status = 0
    except ImportError:
        print("CPU scoring requires the CPU PyTorch and guard dependencies.", file=sys.stderr)
        return 2
    except (
        ValueError,
        OSError,
        KeyError,
        RuntimeError,
        EOFError,
        TypeError,
        ArithmeticError,
        zipfile.BadZipFile,
    ) as ex:
        # Exceptions from route/data libraries can contain private labels, identifiers or local paths.
        summary = dict(
            decoder_label="M-X",
            guard_label="G-X",
            condition_label="T-X",
            reason=str(ex) if isinstance(ex, ScoreFault) else type(ex).__name__,
        )
        status = 5
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.summary.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(summary, f, allow_nan=False, indent=1)
            f.write("\n")
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        _replace(tmp, args.summary)
    finally:
        tmp.unlink(missing_ok=True)
    return status


def make_engine(out):
    import dataclasses
    import cg2
    from fidetype.trust.commit_score import LearnedCommitScore

    cg2.torch.set_num_threads(1)
    cfg = cg2.merged_config()
    ctx = cg2.Ctx(cfg, out, "cpu", lambda *args: None)
    guard = ctx.load_guard()
    floor = guard.commit_score.threshold
    require(floor == 0.90 == cfg["guard_rule"]["floor"], "frozen threshold mismatch")
    drop = LearnedCommitScore.from_dict(read(HERE / "drop_score.json"))
    guard.commit_score = dataclasses.replace(drop, threshold=floor)

    cache = route_cache(ctx.tap.inner)

    def view(lp):
        result = cg2.prefix_out(guard, ctx.tap, lp, cfg["loop"]["offer_k"])
        # The decoder endpoint uses the full E2 top hypothesis even when the guard offers nothing.
        # The guard decodes every item on its tempered stream. A raw-stream fallback would change the input of
        # the section 8 word route without notice, so a missing route call is a fault.
        require(ctx.tap.last is not None, "guard did not decode an item")
        result["decoder_text"] = cg2.E.norm(ctx.tap.last[0]["text"]) if ctx.tap.last else ""
        return result

    # Bound memory: the route caches every n-best list. Clear it between units. Each call is deterministic.
    view.reset = cache.clear
    return cfg, view


def route_cache(route):
    """The n-best cache dict in the closure of the P14-03 word route (``make_decode_fn``)."""
    cells = dict(zip(route.__code__.co_freevars, route.__closure__ or ()))
    cache = cells["cache"].cell_contents if "cache" in cells else None
    require(isinstance(cache, dict), "word-route cache not found")
    return cache


def replay(rows_by_session, pool, cfg, seed, secondary=False):
    """Walk check blocks in arrival order. Only check-block evidence enters the cumulative gate."""
    import cg2

    loop = cg2.make_loop(cfg, None, "D1", 0.90, cfg["q_lower"]["U1"])
    user = cg2.PrefixFeedbackUser(
        cg2.FeedbackUser(**{k: cfg["users"]["U1"][k] for k in ("p_notice", "p_retype", "p_sloppy")})
    )
    entries = [(r["score"], r["right"]) for r in pool if r["eligible"]]
    labels = len(pool)
    opened = None
    sessions = []
    fresh = [0, 0, 0]
    total = [0, 0, 0]
    for s, rows in rows_by_session.items():
        if secondary:
            block = [r for r in rows if r["part"] == "val" or r["part"] == "pool" and r["i"] < 5]
            phase = [r for r in rows if r["part"] == "pool" and r["i"] >= 5]
        else:
            block, phase = rows[:45], rows[45:]
        entries.extend((r["score"], r["right"]) for r in block if r["eligible"])
        labels += len(block)
        threshold = precision_gate(entries)
        if opened is None and threshold is not None:
            opened = labels
        loop.start_session(s)
        evidence = [cg2.fw_entry(r, r["truth"], r["eligible"]) for r in block]
        loop.force_version("frozen", (), evidence, "fixed decoder")
        block_threshold = loop.lambda_session if loop.certified else None
        commits = wrong = 0
        for index, r in enumerate(phase, len(block)):
            effective = r["score"] if threshold is not None and r["score"] >= threshold else -np.inf
            decision = loop.decide(
                effective, text=r["top1"] or None, text_ok=bool(r["top1"]), guard_risk=r["risk"]
            )
            expected = L.commit_decision(
                r["score"],
                threshold,
                block_threshold,
                r["eligible"],
                loop.monitor.alarmed or loop.e_alarm.alarmed,
            )
            require(decision.commit == expected, "guard decision check failed")
            loss = None
            if decision.commit:
                rng = np.random.default_rng([seed, cg2.USER_ID["U1"], s, index])
                fb, _ = user.respond_prefix(r["words"], 1, r["truth"], r["offered"], rng)
                loss = fb.observed_commit_loss
                require(bool(fb.true_loss) != r["right"], "first-word loss check failed")
            loop.observe(decision, loss)
            error = int(decision.commit and not r["right"])
            wrong += error
            commits += int(decision.commit)
            if r["part"] == "train" and not r["fit"]:
                fresh = [fresh[0] + error, fresh[1] + decision.commit, fresh[2] + 1]
        total = [total[0] + wrong, total[1] + commits, total[2] + len(phase)]
        sessions.append(
            dict(
                session=s,
                gate_threshold=threshold,
                block_threshold=block_threshold,
                labels=labels,
                commits=commits,
                wrong=wrong,
                items=len(phase),
                alarm=bool(loop.monitor.alarmed or loop.e_alarm.alarmed),
            )
        )
    require(cg2.aci_identity(loop.aci)["holds"], "ACI identity failed")
    require(total[2] == (280 if secondary else 3080), "registered replay denominator mismatch")
    # Section 9c takes the fresh denominator from the frozen session-role manifest.
    if not secondary:
        require(fresh[2] == 2297, "fresh replay denominator mismatch")
    return dict(**guard_counts(*total), sessions=sessions, labels_at_open=opened), (
        None if secondary else guard_counts(*fresh)
    )


def score_unit(streams, items, seed, engine):
    import cg2

    cfg, view = engine
    loop = cg2.make_loop(cfg, None, "eligibility", 0.90, cfg["q_lower"]["U1"])
    decoder = {"primary": {}, "all": {}}
    pool, sessions, eligible = [], {}, []
    oov = overlap = primary_oov = 0
    for key, item in items.items():
        lp = streams[key]
        require(
            lp.ndim == 2
            and lp.shape[0] > 0
            and lp.shape[1] == 41
            and lp.dtype == np.float32
            and np.isfinite(lp).all()
            and np.allclose(np.logaddexp.reduce(lp, axis=1), 0, atol=1e-4),
            "invalid log-probability stream",
        )
        v = view(lp)
        right = cg2.first_word_right(v["words"], item["truth"])
        ok = bool(cg2.gate_ok(loop, v) and np.isfinite(v["score"]))
        row = dict(**item, **v, right=right, eligible=ok)
        if item["gate_pool"]:
            pool.append(row)
            continue
        s, truth, ph = item["session"], item["truth"], item["ph"]
        sessions.setdefault(s, []).append(row)
        if ok:
            eligible.append((v["score"], right))
        pred = v["decoder_text"]
        we, wn = cg2.E.word_errors(pred, truth)
        pe = cg2.E.M.edit(ph, cg2.E.M.greedy(lp)) if ph is not None else 0
        counts = [pe, len(ph or []), we, wn, cg2.E.M.edit(list(pred), list(truth)), len(truth)]
        oov += ph is None
        overlap += item["overlap"]
        primary_oov += ph is None and not item["overlap"]
        for subset, table in decoder.items():
            totals = table.setdefault(s, [0] * 6)
            if subset == "all" or not item["overlap"]:
                table[s] = [a + b for a, b in zip(totals, counts)]
    require(
        len(pool) == 1120
        and list(sessions) == list(range(17, 25))
        and sum(map(len, sessions.values())) == 3440,
        "registered scoring cohort mismatch",
    )
    primary, fresh = replay(sessions, pool, cfg, seed)
    return dict(
        decoder=decoder,
        overlap_removed=overlap,
        all_oov=oov,
        primary_oov=primary_oov,
        guard=primary,
        fresh=fresh,
        checks_only=replay(sessions, [], cfg, seed)[0],
        secondary_layout=replay(sessions, pool, cfg, seed, secondary=True)[0],
        calibration=calibration(eligible),
    )


if __name__ == "__main__":
    raise SystemExit(main())
