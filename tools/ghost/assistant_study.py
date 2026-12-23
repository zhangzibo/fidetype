"""Offline review replay. Only disclosure-checked group estimates leave memory."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "experiments/2026-12-22-ghost-spatial-adaptation"
GHOST = "src/fidetype/ghost"
SOURCES = {
    "tools/ghost/assistant_plan.md", "tools/ghost/assistant_study.py",
    f"{UPSTREAM}/run.py", f"{UPSTREAM}/freeze.json", f"{GHOST}/contract.py",
    f"{GHOST}/io/assistant.py", f"{GHOST}/io/events.py",
}
ARMS = ("G", "fixed", "eyeG", "generic", "K")
PEOPLE, BLOCKS, WIDTH, BUDGET = 16, 12, 20, 4
REQUESTS = BLOCKS * BUDGET
ITEMS = BLOCKS * WIDTH


class Invalid(ValueError):
    """Only fixed gate descriptions may be printed."""


def require(ok, gate):
    if not ok:
        raise Invalid(gate)


def pins():
    def unique(entries):
        mapping = dict(entries)
        require(len(mapping) == len(entries), "lock inventory")
        return mapping

    raw = (ROOT / "tools/ghost/assistant_lock.json").read_bytes().replace(b"\r\n", b"\n")
    mapping = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(mapping, dict) and mapping.keys() == SOURCES, "lock inventory")
    for name, digest in mapping.items():
        path = ROOT / name
        require(path.resolve(strict=True) == path and
                hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest,
                "source pin")
    return hashlib.sha256(raw).hexdigest()


def upstream():
    # The frozen runner prepends the source directory to sys.path on import.
    previous = sys.path.copy()
    try:
        spec = importlib.util.spec_from_file_location("_spatial", ROOT / UPSTREAM / "run.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        from fidetype.ghost import contract
        from fidetype.ghost.io import assistant, events

        for imported, name in ((contract, "contract"), (assistant, "io/assistant"),
                               (events, "io/events")):
            require(Path(imported.__file__).resolve() == ROOT / GHOST / (name + ".py"), "import")
        return module
    finally:
        sys.path[:] = previous


def predictions(source, inputs):
    old, cal, _, _, test = inputs
    fitted, _ = source.predict(*inputs)
    # Same EEG fit as G. Both training and calibration exclude the recipient.
    rows = []
    for i in range(PEOPLE):
        x, y = source.generic(old[0][:, :, :8], old[1], i)
        donor_cal = source.generic(cal[0][:, :, :8], cal[1], i)
        rows.append(source.forecast(source.moments(x, y), x, donor_cal, test[i, :, :8]))
    return dict(G=fitted["G"], eyeG=fitted["eyeG"], generic=np.stack(rows), K=fitted["K"])


def select(scores, model):
    from fidetype.ghost.contract import StateEvent
    from fidetype.ghost.io import assistant

    fixed = model == "fixed"
    windows = tuple((StateEvent(
        "error", float(p), False, "replay", ("eeg",), float(i), i+.7, i+.8,
        "G" if fixed else model, "1", {"quality": "good", "marker": "review_item", "item": str(i)},
    ),) for i, p in enumerate(scores))
    choices = assistant.plan(windows, adaptive=not fixed)
    expected = (2, 7, 12, 17)
    if not fixed:
        order = sorted(range(WIDTH), key=lambda i: (-float(scores[i]), i))
        expected = tuple(sorted(order[:BUDGET]))
    reason = "scheduled" if fixed else "error"
    require(len(choices) == BUDGET and all(
        type(s) is assistant.Suggestion and type(s.index) is int and s.index == index
        and s.reason == reason and s.pause is False and s.reminder is None
        for s, index in zip(choices, expected, strict=True)), "policy")
    return tuple(s.index for s in choices)


def choose(scores):
    """Complete all requests, including the cached rotations, without outcomes."""
    for key in ("G", "eyeG", "generic", "K"):
        q = scores[key]
        require(q.shape == (PEOPLE, ITEMS) and q.dtype.kind in "fiu"
                and np.all((0 <= q) & (q <= 1)), "probabilities")
    selected = {}
    for arm in ARMS:
        blocks = scores["G" if arm == "fixed" else arm].reshape(-1, WIDTH)
        selected[arm] = np.array([select(row, arm) for row in blocks]).reshape(PEOPLE, BLOCKS, BUDGET)
    g = scores["G"].reshape(PEOPLE, BLOCKS, WIDTH)
    # Stable sort preserves the smaller block-local index on a tie after rolling.
    shifted = np.stack([np.roll(g, offset, axis=-1) for offset in range(1, WIDTH)])
    ranked = np.argsort(-shifted.astype(float), kind="stable", axis=-1)
    return selected, np.sort(ranked[..., :BUDGET], axis=-1)


def releasable(hits, errors, released):
    cells = (hits, errors - hits, REQUESTS - hits, ITEMS - errors - REQUESTS + hits)
    if any(np.count_nonzero(cell) < 5 or cell.sum() < 10 for cell in cells):
        return False
    for other in released.values():
        delta = np.abs(hits - other)
        if delta.any() and (np.count_nonzero(delta) < 5 or delta.sum() < 10):
            return False
    return True


def estimates(hits, errors, draws):
    out = {}
    for key, denominator in (("hits_per_block", BLOCKS), ("recall", errors),
                             ("precision", REQUESTS)):
        # Sum integer hits before scaling where denominators are common. This
        # preserves zero on exactly balanced paired draws at the decision gate.
        if key == "recall":
            values = hits / denominator
            mean = values.mean()
            boot = values[draws].mean(axis=1)
        else:
            mean = hits.mean() / denominator
            boot = hits[draws].mean(axis=1) / denominator
        out[key] = dict(mean=float(mean), ci95=np.quantile(boot, [.025, .975], method="linear").tolist())
    return out


def temporal(labels, shifts, g, fixed):
    offsets = np.random.default_rng(2502).integers(1, WIDTH, size=(999, PEOPLE, BLOCKS))
    cached = np.take_along_axis(labels[None], shifts, axis=-1).sum(axis=-1)
    totals = cached[offsets - 1, np.arange(PEOPLE)[:, None], np.arange(BLOCKS)].sum(axis=(1, 2))
    gains = totals - fixed
    observed = g - fixed
    exceed = int(np.count_nonzero(gains >= observed))
    scaled = gains / (PEOPLE * BLOCKS)
    return dict(draws=len(gains), observed=observed / (PEOPLE * BLOCKS), mean=float(scaled.mean()),
                central95=np.quantile(scaled, [.025, .975], method="linear").tolist(),
                exceedances=exceed, tail=(1 + exceed) / 1000)


def decision(gain, control):
    passed = gain["mean"] >= .10 and gain["ci95"][0] > 0 and control["tail"] <= .05
    return "PASS" if passed else "FAIL"


def analyse(source, pairs, expected):
    inputs, y, _, _ = source.split(pairs, expected)
    require(y.shape == (PEOPLE, ITEMS) and np.isin(y, [0, 1]).all() and y.sum() == 1160,
            "held labels")
    labels = y.astype(np.int64).reshape(PEOPLE, BLOCKS, WIDTH)
    errors = labels.sum(axis=(1, 2))
    require(np.all((0 < errors) & (errors < ITEMS)), "held classes")
    selected, shifts = choose(predictions(source, inputs))
    draws = np.random.default_rng(2501).integers(0, PEOPLE, size=(10000, PEOPLE))
    released, arms, paired = {}, {}, {}
    result = dict(people=PEOPLE, items=labels.size, errors=int(errors.sum()),
                  blocks_per_arm=PEOPLE * BLOCKS, requests_per_arm=PEOPLE * REQUESTS,
                  arms=arms, paired=paired, withheld=[])
    for arm in ARMS:
        hits = np.take_along_axis(labels, selected[arm], axis=-1).sum(axis=(1, 2))
        if not releasable(hits, errors, released):
            result["withheld"].append(arm)
            continue
        released[arm] = hits
        total = int(hits.sum())
        arms[arm] = dict(hits=total, missed=result["errors"] - total,
                         wasted=result["requests_per_arm"] - total,
                         recall=total / result["errors"], precision=total / result["requests_per_arm"],
                         equal_person=estimates(hits, errors, draws))
        if arm != "G" and "G" in released:
            paired["G-" + arm] = estimates(released["G"] - hits, errors, draws)
    if "G-fixed" in paired:
        result["shift"] = temporal(labels, shifts, int(released["G"].sum()), int(released["fixed"].sum()))
        result["decision"] = decision(paired["G-fixed"]["hits_per_block"], result["shift"])
    return result


def destination(root, tag):
    require(re.fullmatch("[a-z][a-z0-9-]{0,47}", tag)
            and not re.fullmatch("con|prn|aux|nul|(?:com|lpt)[1-9]", tag),
            "output name")
    out = root / "derived" / "ghost-assistant" / tag
    require(out.resolve() == out and not out.is_relative_to(ROOT), "output location")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    tag = parser.parse_args(argv).output
    try:
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
            require(os.getenv(key) == ("-1" if "DEVICES" in key else "1"), "CPU masks")
        lock = pins()
        source = upstream()
        spec = source.pins()
        root = Path(os.getenv("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        out = destination(root, tag)
        directory = out.stat()
        pairs, recheck = source.load(root / "raw/iwane2023", spec)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = analyse(source, pairs, spec["expected_errors"])
        result["provenance"] = dict(lock_sha256_lf=lock, archive_sha256=spec["data"]["sha256"],
                                    source=spec["data"]["source"], license=spec["data"]["license"],
                                    numpy=np.__version__)
        payload = json.dumps(result, allow_nan=False, indent=2, sort_keys=True)
        recheck()
        require(pins() == lock and source.pins() == spec, "pins changed")
        require(out.resolve(strict=True) == out and os.path.samestat(out.stat(), directory)
                and not any(out.iterdir()), "output changed")
        with (out / "aggregate.json").open("x", encoding="utf8", newline="\n") as f:
            f.write(payload + "\n")
        print(json.dumps(dict(status="scored", withheld=result["withheld"])))
        return 0
    except Exception as error:
        gate = str(error) if isinstance(error, Invalid) else "input or computation"
        print(json.dumps(dict(status="invalid", gate=gate)))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
