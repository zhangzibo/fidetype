"""B1b. Separate fit and score processes. Only aggregate JSON goes to stdout.

fit --private NEW_LOCAL_DIRECTORY > results/manifest.json
score --private SAME_DIRECTORY > results/summary.json
Commit the reviewed manifest before score. Never use a repo or B1 directory for private output.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
from types import SimpleNamespace

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
for key in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES"):
    os.environ[key] = "-1"

import numpy as np
import scipy
from scipy import optimize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
B1 = HERE.parent / "2026-11-24-b1-memory-state-gate"
BASE = "994212f4008c25584c87562cd4742bdc06cf7918"
G = SimpleNamespace(**runpy.run_path(str(B1 / "b1gate.py")))
ARMS = ("main", "b0", "b0n", "p0")
NOISE = ("n2", "n3a", "n3b")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_minimize(*args, **kwargs):
    fit = optimize.minimize(*args, **kwargs)
    require(fit.success and np.isfinite(fit.x).all() and np.isfinite(fit.fun), "optimizer failed")
    return fit


# Only the private runpy namespace changes. Preserve B1's objectives and options.
G.fit_logreg.__globals__["optimize"] = SimpleNamespace(minimize=checked_minimize)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def check_file(path, ref="HEAD"):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    rel = path.relative_to(ROOT).as_posix()
    saved = subprocess.check_output(["git", "show", f"{ref}:{rel}"], cwd=ROOT)
    require(data == saved, "missing or changed committed file")
    return digest(data)


def feature_name(rank, number, mode):
    require(mode in ("sample", "onset") and type(rank) is int and type(number) is int,
            "invalid session metadata")
    suffix = "" if mode == "sample" else "_onset"
    return f"r{rank:02d}_ses{number}{suffix}.npz"


def verify_inventory(cache, original, roster):
    local = json.loads((cache / "gate.json").read_bytes())
    inventory = local.pop("features_sha256", None)
    require(encode(local) == encode(original), "B1 public projection mismatch")
    require(isinstance(inventory, dict) and inventory, "missing private feature inventory")
    actual = {p.name: digest(p.read_bytes()) for p in (cache / "feat").glob("r*.npz")}
    require(actual == inventory, "feature inventory mismatch")
    required = [feature_name(c["rank"], s["session"], original["index_mode"])
                for c in roster for s in c["sessions"]]
    require(len(required) == len(set(required)) == original["n_sessions"] and set(required) <= set(actual),
            "selected session missing or duplicated")
    return actual


def provenance(cache):
    code = [HERE / "b1b.py", HERE / "test_b1b.py"]
    gate = B1 / "results/gate.json"
    inherited = [gate, B1 / "b1gate.py", ROOT / "src/fidetype/trust/precision_bound.py",
                 ROOT / "src/fidetype/trust/conformal.py", ROOT / "src/fidetype/utils/binomial.py"]
    plan = check_file(HERE / "plan.md")
    hashes = [check_file(p) for p in code] + [check_file(p, BASE) for p in inherited]
    original = json.loads(gate.read_bytes())
    require(original["a0"]["pass"], "B1 A0 failed")
    meta = (cache / "subjects.json").read_bytes()
    roster = json.loads(meta)["subjects"]
    actual = verify_inventory(cache, original, roster)
    env = [platform.python_version(), platform.machine(), sys.platform, np.__version__, scipy.__version__]
    return dict(plan=plan, code=digest(encode(hashes)), environment=digest(encode(env)),
                inputs=digest(encode([actual, digest(meta)]))), original, roster


def order_mask(subject, number, lists):
    def key(x):
        return digest(f"fidetype-b1/{subject}/ses-{number}/{int(x)}".encode())
    ranked = sorted(np.unique(lists), key=key)
    return np.isin(lists, ranked[:len(ranked) // 3] if len(ranked) >= 3 else ranked)


def load_person(folder, record, mode, scoring):
    """Only the frozen channel screen and length can inspect test arrays before scoring."""
    rank = record["rank"]
    numbers = [s["session"] for s in record["sessions"]]
    require(len(numbers) >= 3 and numbers == sorted(set(numbers)), "invalid session order")
    data = []
    for number in numbers:
        test = number == numbers[-1]
        with np.load(folder / feature_name(rank, number, mode), allow_pickle=False) as z:
            row = {k: z[k] for k in ("labels", "main", "p0") + (NOISE if test else ())}
            if not test or scoring:
                row.update({k: z[k] for k in ("y", "lst", "sp")})
            data.append(row)
    common = set.intersection(*(set(row["labels"]) for row in data))
    for row in data:
        for key in ("main", "p0", *NOISE):
            if key in row:
                finite = np.isfinite(row[key]).all(axis=(0, 2))
                common.intersection_update(row["labels"][finite])
    require(common, "empty channel mask")
    lengths = [len(row["main"]) for row in data]
    require(min(lengths) > 0, "empty session")
    for row, n in zip(data, lengths):
        if "y" not in row:
            continue
        require(row["y"].shape == (n,) and np.isin(row["y"], [0, 1]).all(), "invalid labels")
        ix = [list(row["labels"]).index(ch) for ch in sorted(common)]
        for key in ("main", "p0", *NOISE):
            if key in row:
                row[key] = row[key][:, ix, :].reshape(n, -1).astype(float)
        x = np.column_stack((row["sp"][:, None] == np.arange(1, 13), row["lst"].astype(float)))
        sd = x.std(axis=0)
        row["b0"] = np.divide(x - x.mean(axis=0), sd, out=np.zeros_like(x), where=sd > 0)
        row["b0n"] = np.column_stack((row["main"], row["b0"]))
    cal = data[-2]
    return dict(rank=rank, lengths=lengths, sessions=numbers,
                order=order_mask(record["subject"], numbers[-2], cal["lst"]),
                train={k: np.vstack([r[k] for r in data[:-2]]) for k in ARMS}, cal=cal,
                test=data[-1] if scoring else None,
                labels=np.concatenate([r["y"] if "y" in r else np.full(n, -1)
                                       for r, n in zip(data, lengths)]).astype(int))


def layout(people):
    offset = 0
    for person in people:
        sizes = person["lengths"]
        sessions = np.split(np.arange(offset, offset + sum(sizes)), np.cumsum(sizes)[:-1])
        order = person["order"]
        person["slots"] = sessions
        person["roles"] = [np.concatenate(sessions[:-2]), sessions[-2][order],
                           sessions[-2][~order], sessions[-1]]
        offset += sum(sizes)
    return np.concatenate([p["labels"] for p in people])


def strata(people, labels):
    bins = defaultdict(list)
    excluded = Counter()
    for i, person in enumerate(people):
        slots = person["roles"][1]
        if len(slots):
            bins[min(9, 10 * int(labels[slots].sum()) // len(slots))].append(i)
        else:
            excluded["no_order"] += 1
    keep = {}
    for j, group in bins.items():
        sizes = np.array([[len(role) for role in people[i]["roles"]] for i in group])
        bad = np.flatnonzero(2 * sizes.max(axis=0) > sizes.sum(axis=0))
        if bad.size:
            excluded[("train", "order", "certify", "test")[bad[0]]] += len(group)
        else:
            keep[j] = group
    return keep, dict(excluded)


def permutation(people, bins, kind, seed):
    m = np.arange(sum(sum(p["lengths"]) for p in people))
    if kind == "n1":
        rng = np.random.default_rng([seed, 2026])
        for p in people:
            for slots in p["slots"]:
                m[slots] = rng.permutation(slots)
    elif kind == "n6":
        for j, group in bins.items():
            for r in range(4):
                rng = np.random.default_rng([seed, 2026, 6, j, r])
                active = [i for i in group if len(people[i]["roles"][r])]
                if not active:
                    continue
                blocks = [rng.permutation(people[i]["roles"][r]) for i in rng.permutation(active)]
                slots = np.concatenate(blocks)
                owners = np.repeat(np.arange(len(blocks)), list(map(len, blocks)))
                largest = max(map(len, blocks))
                shift = rng.integers(largest, len(slots) - largest + 1)
                require(np.all(owners != np.roll(owners, -shift)), "self donor")
                m[slots] = np.roll(slots, -shift)
                require(np.array_equal(np.sort(m[slots]), np.sort(slots)), "invalid donor mapping")
    return m


def fit_one(p, labels, arm):
    train, order, cert, _ = p["roles"]
    yt, yo, yc = labels[train], labels[order], labels[cert]
    require(all(np.isin(y, [0, 1]).all() for y in (yt, yo, yc)), "held-out label in fit")
    b = float(yo.mean()) if len(yo) else None
    model = dict(base=b, plus=None, minus=None)
    if len(np.unique(yt)) < 2:
        return dict(model, reason="single_train"), None
    dec = G.fit_logreg(p["train"][arm], yt)
    model.update(w=dec.w, intercept=dec.b)
    if len(np.unique(yo)) < 2:
        return dict(model, reason="single_order" if len(yo) else "empty_order"), None
    logits = dec.logit(p["cal"][arm])
    scale = G.fit_platt(logits[p["order"]], yo)
    model.update(platt=[scale.a, scale.b])
    prob = scale(logits)
    pc = prob[~p["order"]]
    for sign, target, scores, wrong in (("plus", b + .10, prob, 0), ("minus", 1 - b + .05, 1 - prob, 1)):
        model[sign + "_target"] = target
        if not len(yc) or target >= 1:
            model[sign + "_reason"] = "no_certify" if not len(yc) else "target_outside"
            continue
        fit = G.fit_gate(scores[p["order"]], yo == wrong, scores[~p["order"]], yc == wrong,
                         target, delta=.10 / 30)
        model[sign] = fit["lambda"]
        if fit["lambda"] is None:
            model[sign + "_reason"] = "uncertified"
    return model, (pc, yc)


def fit_bundle(people, draws=20):
    labels = layout(people)
    bins, excluded = strata(people, labels)
    matched = sorted(i for group in bins.values() for i in group)
    all_ids = list(range(len(people)))
    cases = [(arm, arm, all_ids, 0) for arm in ARMS]
    for key, ids in (("n1", all_ids), ("n6", matched)):
        if ids:
            cases.extend((f"{key}-{seed}", "main", ids, seed) for seed in range(draws))
    meta = dict(matched=matched, excluded=excluded, cases={},
                roles=[dict(sessions=p["sessions"], lengths=p["lengths"], order=p["order"].tolist())
                       for p in people])
    arrays = {}
    for name, arm, ids, seed in cases:
        m = permutation(people, bins, name.split("-")[0], seed)
        arrays[name] = m
        models, offers = [], []
        y = labels[m]
        for i in ids:
            model, offer = fit_one(people[i], y, arm)
            if "w" in model:
                arrays[f"{name}_{i}"] = model.pop("w")
            models.append(model)
            if offer is not None and len(offer[0]):
                offers.append(offer)
        q = G.fit_offer(*(np.concatenate(v) for v in zip(*offers))) if offers else None
        meta["cases"][name] = dict(arm=arm, ids=ids, models=models, q=1. if q == math.inf else q)
    for i, p in enumerate(people):
        n = p["lengths"][-1]
        if n > 1:
            j = np.random.default_rng([p["rank"], 7, 5]).integers(0, n - 1, size=n)
            arrays[f"n4_{i}"] = j + (j >= np.arange(n))
    arrays["metadata"] = np.frombuffer(encode(meta), dtype=np.uint8)
    return arrays

def predict(people, labels, arrays, name, case, transform=None):
    rows = {}
    y = labels[arrays[name]]
    for i, model in zip(case["ids"], case["models"], strict=True):
        person = people[i]
        key = f"{name}_{i}"
        target = y[person["roles"][3]]
        require(np.isin(target, [0, 1]).all(), "missing test labels")
        score = prob = None
        if key in arrays:
            features = transform if transform in NOISE else case["arm"]
            score = G.LogReg(arrays[key], model["intercept"]).logit(person["test"][features])
            require(np.isfinite(score).all(), "invalid test logit")
            if "platt" in model:
                prob = G.Platt(*model["platt"])(score)
        if transform == "n4" and score is not None:
            ix = arrays[f"n4_{i}"]
            score = score[ix]
            if prob is not None:
                prob = prob[ix]
        if transform == "n5":
            score = np.full(len(target), model["base"]) if model["base"] is not None else None
            if prob is not None:
                prob = score
        flags = {}
        for sign in ("plus", "minus"):
            flags[sign] = (np.zeros(len(target), bool) if prob is None else
                           G.flags(prob if sign == "plus" else 1 - prob, model[sign]))
        offer = None
        if prob is not None and case["q"] is not None:
            yes, no = G.offer_sets(prob, case["q"])
            offer = (len(target), int(np.where(target, yes, no).sum()), int((yes ^ no).sum()))
        rows[i] = dict(y=target, score=score, model=model, offer=offer, **flags)
    return rows


def interval(values):
    valid = values[np.isfinite(values)]
    if not valid.size:
        return dict(ci=[None, None], lower=None, upper=None, omitted=len(values))
    a, b, c, d = np.percentile(valid, [2.5, 5, 95, 97.5])
    return dict(ci=[float(a), float(d)], lower=float(b), upper=float(c), omitted=len(values)-len(valid))


def ratio(num, den):
    return np.divide(num, den, out=np.full_like(num, np.nan, dtype=float), where=den > 0)


def direction(rows, sign, draws):
    n = np.array([len(row["y"]) for row in rows])
    f = np.array([row[sign].sum() for row in rows])
    y = [row["y"] == int(sign == "plus") for row in rows]
    right = np.array([(row[sign] & hit).sum() for row, hit in zip(rows, y)])
    positives = np.array([hit.sum() for hit in y])
    base = np.array([row["model"]["base"] or 0. for row in rows])
    if sign == "minus":
        base = 1 - base
    total, flags, wrong = int(n.sum()), int(f.sum()), int((f-right).sum())
    reasons = Counter(row["model"].get("reason") or row["model"].get(sign + "_reason", "certified")
                      for row in rows)
    out = dict(words=total, flags=flags, wrong=wrong, flaggers=int((f > 0).sum()),
               reasons=dict(reasons), certified=reasons["certified"],
               flag_cp=[G.cp_lo(flags, total), G.cp_up(flags, total)],
               wrong_cp=[G.cp_lo(wrong, flags), G.cp_up(wrong, flags)])
    # Prepend the point estimate. The same sampled people index every arm.
    def sums(v):
        return np.r_[v.sum(), v[draws].sum(axis=1)]
    nf, nn, nr = sums(f), sums(n), sums(right)
    precision = ratio(nr, nf)
    metrics = dict(flag_rate=nf / nn, wrong_rate=ratio(nf - nr, nf), precision=precision,
                   pooled_excess=precision - sums(positives) / nn)
    for key, baseline in (("order", base), ("test", positives / n)):
        diff = right - f * baseline
        metrics[key + "_excess"] = ratio(sums(diff), nf)
        metrics[key + "_equal"] = ratio(sums(diff / np.maximum(f, 1)), sums(f > 0))
    for key, values in metrics.items():
        out[key] = float(values[0]) if np.isfinite(values[0]) else None
        out[key + "_boot"] = interval(values[1:])
    return out


def summarize(pred, ids, draws):
    rows = [pred[i] for i in ids]
    auc = np.array([G.auc(row["score"], row["y"]) if row["score"] is not None else np.nan
                    for row in rows])
    if np.isfinite(auc).all() and np.ptp(auc) == 0:
        test = dict(n=len(auc), mean=float(auc[0]), sd=0. if len(auc) > 1 else None,
                    t=None, p_two_sided=None, p_one_sided=None)
    else:
        test = G.ttest_vs_half(auc)
    for k, v in test.items():
        if v is not None and not math.isfinite(v):
            test[k] = None
    sampled = auc[draws]
    test["boot"] = interval(ratio(np.nansum(sampled, axis=1), np.isfinite(sampled).sum(axis=1)))
    offer = np.sum([row["offer"] or (0, 0, 0) for row in rows], axis=0)
    count = int(offer[0])
    return dict(people=len(rows), auc=test,
                offer=dict(words=count, coverage=float(offer[1]/count) if count else None,
                           singleton=float(offer[2]/count) if count else None),
                **{sign: direction(rows, sign, draws) for sign in ("plus", "minus")})


def screen(group):
    real, noise = group["main"]["plus"], group["n3b"]["plus"]
    shuffle = group.get("n4", {}).get("plus")
    safe = (noise["flag_rate"] <= .1 and noise["flag_cp"][1] <= .2
            and noise["flag_rate_boot"]["ci"][1] <= .2)
    complete = shuffle is not None
    if shuffle and shuffle["flags"]:
        safe &= shuffle["test_excess"] <= .05
    useful = real["flag_rate"] >= .05
    if real["flags"]:
        a, b = (real[k + "_excess_boot"]["ci"][0] for k in ("order", "test"))
        complete &= a is not None and b is not None
        safe &= real["order_excess"] >= .10 and (a is None or a >= 0)
        useful &= b is not None and b > 0
    return dict(safe=safe, useful=useful, complete=complete,
                noise_ratio=noise["flag_rate"]/real["flag_rate"] if real["flags"] else None)


def verdict(full, matched, counts):
    main = full["main"]
    a = main["auc"]
    checks = [screen(full)] + ([screen(matched)] if matched else [])
    if (a["n"] != main["people"] or a["mean"] < .55 or a["p_two_sided"] is None
            or a["p_two_sided"] >= .01):
        return "N"
    if any(n > 4 for n in counts.values()) or not all(c["safe"] for c in checks):
        return "C"
    if not matched or not all(c["complete"] for c in checks):
        return "incomplete"
    return "A" if all(c["useful"] for c in checks) else "B"


def evaluate(people, arrays, boots=10000):
    labels = layout(people)
    meta = json.loads(arrays["metadata"].tobytes())
    cases = meta["cases"]
    ids = list(range(len(people)))
    matched = meta["matched"]
    for p, stored in zip(people, meta["roles"], strict=True):
        require(stored == dict(sessions=p["sessions"], lengths=p["lengths"], order=p["order"].tolist()),
                "role mismatch")
    def samples(group):
        return np.random.default_rng(0).integers(len(group), size=(boots, len(group)))
    dfull = samples(ids)
    dmatch = samples(matched) if matched else None
    predictions = {arm: predict(people, labels, arrays, arm, cases[arm]) for arm in ARMS}
    for kind in (*NOISE, "n4", "n5"):
        if kind != "n4" or all(p["lengths"][-1] >= 2 for p in people):
            predictions[kind] = predict(people, labels, arrays, "main", cases["main"], kind)
    def group_report(group, draws):
        result = {name: summarize(pred, group, draws) for name, pred in predictions.items()}
        for name in ("n2", "n3a"):
            same, corr = [], []
            for i in group:
                x, y = predictions["main"][i], predictions[name][i]
                same.extend(x["plus"] == y["plus"])
                if x["score"] is not None and np.std(x["score"]) and np.std(y["score"]):
                    corr.append(np.corrcoef(x["score"], y["score"])[0, 1])
            result[name].update(agreement=float(np.mean(same)), correlated_people=len(corr),
                                correlation=float(np.mean(corr)) if corr else None)
        result["screen"] = screen(result)
        return result
    full = group_report(ids, dfull)
    subset = group_report(matched, dmatch) if matched else None
    nulls = {}
    for name, case in cases.items():
        if name in ARMS:
            continue
        pred = predict(people, labels, arrays, name, case)
        nulls[name] = summarize(pred, case["ids"], dmatch if name.startswith("n6-") else dfull)
    counts = {kind: sum(r["plus"]["certified"] > 0 for name, r in nulls.items() if name.startswith(kind))
              for kind in ("n1", "n6") if kind == "n1" or matched}
    b0 = full["b0"]["plus"]
    return dict(full=full, matched=subset, excluded=meta["excluded"], nulls=nulls, any_certificate=counts,
                unmatched_words=full["main"]["plus"]["words"] - (subset["main"]["plus"]["words"] if subset else 0),
                behaviour_qualifier=bool(b0["certified"] and b0["flags"] >= full["main"]["plus"]["flags"]),
                outcome=verdict(full, subset, counts))


def bundle_path(private, cache):
    folder = private.resolve()
    for protected in (ROOT, cache.resolve()):
        require(not folder.is_relative_to(protected), "private output must be separate")
    return folder / "frozen.npz"


def verify(bundle, manifest, provenance_fields):
    require(manifest == dict(provenance_fields, bundle=digest(bundle)), "freeze mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("fit", "score"))
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    cache = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "derived/b1-penn-ram-fr1"
    path = bundle_path(args.private, cache)
    scoring = args.stage == "score"
    fields, original, roster = provenance(cache)
    if scoring:
        frozen = HERE / "results/manifest.json"
        check_file(frozen)
        bundle = path.read_bytes()
        verify(bundle, json.loads(frozen.read_bytes()), fields)
    require([c["rank"] for c in roster] == list(range(1, 31)), "cohort mismatch")
    people = [load_person(cache / "feat", c, original["index_mode"], scoring) for c in roster]
    if scoring:
        with np.load(io.BytesIO(bundle), allow_pickle=False) as z:
            report = evaluate(people, dict(z))
    else:
        arrays = fit_bundle(people)
        path.parent.mkdir(exist_ok=False)
        with path.open("xb") as target:
            np.savez(target, **arrays)
        report = dict(fields, bundle=digest(path.read_bytes()))
    print(encode(report).decode())


if __name__ == "__main__":
    main()
