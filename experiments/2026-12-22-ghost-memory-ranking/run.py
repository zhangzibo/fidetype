"""Frozen ds009147 conditional EEG check and offline C8-style selection replay."""
import argparse
import contextlib
import csv
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import sys

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.with_name("2026-12-21-ghost-mattered")
LOCK = "b26282455196ba63e2976df152b733d9be1ae0168d9e504be0cd7c037ab24989"
PEOPLE = np.arange(1, 39)
MAIN, BASE, FULL = "A+E", "A+B", "A+B+E"
MODELS = ("B", "O", "O+B", "A", "E", BASE, MAIN, FULL, "A+B+E_strict")
RANKERS = (MAIN, "O", "O+B", "A", "B", BASE, FULL)
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
MASKS = ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")


def require(ok):
    if not ok:
        raise ValueError("study gate failed")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return digest(path.read_bytes().replace(b"\r\n", b"\n"))


def verify():
    require(lf(HERE / "freeze.json") == LOCK)
    spec = json.loads((HERE / "freeze.json").read_bytes())
    for name, expected in spec["sha256_lf"].items():
        require(lf(ROOT / name) == expected)
    pins = json.loads((PARENT / "freeze.json").read_bytes())["data_sha256"]
    require(set(spec["sha256_bytes"].values()) == set(pins.values()))
    return spec, {s: lf(HERE / s) for s in ("run.py", "test_memory_ranking.py")}


def dependencies():
    spec = importlib.util.spec_from_file_location("_memory_parent", PARENT / "run.py")
    old = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "src"))
    try:
        spec.loader.exec_module(old)
        from fidetype.ghost import contract
        from fidetype.ghost.detectors import _baseline, errp, mattered
    finally:
        sys.path.pop(0)
    for mod in (contract, _baseline, errp, mattered):
        require(Path(mod.__file__).resolve() == ROOT / "src" / (mod.__name__.replace(".", "/") + ".py"))
    require(old.epoch_features is mattered.epoch_features)
    # Guard intercepts and calibration coefficients before clipping hides infinities.
    # Only this isolated loader instance uses the guards.
    def checked_fit(func):
        def fit(*args, **kwargs):
            result = func(*args, **kwargs)
            require(all(np.isfinite(v).all() for v in result))
            return result
        return fit

    old.logistic_fit = checked_fit(errp.logistic_fit)
    old.platt_fit = checked_fit(errp.platt_fit)
    return old, mattered


def checked(root, name, expected):
    path = root / name
    require(root in path.parents and path.resolve(strict=True) == path)
    data = path.read_bytes()
    require(digest(data) == expected)
    return data


def inputs(root, pins):
    checked(root, "raw/ds009147.manifest.tsv", pins["manifest"])
    content = checked(root, "derived/ghost-datasets/ds009147.sha256", pins["checksums"])
    hashes = {}
    for line in content.decode("utf-8-sig").splitlines():
        sha, name = line.split(maxsplit=1)
        name = name.removeprefix("*").removeprefix("./")
        require(re.fullmatch("[0-9a-f]{64}", sha) and name not in hashes
                and not Path(name).anchor and ":" not in name and ".." not in Path(name).parts)
        hashes[name] = sha
    require(hashes["participants.tsv"] == pins["participants"]
            and hashes["stimuli/word_lists.tsv"] == pins["norms"])
    base = root / "raw/ds009147"
    require(base.resolve(strict=True) == base)
    require(sorted(p.name for p in base.glob("sub-*") if p.is_dir()) == [f"sub-{i:02}" for i in PEOPLE])
    checked(base, "participants.tsv", pins["participants"])
    return base, hashes


def rows(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t")
    require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)))
    return reader


