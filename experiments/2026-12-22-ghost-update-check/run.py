"""One-shot offline probability update challenge. No detector or policy writes."""
import argparse
from collections import Counter
import hashlib
import io
from itertools import permutations
import json
import os
from pathlib import Path
import platform
import re
import sys

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = "2026-12-21-ghost-iwane-fresh"
REFERENCE = "2026-12-21-ghost-conformal"
LOCK = "72d0d5e19d6f1dadd9baa88a60b347bf36d4234930d06a815c99281e6b5c8595"
ARMS = ("clean", "invert", "shuffle", "noise", "repair")


def require(ok):
    if not ok:
        raise ValueError("invalid study input")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(path):
    return digest(path.read_bytes().replace(b"\r\n", b"\n"))


def provenance():
    require(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
    require(all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    lock = HERE / "freeze.json"
    require(source(lock) == LOCK)
    pins = json.loads(lock.read_bytes())["sha256_lf"]
    require(all(source(ROOT / k) == h for k, h in pins.items()))
    return dict(freeze_sha256_lf=LOCK, code_sha256_lf=source(HERE / "run.py"),
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, threads=1)


def parent_checks(folder):
    record = json.loads((folder / "results/summary.json").read_bytes())
    frozen = json.loads((folder / "freeze.json").read_bytes())["sha256"]
    original = (folder / "run.py").read_bytes().replace(b"\r\n", b"\n")
    require(record["run_py_sha256"] in {digest(original), digest(original.replace(b"\n", b"\r\n"))}
            and record["frozen_hashes"] == frozen and record["prereg_sha256"] == frozen["prereg.md"])
    gates = record["integrity"]
    require(set(gates["I0"]) == set(frozen) | {"label_counts_output"}
            and all(gates["I0"].values()) and all(gates[k] for k in ("I1", "I2", "I3", "I4_pass")))
    return record["primary"]


def private_bytes(path):
    require(path.resolve(strict=True) == path and path.stat().st_nlink == 1)
    return path.read_bytes()


def inputs(base):
    # Authenticate the whole cache before decoding any archive members.
    ref = ROOT / "experiments" / REFERENCE
    sources = {name: source(ref / name) for name in ("run.py", "conformal_replay.py")}
    freeze = source(ref / "freeze.json")
    pairs = set()
    for folder in (base / REFERENCE).iterdir():
        if not folder.is_dir() or not all((folder / k).is_file() for k in ("aggregate.json", "receipt.json")):
            continue
        receipt = json.loads(private_bytes(folder / "receipt.json"))
        info = receipt["provenance"]
        if info["freeze_sha256_lf"] == freeze and info["sources_sha256_lf"] == sources:
            pairs.add(tuple(receipt["input_sha256"][s] for s in ("S2", "S3")))
    raw = tuple(private_bytes(base / PARENT / f"per_trial_primary_{s}.npz") for s in ("S2", "S3"))
    require(pairs == {tuple(map(digest, raw))})
    return raw


def load(raw, parent):
    visits, indices = [], []
    for data, key, n in zip(raw, ("S2", "S3"), (3840, 3483), strict=True):
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            require(len(z.files) == len(set(z.files)))
            person, idx, y, p, veto = (z[k] for k in ("person", "index", "y", "M0__p", "M0__abstain"))
        require(person.shape == idx.shape == y.shape == p.shape == veto.shape == (n,)
                and person.dtype.kind == idx.dtype.kind == "i" and y.dtype.kind in "ib"
                and p.dtype == np.float64 and veto.dtype == bool and np.isin(y, [0, 1]).all()
                and np.all((p >= 0) & (p <= 1)) and np.all(idx >= 0)
                and np.array_equal(np.unique(person), np.arange(16)) and np.all(person[1:] >= person[:-1]))
        ref = parent[key]
        m0 = ref["maps"]["M0"]
        require(ref["n_R"] == n and ref["n_R_err"] == int(y.sum())
                and abs(m0["brier"] - np.mean((p - y)**2)) <= 1e-8
                and abs(m0["abstain_rate"] - veto.mean()) <= 1e-8)
        visits.append([(idx[person == i], p[person == i], y[person == i].astype(int),
                        veto[person == i]) for i in range(16)])
        indices.append(idx)
    require(np.unique(np.concatenate(indices)).size == sum(map(len, indices)))
    people = list(zip(*visits))
    for pair in people:
        order = np.concatenate([row[0] for row in pair])
        require(np.all(order[1:] > order[:-1]))
    return [[row[1:] for row in pair] for pair in people]


def supplied(y, person, visit, arm):
    require(arm in range(4))
    rng = np.random.default_rng([1221, person, visit, arm])
    if arm == 1:
        return 1 - y
    if arm == 2:
        return rng.permutation(y)
    labels = y.copy()
    if arm == 3:
        labels[rng.choice(len(y), size=len(y)//5, replace=False)] ^= 1
    return labels


def fit(x, y):
    design = np.column_stack((x, np.ones_like(x)))
    prior = np.array([1., 0.])

    def objective(w):
        z = design @ w
        d = w - prior
        loss = np.mean(np.logaddexp(0, z) - y*z) + .005 * (d @ d)
        grad = design.T @ (expit(z) - y) / len(x) + .01*d
        return loss, grad

    # Saturated probabilities can require more than 20 line-search steps.
    result = minimize(objective, prior, method="L-BFGS-B", jac=True,
                      options={"maxiter": 500, "maxls": 60, "gtol": 1e-10, "ftol": 1e-14})
    require(result.success and np.isfinite(result.x).all() and np.max(np.abs(result.jac)) <= 1e-6)
    return result.x


def brier(p, y):
    return float(np.mean((p - y)**2))


def gate(labels, slope, old, new, truth):
    def enough(y):
        return min(np.count_nonzero(y == 0), np.count_nonzero(y == 1)) >= 3

    return bool(enough(labels) and enough(truth) and slope > 0
                and brier(old, truth) - brier(new, truth) >= .001
                and abs((truth - new).mean()) <= abs((truth - old).mean()) + .01)


def propose(p, fit_y, check_y, person, visit):
    """Return frozen decisions and audit forecasts without access to audit labels."""
    m = len(fit_y)
    require(len(check_y) == m and 40 <= m == len(p)//3)
    x = logit(np.clip(p, 1e-6, 1-1e-6))
    old = p[m:]
    require(not gate(fit_y, 1., old[:m], old[:m], check_y))
    cases = []
    for j in range(4):
        labels = supplied(fit_y, person, visit, j)
        a, b = fit(x[:m], labels)
        q = expit(a*x[m:] + b)
        require(np.isfinite(q).all())
        cases.append((old[m:], q[m:], gate(labels, a, old[:m], q[:m], check_y)))
    shifted = expit(x[m:] + 2.)
    cases.append((shifted[m:], old[m:], gate(fit_y, 1., shifted[:m], old[:m], check_y)))
    return cases


def safe(mask):
    """The leading axis always identifies whole people, including both visits."""
    return np.count_nonzero(mask.reshape(16, -1).any(axis=1)) not in (1, 2)


def split_safe(mask):
    return safe(mask) and safe(~mask)


def counts(delta, accepted):
    harm, useful = delta >= .002, delta <= -.002
    classes = dict(harmful=harm, useful=useful, indeterminate=~(harm | useful))
    if not all(split_safe(m) for m in classes.values()):
        return None
    result = {}
    for name, mask in classes.items():
        refused, kept = mask & ~accepted, mask & accepted
        n = int(mask.sum())
        item = result[name] = dict(total=n)
        if safe(refused) and safe(kept):
            k = int(refused.sum())
            item.update(refused=k, accepted=n-k, refusal_rate=k/n if n else None)
            if name == "harmful":
                item["loss_fraction_refused"] = float(delta[refused].sum()/delta[mask].sum()) if n else None
    return result


def complete(table):
    return table is not None and all("refused" in cell for cell in table.values())


def interval(values, boot):
    require(values.shape == (16,) and np.isfinite(values).all())
    return dict(mean=float(values.mean()), ci95=np.quantile(values[boot].mean(axis=1), [.025, .975]).tolist())


def policies(old, new, accepted, expected, boot, release):
    def by_person(x):
        return x.reshape(16, -1).mean(axis=1)

    values = dict(always_keep=by_person(old), always_accept=by_person(new))
    out = {k: interval(v, boot) for k, v in values.items()}
    if release:
        gated = by_person(np.where(accepted, new, old))
        values["random"] = by_person(old + expected * (new - old))
        out.update(gated=interval(gated, boot), random=interval(values["random"], boot),
                   gains={k: interval(v - gated, boot) for k, v in values.items()})
    return out


def assignments(accepted):
    require(accepted.shape == (16, 2, 4))
    orders = np.array(list(permutations(range(4))))
    indices = np.random.default_rng(1222).integers(0, 24, size=(9999, 16, 2))
    return np.take_along_axis(accepted[None], orders[indices], axis=-1)


def matched(old, new, accepted):
    def loss(bits):
        matrix = np.ascontiguousarray(np.where(bits, new, old))
        return matrix.reshape(-1, 16, 8).mean(axis=2).mean(axis=1)

    observed = loss(accepted)[0]
    null = loss(assignments(accepted))
    count = int((null <= observed).sum())
    return dict(draws=len(null), observed=float(observed), mean=float(null.mean()),
                range95=np.quantile(null, [.025, .975]).tolist(), at_or_below=count,
                lower_tail=(1 + count)/(1 + len(null)))


def screen(delta, table, repair, losses, reference):
    if (not table or not repair or not reference or "refused" not in table["harmful"]
            or "refused" not in table["useful"] or "refused" not in repair["useful"]):
        return "insufficient_evidence"
    for mask in (delta[:, :, :4] >= .002, delta[:, :, :4] <= -.002, delta[:, :, 4] <= -.002):
        if mask.sum() < 10 or mask.reshape(16, -1).any(axis=1).sum() < 5:
            return "insufficient_evidence"
    harm = table["harmful"]
    passed = (harm["refusal_rate"] >= .90 and harm["loss_fraction_refused"] >= .90
              and table["useful"]["refusal_rate"] <= .30 and repair["useful"]["refusal_rate"] <= .30
              and losses["gains"]["random"]["ci95"][0] > 0
              and losses["gains"]["always_keep"]["ci95"][0] >= -.002
              and reference["lower_tail"] <= .05)
    return "pass" if passed else "fail"


def summarize(old, new, accepted):
    require(old.shape == new.shape == accepted.shape == (16, 2, 5)
            and accepted.dtype == bool and np.isfinite(old).all() and np.isfinite(new).all())
    boot = np.random.default_rng(1223).integers(0, 16, size=(10000, 16))
    delta = new - old
    bits = accepted[:, :, :4]
    pooled = counts(delta[:, :, :4], bits)
    tables = [counts(delta[:, :, i], accepted[:, :, i]) for i in range(5)]
    breakdown = all(complete(t) for t in tables[:4])
    mixed = bits.any(axis=2) & ~bits.all(axis=2)
    release = split_safe(bits) and safe(mixed)
    detail = release and all(split_safe(bits[:, :, i]) for i in range(4))
    arms = {}
    for i, name in enumerate(ARMS):
        a = accepted[:, :, i]
        ok = detail if i < 4 else split_safe(a)
        arms[name] = dict(proposals=32, counts=tables[i] if i == 4 or breakdown else None,
                          losses=policies(old[:, :, i], new[:, :, i], a, a.mean(axis=0), boot, ok))
    losses = policies(old[:, :, :4], new[:, :, :4], bits, bits.mean(axis=2, keepdims=True), boot, release)
    reference = matched(old[:, :, :4], new[:, :, :4], bits) if release else None
    return dict(learned=dict(proposals=128, counts=pooled, losses=losses, matched=reference),
                arms=arms, screen=screen(delta, pooled, tables[4], losses, reference))


def analyse(people):
    require(len(people) == 16 and all(len(pair) == 2 for pair in people))
    if any(len(p) < 120 for pair in people for p, _, _ in pair):
        return dict(status="insufficient_coverage")
    old, new = np.empty((2, 16, 2, 5))
    accepted = np.empty(old.shape, bool)
    roles = Counter()
    abstained = np.zeros(16, int)
    totals = np.zeros(16, int)
    for i, pair in enumerate(people):
        for j, (p, y, veto) in enumerate(pair):
            m = len(p)//3
            cases = propose(p, y[:m], y[m:2*m], i, j+2)
            late = y[2*m:]
            for k, (incumbent, proposal, decision) in enumerate(cases):
                old[i, j, k], new[i, j, k] = brier(incumbent, late), brier(proposal, late)
                accepted[i, j, k] = decision
            roles.update(fit=m, check=m, audit=len(late))
            abstained[i] += int(veto.sum())
            totals[i] += len(veto)
    coverage = None
    if safe(abstained > 0) and safe(abstained < totals):
        coverage = dict(count=int(abstained.sum()), fraction=float(abstained.sum()/totals.sum()))
    return dict(status="scored", people=16, visits=32, rows=int(totals.sum()), roles=roles,
                native_abstention=coverage, no_change_rejections=32, **summarize(old, new, accepted))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    stage = "source checks"
    try:
        info = provenance()
        stage = "private output"
        require(re.fullmatch("[a-z][a-z0-9-]{0,47}", args.output))
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        base = root / "derived"
        out = base / HERE.name / args.output
        require(out.resolve() == out and not out.is_relative_to(ROOT))
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        stage = "verified inputs"
        parent = parent_checks(ROOT / "experiments" / PARENT)
        raw = inputs(base)
        people = load(raw, parent)
        stage = "simulation"
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            result = analyse(people)
        stage = "final checks"
        require(provenance() == info and inputs(base) == raw)
        payload = json.dumps(dict(provenance=info, result=result), indent=2, allow_nan=False)
        with (out / "aggregate.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(payload + "\n")
        print(result["status"])
        return 0 if result["status"] == "scored" else 1
    except Exception:
        print("INVALID replay at " + stage, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
