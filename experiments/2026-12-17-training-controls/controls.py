"""Prospective schedules, input checks and validation metadata summaries only."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys

import numpy as np

BASE = Path(__file__).resolve().parents[1] / "2026-11-25-f3-small-data-falcon"
DATES = {"val": ["20220523", "20220525", "20220601"],
         "test": ["20220603", "20220606", "20220613", "20220615", "20220622"]}
COUNTS = dict(zip(DATES["val"] + DATES["test"], [48, 36, 48, 48, 47, 48, 36, 48]))
STEPS = {3: 500, 12: 800, 24: 1100}
ARMS = ("R", "E0", "E")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def session_layers(index, splits):
    """P11-01 index and splits dictionaries -> ordered session: (layer, sampler mass)."""
    rows = index["sessions"]
    meta = {r["session"]: r for r in rows}
    users = Counter(r["user"] for r in rows)
    require(len(meta) == len(rows) and len(users) == 108 and
            all(isinstance(k, str) and k for k in (*meta, *users)), "invalid recording roster")
    rank = sorted((u for u in users if users[u] >= 8),
                  key=lambda u: sha256(("fidetype-p11-01-2026-11-16" + u).encode()).digest())
    excluded = sorted(rank[:8])
    names = sorted(s for s, r in meta.items() if r["user"] not in excluded)
    require(len(excluded) == 8 and excluded == splits["test_users"] and
            len(names) == 1036 and names == splits["generic_train"], "generic split mismatch")
    layers = {}
    for i, s in enumerate(names):
        n = meta[s]["n_frames"]
        require(type(n) is int and n > 412, "ineligible generic recording")
        layers[s] = (i, n - 412)
    return layers


def inputs(mode):
    require(mode in ("bias", "emg"), "unknown comparison")
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf8"))
    roles = json.loads((BASE / "results/session_roles.json").read_text(encoding="utf8"))
    st = cfg["stability"]
    require(all(roles[k] == dates for k, dates in DATES.items()) and
            all(roles["counts"][d] == n for d, n in COUNTS.items()) and
            roles["test_last"] == 10 and roles["core_budgets"] == list(STEPS), "role drift")
    require(all(cfg["target"]["steps"][str(b)] == n for b, n in STEPS.items()) and
            st["blank_bias"] == 9.6 and st["trained_window"] == 100 and st["trained_margin"] == 1 and
            st["reseed_offset"] == 1000 and st["max_reseeds"] == 2 and
            cfg["rules"]["c2_rng"] == 77, "recipe drift")
    return roles["val" if mode == "bias" else "test"], st["pilot"]


def assignment(budget, seed, j):
    """Indices into the pooled training labels, independent of arm and attempt."""
    n = 5 * budget
    rng = np.random.default_rng([seed, 77 + j])
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p.tolist()


def prepare_trials(mode, by_date, length, tgt):
    """Use F3 ordered trial IDs, held frame counts and encoded training labels."""
    dates, _ = inputs(mode)
    ids = [i for d in dates for i in by_date[d]]
    require(all(len(by_date[d]) == COUNTS[d] for d in dates) and
            len(set(ids)) == len(ids), "trial counts or repeated IDs")
    ev = [i for d in dates for i in by_date[d][-10:]]
    pools = {}
    for b in STEPS:
        pool = [i for d in dates for i in by_date[d][:b]]
        minimum = []
        for i in pool:
            y = tgt[i]
            require(len(y) and all(isinstance(t, (int, np.integer)) and
                                    not isinstance(t, bool) and 1 <= t < 98 for t in y), "invalid label")
            minimum.append(len(y) + sum(a == c for a, c in zip(y, y[1:])))
            require(type(length[i]) is int and 0 < length[i] <= 24000, "invalid held length")
        require(sum(len(tgt[i]) for i in pool) < sum(length[i] for i in pool),
                "undefined blank log prior")
        orders = {None: list(range(len(pool)))}
        if mode == "emg":
            orders.update({(s, j): assignment(b, s, j) for s in range(60, 65) for j in range(3)})
        for order in orders.values():
            require(all(length[i] >= minimum[k] for i, k in zip(pool, order)), "infeasible CTC assignment")
        pools[b] = (pool, orders)
    return pools, ev


def schedule(mode):
    """Conditional slots are templates, not a flat list of required fits."""
    dates, pilot = inputs(mode)
    if mode == "bias":
        seeds, rates = pilot["seeds"], pilot["lrs"]
        require(seeds == list(range(20, 25)) and rates == [0.0003, 0.001] and
                pilot["arms"] == ["R"], "pilot grid drift")
        for b in STEPS:
            for s in seeds:
                for lr in rates:
                    for on in (True, False):
                        yield dict(stage="pilot", arm="R", sessions=dates.copy(), seed=s, budget=b,
                                   lr=lr, j=None, bias_on=on, steps=STEPS[b],
                                   dir=f"full-bias/b{b}-s{s}-lr{lr:g}-on{int(on)}")
        return
    for b in (12, 3, 24):
        for s in range(60, 65):
            slots = [(a, None) for a in ARMS] + [(a, j) for a in ARMS for j in range(3)]
            for arm, j in slots:
                yield dict(stage="s2", arm=arm, sessions=dates.copy(), seed=s, budget=b,
                           lr=0.001, j=j, steps=STEPS[b], conditional=j in (1, 2),
                           source="scratch" if arm == "R" else "session-emg-30000",
                           copy_head=arm == "E", dir=f"session-emg/b{b}-s{s}-{arm}-j{j}")


def target_spec(slot, attempt=0):
    """Translate a schedule slot to F3 target_run inputs. No historical stop_at."""
    spec = slot.copy()
    pilot = spec["stage"] == "pilot"
    require(type(attempt) is int and 0 <= attempt <= (0 if pilot else 2), "invalid attempt")
    spec["attempt"] = attempt
    if pilot:
        spec["bias"] = None if spec["bias_on"] else float("nan")
    return spec


def required_slots(retained_cer):
    """Lazy EMG schedule. Caller supplies retained CER by slot dir after each yield."""
    normal = {}
    extra = False
    for slot in schedule("emg"):
        arm, j = slot["arm"], slot["j"]
        if slot["conditional"] and not extra:
            continue
        yield slot
        cer = retained_cer[slot["dir"]]
        require(type(cer) in (int, float) and math.isfinite(cer) and cer >= 0, "missing or invalid CER")
        if j is None:
            normal[arm] = cer
        elif j == 0:
            extra = abs(cer - max(0.75, normal[arm] + 0.10)) <= 0.03 + 1e-12


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_attempts(mode, rows, *, source_sha256=None):
    """Check chronological F3 result metadata. Return retained rows, including flagged fits."""
    emg = mode == "emg"
    if emg:
        require(isinstance(source_sha256, str) and re.fullmatch("[0-9a-f]{64}", source_sha256),
                "expected new source digest required")
    retained, cer, priors = {}, {}, {}
    slots = required_slots(cer) if emg else schedule(mode)
    it = iter(rows)
    metric = "test_cer_final" if emg else "val_cer_final"
    for slot in slots:
        name = slot["dir"]
        for a in range(3 if emg else 1):
            row = next(it, None)
            require(isinstance(row, dict), "missing attempt")
            expected = {k: slot[k] for k in ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps")}
            expected.update(run=name if not a else f"{name}-a{a}", attempt=a,
                            init_seed=slot["seed"] + 1000 * a, label_deranged=slot["j"] is not None,
                            n_train=slot["budget"] * len(slot["sessions"]),
                            blank_bias=9.6 if slot.get("bias_on", True) else None)
            if emg:
                expected.update(source_sha256=None if slot["arm"] == "R" else source_sha256,
                                copy_head=slot["copy_head"])
            else:
                require(not any(k.startswith("test_") for k in row), "test evidence in bias pair")
            require(all(k in row and type(row[k]) is type(v) and row[k] == v
                        for k, v in expected.items()), "unmatched attempt or schedule")
            require(finite(row.get(metric)) and row[metric] >= 0, "invalid final CER")
            prior = row["prior_loss"]
            loss = row["final_train_loss"]
            require(finite(prior) and prior >= 0 and (loss is None or type(loss) in (int, float)),
                    "invalid training evidence")
            # The prior uses only the assigned labels and held frame lengths.
            key = slot["budget"], slot["seed"], slot["j"]
            require(priors.setdefault(key, prior) == prior, "different priors on matched assignments")
            trained = finite(loss) and loss <= prior + 1
            require(row["trained"] is trained, "inconsistent training flag")
            if a == 0 or trained:
                retained[name] = row
            if trained:
                break
        cer[name] = retained[name][metric]
    sentinel = object()
    require(next(it, sentinel) is sentinel, "unexpected extra attempts")
    return retained


def bias_summary(rows):
    """Summarize matched validation attempts, retaining every seed regardless of training."""
    fields = {"stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps", "run", "attempt",
              "init_seed", "label_deranged", "n_train", "blank_bias", "prior_loss", "final_train_loss",
              "trained", "val_cer_final"}
    require(isinstance(rows, list) and all(isinstance(r, dict) and set(r) == fields for r in rows),
            "expected validation metadata only")
    retained = validate_attempts("bias", rows)
    groups = {}
    for r in retained.values():
        pair = groups.setdefault((r["budget"], r["lr"]), {}).setdefault(r["seed"], {})
        pair["off" if r["blank_bias"] is None else "on"] = r

    def arm_summary(arm):
        trained = sum(r["trained"] for r in arm)
        return dict(trained=trained, trained_rate=trained / len(arm),
                    mean_val_cer=mean(r["val_cer_final"] for r in arm))

    result = []
    for (budget, lr), pairs in groups.items():
        on = [p["on"] for p in pairs.values()]
        off = [p["off"] for p in pairs.values()]
        on_stats, off_stats = arm_summary(on), arm_summary(off)
        result.append(dict(
            budget=budget, steps=STEPS[budget], lr=lr, n_pairs=len(pairs),
            on=on_stats, off=off_stats,
            trained_rate_on_minus_off=(on_stats["trained"] - off_stats["trained"]) / len(pairs),
            trained_on_only=sum(a["trained"] and not b["trained"] for a, b in zip(on, off)),
            trained_off_only=sum(b["trained"] and not a["trained"] for a, b in zip(on, off)),
            mean_val_cer_on_minus_off=mean(a["val_cer_final"] - b["val_cer_final"] for a, b in zip(on, off))))
    return {"split": "val", "groups": result}


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate field")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["emg", "bias", "bias-summary"])
    args = parser.parse_args()
    if args.mode == "bias-summary":
        try:
            report = bias_summary(json.load(sys.stdin, object_pairs_hook=unique,
                                            parse_constant=lambda token: require(False, "invalid JSON number")))
            print(json.dumps(report, allow_nan=False))
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            parser.error("expected the complete ordered bias validation grid on stdin")
        return
    for slot in schedule(args.mode):
        print(json.dumps(slot, allow_nan=False))


if __name__ == "__main__":
    main()