def study(data):
    items = sorted((r for r in rows(data) if r["trial_type"].startswith("study")),
                   key=lambda r: float(r["onset"]))
    require(len(items) == 240 and sum(r["condition"] == "silent" for r in items) == 120)
    index = []
    for r in items:
        require(r["condition"] in ("silent", "aloud"))
        require(all(r[k].strip().lower() in ("", "n/a") for k in ("response", "response_time")))
        require(r["subsequent_memory"] in ("remember", "know", "forgotten", "n/a"))
        s = int(r["sample"])
        require(round(float(r["onset"]) * 500) == s and (not index or s > index[-1]))
        index.append(s)
    return items, np.asarray(index)


def extract(binary, samples, header, detector):
    names, scale, fs, fmt = header
    require(fs == 500 and fmt == "IEEE_FLOAT_32" and len(names) == 31
            and set(names) == set(detector.DS009147_CHANNELS)
            and np.isfinite(scale).all() and (scale > 0).all())
    data = np.frombuffer(binary, dtype="<f4").reshape(-1, 31)
    a = np.full((len(samples), 18), np.nan)
    e = np.full((len(samples), 224), np.nan)
    valid = np.flatnonzero((samples >= 500) & (samples + 1250 <= len(data)))
    for start in range(0, len(valid), 24):
        idx = valid[start:start+24]
        x = data[samples[idx, None] + np.arange(-500, 1250)] * scale
        keep = np.isfinite(x).all(axis=(1, 2))
        if keep.any():
            epochs = np.ascontiguousarray(x[keep].transpose(0, 2, 1))
            a[idx[keep]], e[idx[keep]], _ = detector.epoch_features(epochs, fs, names)
    ok = np.isfinite(a).all(1) & np.isfinite(e).all(1)
    return a, e, ok


def load(root, pins, old, detector, *, audit=False):
    base, hashes = inputs(root, pins)

    def read(name):
        return checked(base, name, hashes[name])

    norms = {}
    for r in rows(read("stimuli/word_lists.tsv")):
        key = int(r["stimulus_list"]), int(r["list_index"])
        require(key not in norms and 1 <= key[0] <= 3 and 1 <= key[1] <= 120)
        norms[key] = [float(r[f]) for f in ("Length", "LgSUBTLWF", "Concreteness_Rating", "NSyll")]
    require(len(norms) == 360 and np.isfinite(list(norms.values())).all())
    people = []
    for i in PEOPLE:
        prefix = f"sub-{i:02}/eeg/sub-{i:02}_task-productioneffect_"
        events = read(prefix + "events.tsv")
        vh = prefix + "eeg.vhdr"
        header = read(vh)
        if audit:
            read(prefix + "eeg.eeg")
            continue
        require(re.search(rb"(?im)^DataOrientation\s*=\s*MULTIPLEXED\s*$", header))
        info = old.parse_vhdr(base / vh)
        items, samples = study(events)
        a, e, ok = extract(read(prefix + "eeg.eeg"), samples, info, detector)
        keys = [(int(r["stimulus_list"]), int(r["list_index"])) for r in items]
        people.append(dict(person=np.full(240, i), cond=np.array([r["condition"] == "aloud" for r in items]),
                           lab=np.array([old.LABELS.get(r["subsequent_memory"], old.NA) for r in items]),
                           block=np.arange(240)//60 + 1, trial=np.arange(240)%60 + 1,
                           wid=np.array([(s-1)*120 + j-1 for s, j in keys]),
                           norms=np.array([norms[key] for key in keys]), A=a, E=e, ok=ok))
    if not audit:
        return {k: np.concatenate([v[k] for v in people]) for k in people[0]}


def prepare(data, old):
    person, labels = data["person"], data["lab"]
    require(np.array_equal(person, np.repeat(PEOPLE, 240)))
    silent = data["cond"] == 0
    require(np.all(silent.reshape(38, 240).sum(1) == 120) and data["ok"][silent].all())
    y = (labels == old.R).astype(int)
    mem = np.where(data["ok"] & np.isin(labels, (old.R, old.F)), y, -1)
    scored = silent & (mem >= 0)
    eligible = old.eligible(data, scored, y)
    require(len(eligible) == 33)
    blocks = old.make_blocks(data, silent)
    blocks["O"] = blocks["A"][:, :10]
    return dict(data=data, person=person, silent=silent, y=y, mem=mem, scored=scored,
                eligible=eligible, blocks=blocks)


