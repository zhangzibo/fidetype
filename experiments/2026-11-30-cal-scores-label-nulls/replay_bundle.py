"""Offline, aggregate-only label-null replay. No decoder, local cache or output files.

python -I -B replay_bundle.py BUNDLE [--guards T-CAL T-XS] [--group-control]

BUNDLE is a dedicated directory containing exactly items-<guard>.json for the
requested guards (default all eight). Use the run.py save_items projection in
FIELDS, plus offer_words=false for fixed losses. Omit source, notes and
reproduction metadata. Preserve item order. Keep licensing notes outside this
directory. Schema validation cannot authenticate data or establish permissions.
The post-hoc R2 statistic alone does not establish a group-identity effect.
"""
import argparse
import ast
import json
import math
import re
import stat
from pathlib import Path
from types import SimpleNamespace

import numpy as np

VECTORS = {"h", "g", "score", "wrong", "fallback"}
FIELDS = VECTORS | {"guard", "card", "track", "null_step", "group_unit",
                    "fallback_kind", "shipped_threshold"}


def runner(records):
    # run.py changes thread limits on import. As in replay_st15_grid.py, compile
    # only the trusted runner definitions. No stages or filesystem loader.
    path = Path(__file__).with_name("run.py")
    tree = ast.parse(path.read_bytes())
    functions = set("jnum fnum check_b2t_fallback derangement null_labels mwu_greater "
                    "step_fn GuardData null_block shuffled_groups nw_fixed_share "
                    "within_group_support group_control".split())
    constants = set("ALPHA DELTA NULLS SEEDS R1_MAX R2_P NULL_CODE RNG_TAG GUARDS "
                    "CTL_TAG CTL_GROUPINGS CTL_NP CTL_P CTL_R2_MAX".split())
    tree.body = [n for n in tree.body
                 if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in functions)
                 or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in constants
                                                        for t in ast.walk(n.targets[0])))]
    scope = dict(np=np, math=math, load_items=records.__getitem__)
    exec(compile(tree, str(path), "exec"), scope)
    return SimpleNamespace(**scope)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def probability(x):
    return type(x) in (float, int) and 0 <= x <= 1


def validate(d, gid, spec):
    card, track, step = spec
    fixed = step in ("crc", "ltt")
    expected = FIELDS | ({"offer_words"} if fixed else set())
    require(type(d) is dict and d.keys() == expected, "missing or unexpected fields")
    unit = {"toronto-semg": "participant", "b2t25-t15": "day", "b2t24-t12": "session"}[track]
    require((d["guard"], d["card"], d["track"], d["null_step"], d["group_unit"])
            == (gid, card, track, step, unit), "guard metadata mismatch")
    require(all(type(d[k]) is list and d[k] for k in VECTORS)
            and len({len(d[k]) for k in VECTORS}) == 1, "invalid vector lengths")
    for name, width in (("h", 16), ("g", 12)):
        require(all(isinstance(x, str) and re.fullmatch(f"[0-9a-f]{{{width}}}", x)
                    for x in d[name]), "invalid salted hash format")
    require(len(set(d["h"])) == len(d["h"]), "duplicate unit")
    require(all(probability(x) or x == "-inf" for x in d["score"]), "invalid score")
    require(len({g for g, x in zip(d["g"], d["score"]) if x != "-inf"}) >= 2,
            "NX needs two committable groups")
    require(all(type(x) is bool for x in d["wrong"]), "invalid wrong label")
    if fixed:
        require(d["fallback_kind"] == "loss" and d["offer_words"] is False
                and all(type(x) in (float, int) and x == 0 for x in d["fallback"]),
                "invalid fixed fallback")
    else:
        require(d["fallback_kind"] == "offer_words_flag"
                and all(type(x) is bool for x in d["fallback"]), "invalid offer flag")
    t = d["shipped_threshold"]
    require(probability(t) or t == "inf", "invalid shipped threshold")


def plain(path, predicate):
    info = path.lstat()
    return predicate(info.st_mode) and not (getattr(info, "st_file_attributes", 0)
                                            & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def real_counts(r, g, lam, count):
    return {"threshold": r.jnum(lam), "commits": count,
            "wrong": int(((g.s >= lam) & g.w).sum()) if math.isfinite(lam) else 0}


def replay(folder, guards=None, *, group_control=False):
    records = {}
    r = runner(records)
    guards = list(r.GUARDS) if guards is None else guards
    require(guards and len(set(guards)) == len(guards) and set(guards) <= r.GUARDS.keys(),
            "unknown, duplicate or empty guard selection")
    require(plain(folder, stat.S_ISDIR), "expected a regular directory")
    paths = {p.name: p for p in folder.iterdir()}
    require(paths.keys() == {f"items-{gid}.json" for gid in guards}, "bundle file set mismatch")
    for gid in guards:
        p = paths[f"items-{gid}.json"]
        require(plain(p, stat.S_ISREG), "expected regular files")
        d = json.loads(p.read_bytes().decode("utf-8"), object_pairs_hook=strict_object)
        validate(d, gid, r.GUARDS[gid])
        records[gid] = d

    prepared = []
    for gid in guards:
        g = r.GuardData(gid)
        lam, count = g.run(g.s, g.w, g.f_loss, g.o, g.floor)
        require(r.jnum(lam) == g.d["shipped_threshold"], "inconsistent shipped threshold")
        prepared.append((g, lam, count))

    out = {}
    for g, lam, count in prepared:
        row = {"card": g.stem, "track": g.track, "null_step": g.step,
               "group_unit": g.d["group_unit"], "n_cal_items": len(g.s),
               "n_groups": len(set(g.users)), "n_committable": int(g.comm.sum()),
               "n_groups_committable": len(set(g.users[g.comm])),
               "n_right_committable": int(g.right.sum()),
               "lambda_real": r.jnum(g.lam_raw), "grid_floor": r.jnum(g.floor),
               "real": real_counts(r, g, lam, count),
               "nulls": r.null_block(g, g.floor)}
        if g.floor > -math.inf:
            row["real_lambda_only"] = real_counts(r, g, *g.run(g.s, g.w, g.f_loss, g.o, -math.inf))
            row["nulls_lambda_only"] = r.null_block(g, -math.inf)
        if group_control:
            row["group_control"] = {"lambda_only": r.group_control(g, -math.inf)}
            if g.floor > -math.inf:
                row["group_control"]["shipped"] = r.group_control(g, g.floor)
        out[g.gid] = row
    return {"preregistered": False, "seeds": len(r.SEEDS), "guards": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--guards", nargs="+")
    parser.add_argument("--group-control", action="store_true")
    args = parser.parse_args()
    try:
        result = replay(args.bundle, args.guards, group_control=args.group_control)
        output = json.dumps(result, allow_nan=False, indent=2)
    except (OSError, ValueError, OverflowError, RecursionError):
        parser.error("invalid or unreadable calibration bundle")
    print(output)


if __name__ == "__main__":
    main()