def roles(ctx, old):
    seen = []
    for test, cal, fit in old.SPLITS:
        require(len(cal) == 7 and len(test) in (4, 5)
                and np.array_equal(np.sort(np.r_[test, cal, fit]), PEOPLE))
        seen.extend(test)
        tr, ca, te = [np.isin(ctx["person"], ids) for ids in (fit, cal, test)]
        yield fit, tr & ctx["scored"], ca & ctx["scored"], te & ctx["silent"]
    require(np.array_equal(np.sort(seen), PEOPLE))


def fit_score(old, x, y, fit, cal, pred):
    require(all(np.unique(y[mask]).size == 2 for mask in (fit, cal)))
    p, ab, tau, w = old.fit_predict(x, y, fit, cal, pred)
    require(np.isfinite(w).all() and ((p >= 0) & (p <= 1)).all())
    return p, ab, tau


def predict(ctx, old, detector, seed=None):
    data, blocks = ctx["data"], ctx["blocks"]
    models = MODELS if seed is None else ("E", FULL)
    y, mem = ctx["y"].copy(), ctx["mem"].copy()
    if seed is not None:
        rng = np.random.default_rng(seed)
        for i in PEOPLE:
            for silent in (True, False):
                idx = np.flatnonzero((ctx["person"] == i) & (ctx["silent"] == silent) & (mem >= 0))
                mem[idx] = rng.permutation(mem[idx])
        y[ctx["scored"]] = mem[ctx["scored"]]
    p = {m: np.full(len(y), np.nan) for m in models}
    ab = {m: np.zeros(len(y), bool) for m in models}
    for ids, fit, cal, test in roles(ctx, old):
        word = old.memorability(data, mem, ids)
        for key in models:
            x = old.design(blocks, tuple(key.replace("E_strict", "Es").split("+")), word, data)
            q, veto, _ = fit_score(old, x, y, fit, cal, test)
            if key == MAIN:
                model = detector.MatteredDetector(needs_baseline=False)
                model.fit_features(x[fit], y[fit]).calibrate_features(x[cal], y[cal])
                require(all(np.isfinite(v).all() for v in (model.w, model.b, model.platt, model.delta)))
                direct = model.proba_features(x[test])
                require(np.allclose(direct, q, atol=1e-9, rtol=0)
                        and np.array_equal(model.abstains(direct), veto))
                q = direct
            p[key][test], ab[key][test] = q, veto
    require(all(np.isfinite(v[ctx["silent"]]).all() for v in p.values()))
    return p, ab


def auc(ctx, old, p):
    return old.person_aucs(ctx["data"], p, ctx["y"], ctx["scored"], ctx["eligible"])


def estimate(x, draws):
    require(np.isfinite(x).all())
    return dict(mean=float(x.mean()), ci95=np.percentile(x[draws].mean(1), [2.5, 97.5]).tolist())


def null_summary(x, observed):
    require(np.isfinite(x).all() and np.isfinite(observed))
    n = int((x >= observed).sum())
    return dict(draws=len(x), mean=float(x.mean()), range95=np.percentile(x, [2.5, 97.5]).tolist(),
                at_least_observed=n, upper_tail=(1+n)/(1+len(x)))


def prepare_null(ctx, old, base):
    rows = np.flatnonzero(ctx["scored"])
    y, person = ctx["y"][rows], ctx["person"][rows]
    e = ctx["blocks"]["E"][rows]
    folds, mix = [], np.zeros((3, 2), int)
    for ids, fit, cal, test in roles(ctx, old):
        masks = [m[rows] for m in (fit, cal, test)]
        word = old.memorability(ctx["data"], ctx["mem"], ids)
        ab = old.design(ctx["blocks"], ("A", "B"), word, ctx["data"])[rows]
        s, _, _ = fit_score(old, ab, y, *masks[:2], np.ones(len(y), bool))
        require(np.allclose(s[masks[2]], base[rows[masks[2]]], rtol=0, atol=1e-9))
        z = np.column_stack([np.ones(len(y)), ab])
        tr = masks[0]
        fitted = z @ np.linalg.lstsq(z[tr], e[tr], rcond=None)[0]
        require(np.isfinite(fitted).all())
        bins = []
        for j, role in enumerate(masks):
            loc = np.flatnonzero(role)
            for b in np.array_split(loc[np.argsort(s[loc], kind="stable")], 10):
                require(len(b) > 0)
                bins.append(b)
                mix[j, 1] += len(b)
                if .15 <= y[b].mean() <= .85:
                    mix[j, 0] += len(b)
        folds.append((ab, fitted, e - fitted, masks, bins))
    groups = [np.flatnonzero(person == i) for i in PEOPLE]
    require(all(len(g) > 1 for g in groups))
    return rows, folds, groups, mix


def donors(rng, groups, circular=False):
    index = np.empty(sum(map(len, groups)), int)
    for g in groups:
        if circular:
            index[g] = np.roll(g, rng.integers(1, len(g)))
        else:
            index[g] = rng.permutation(g)
    return index


def gain_draw(ctx, old, prepared, ref, seed, circular):
    rows, folds, groups, _ = prepared
    rng = np.random.default_rng(seed)
    shifted = donors(rng, groups, True) if circular else None
    p = np.full(len(ctx["y"]), np.nan)
    for ab, fitted, residual, masks, bins in folds:
        src = shifted if circular else donors(rng, bins)
        x = np.column_stack([ab, fitted + residual[src]])
        q, _, _ = fit_score(old, x, ctx["y"][rows], *masks)
        p[rows[masks[2]]] = q
    require(np.isfinite(p[rows]).all())
    return float((auc(ctx, old, p) - ref).mean())


def gates(delta, strict, label, cp, mix_ok):
    valid = .45 <= label[FULL]["mean"] <= .55
    ok = delta["mean"] >= .02 and delta["ci95"][0] > 0 and label["E"]["upper_tail"] <= .05
    cp_valid = -.03 <= cp["mean"] <= .02 and mix_ok
    cp_ok = ok and cp["upper_tail"] <= .05 and delta["mean"] - cp["mean"] >= .02
    strict_ok = ok and strict["ci95"][0] > 0 and strict["mean"] >= .02
    return dict(label_gate=valid, parent=decision(valid, ok), strict=decision(valid, strict_ok),
                conditional=decision(valid and cp_valid, cp_ok))


def decision(valid, ok):
    return ("PASS" if ok else "FAIL") if valid else "INVALID"


def conditional(ctx, old, detector, p, ab):
    draws = old.boot_idx(len(ctx["eligible"]))
    person = {m: auc(ctx, old, v) for m, v in p.items()}
    scores = {m: estimate(v, draws) for m, v in person.items()}
    pairs = [(MAIN, "A"), (BASE, "B"), (FULL, BASE), ("A+B+E_strict", BASE), (MAIN, "O")]
    gains = {f"{a} - {b}": estimate(person[a] - person[b], draws) for a, b in pairs}
    delta = gains[f"{FULL} - {BASE}"]
    strict = gains[f"A+B+E_strict - {BASE}"]
    shuffled = {"E": [], FULL: []}
    for seed in range(1, 100):
        null, _ = predict(ctx, old, detector, seed)
        for m in shuffled:
            shuffled[m].append(auc(ctx, old, null[m]).mean())
    label = {m: null_summary(np.array(v), scores[m]["mean"]) for m, v in shuffled.items()}
    prepared = prepare_null(ctx, old, p[BASE])
    mix = prepared[-1]
    mix_ok = bool(np.all(mix[:, 0] >= .4*mix[:, 1]))

    def control(n, start, circular):
        x = np.array([gain_draw(ctx, old, prepared, person[BASE], start+j, circular)
                      for j in range(1, n+1)])
        result = null_summary(x, delta["mean"])
        result["observed_minus_mean"] = delta["mean"] - result["mean"]
        return result

    cp = control(999, 0, False)
    timing = control(199, 23000, True)
    verdicts = gates(delta, strict, label, cp, mix_ok)
    mask = ctx["scored"]
    q, y = p[MAIN][mask], ctx["y"][mask]
    bins = np.digitize(q, np.linspace(0, 1, 11)[1:-1])
    ece = float(np.abs(np.bincount(bins, weights=y-q)).sum()/len(y))
    quality = dict(ece=ece, brier=float(np.mean((y-q)**2)), abstention=float(ab[MAIN][mask].mean()),
                   offline_flag=bool(scores[MAIN]["ci95"][0] > .5 and ece <= .1))
    return dict(eligible=len(ctx["eligible"]), scored_rows=int(mask.sum()), auc=scores, gains=gains, detector=quality,
                shuffled_labels=label, residual_shuffle=cp, mix_gate=mix_ok,
                null_mean_gate=-.03 <= cp["mean"] <= .02,
                within_person_shift=timing, verdicts=verdicts)


def priority(q, veto, order):
    """Random order supplies both tie breaks and any abstained fills."""
    require(q.shape == veto.shape == order.shape and ((q >= 0) & (q <= 1)).all())
    key = np.take_along_axis(np.where(veto, np.inf, -q), order, axis=1)
    return np.take_along_axis(order, np.argsort(key, axis=1, kind="stable"), axis=1)


def select(order, k):
    mask = np.zeros(order.shape, bool)
    np.put_along_axis(mask, order[:, :k], True, axis=1)
    require((mask.sum(axis=1) == k).all())
    return mask


def supported(cell):
    return cell.sum() >= 10 and cell.any(axis=1).sum() >= 5


def releasable(mask, truth, previous):
    tests = [mask, ~mask] + [mask ^ prior for prior in previous]
    return all(supported(group & outcome) for group in tests for outcome in (truth, ~truth))


def shift_counts(q, veto, order, truth, valid):
    # Roll on the full 120-item clock. Use the original tie order at recipient positions.
    counts = []
    for j in range(1, 101):
        offset = np.random.default_rng([2302, j]).integers(10, 111, size=(len(q), 1))
        idx = (np.arange(120) - offset) % 120
        ranking = priority(np.take_along_axis(q, idx, axis=1),
                           np.take_along_axis(veto, idx, axis=1), order)
        ordered = np.take_along_axis(truth, ranking[valid], axis=1)
        counts.append(ordered.cumsum(axis=1)[:, [3, 7, 15]])
    return np.stack(counts)


def rank_screen(valid, diffs, shifted):
    def beats(name):
        item = diffs[name]
        return item is not None and item["ci95"][0] > 0

    if diffs["chance"] is None:
        return dict(chance=None, robustness=None)
    chance = beats("chance")
    others = ("A", "O+B", BASE, "shifted")
    robust = None
    if all(diffs[m] is not None for m in others):
        robust = decision(valid, chance and all(beats(m) for m in others) and shifted["upper_tail"] <= .05)
    return dict(chance=decision(valid, chance), robustness=robust)


def ranking(ctx, old, p, ab, label_gate):
    def matrix(v):
        return v[ctx["silent"]].reshape(len(PEOPLE), 120)

    random = np.stack([np.random.default_rng([2301, int(i)]).permutation(120) for i in PEOPLE])
    orders = {m: priority(matrix(p[m]), matrix(ab[m]), random) for m in RANKERS}
    orders["random"] = random
    labels = matrix(ctx["data"]["lab"])
    remember = labels == old.R
    valid = np.isin(labels, (old.R, old.K, old.F)).all(1) & remember.any(1) & (~remember).any(1)
    truth = remember[valid]
    n = len(truth)
    require(n >= 20)
    draws = np.random.default_rng(2303).integers(0, n, (10000, n))
    total = truth.sum(1)
    # Chance precision times 120*n is the included remember count. Subtracting
    # it from the published cohort total can expose the excluded outcomes.
    # Never release that estimate or its interval for a partial cohort.
    chance_precision = estimate(total/120, draws) if valid.all() else None
    shifted = shift_counts(matrix(p[MAIN]), matrix(ab[MAIN]), random, truth, valid)
    tables, prior = {}, {m: [] for m in orders}
    for k in (8, 4, 16):
        hits = {m: select(order[valid], k) for m, order in orders.items()}
        uniform = np.floor((np.arange(k)+.5)*120/k).astype(int)
        hits["uniform"] = np.broadcast_to(np.isin(np.arange(120), uniform), truth.shape)
        # Contrasts and decisions use coverage only. Its chance denominator
        # is the fixed candidate budget, independent of outcome prevalence.
        coverage = {"chance": np.full(n, k/120)}
        arms = {"chance": dict(coverage=estimate(coverage["chance"], draws),
                               precision=chance_precision)}
        for m, mask in hits.items():
            if not releasable(mask, truth, prior.get(m, [])):
                arms[m] = None
                continue
            if m in prior:
                prior[m].append(mask)
            count = (truth & mask).sum(1)
            coverage[m] = count/total
            arms[m] = dict(hits=int(count.sum()), slots=n*k, coverage=estimate(coverage[m], draws),
                           precision=estimate(count/k, draws))
        control = None
        if MAIN in coverage:
            sh = shifted[:, :, (4, 8, 16).index(k)] / total
            coverage["shifted"] = sh.mean(0)
            control = null_summary(sh.mean(1), coverage[MAIN].mean())
            control["coverage"] = estimate(coverage["shifted"], draws)
            control["precision"] = estimate((sh*total/k).mean(0), draws)
        diffs = {m: estimate(100*(coverage[MAIN]-coverage[m]), draws)
                 if MAIN in coverage and m in coverage else None
                 for m in (*arms, "shifted") if m != MAIN}
        tables[str(k)] = dict(arms=arms, shifted=control, detector_minus_pp=diffs)
        if k == 8:
            screens = rank_screen(label_gate, diffs, control)
    return dict(endpoint="coverage of later remember responses", people=n, pool_size=120,
                primary_budget=8, budgets=tables, screens=screens,
                observed_dwell="unavailable", encoding_rt="unavailable")


def run(root):
    spec, sources = verify()
    old, detector = dependencies()
    pins = spec["sha256_bytes"]
    data = load(root, pins, old, detector)
    ctx = prepare(data, old)
    p, ab = predict(ctx, old, detector)
    check = conditional(ctx, old, detector, p, ab)
    rank = ranking(ctx, old, p, ab, check["verdicts"]["label_gate"])
    load(root, pins, old, detector, audit=True)
    require(verify() == (spec, sources))
    provenance = dict(freeze_sha256_lf=LOCK, software_sha256_lf=sources,
                      protocol_sha256_lf=spec["sha256_lf"][(HERE / "prereg.md").relative_to(ROOT).as_posix()],
                      source=spec["dataset"], licence=spec["licence"], inputs_sha256=pins,
                      versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__))
    return dict(status="complete", provenance=provenance, cohort=38, bootstrap_draws=10000,
                conditional=check, selection=rank)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="fresh private run tag")
    tag = parser.parse_args(argv).output
    try:
        require(re.fullmatch("[a-z0-9][a-z0-9-]{0,47}", tag) and not Path(tag).is_reserved())
        require(all(os.getenv(k) == "1" for k in THREADS) and all(os.getenv(k) == "-1" for k in MASKS))
        root = Path(os.getenv("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        out = root / "derived" / HERE.name / tag
        require(not out.is_relative_to(ROOT) and out.resolve() == out)
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        rc = 0
        try:
            with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                payload = json.dumps(run(root), allow_nan=False, indent=2) + "\n"
        except (Exception, SystemExit):
            rc = 1
            payload = '{"status":"invalid"}\n'
        with (out / "aggregate.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(payload)
    except (Exception, SystemExit):
        rc = 1
    print("Study or output gate failed." if rc else "Complete. Review the private aggregate.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
