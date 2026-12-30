"""P15-42 paired sensitivity only. No training, selection or readout.

Supply private final-step projections of P36 rule_verdict's 41 results in
order, and 12 P35b readouts in routing.RUNS order. Keep the fields checked
below. Add test_ids from independently verified test iteration order, and
forced_lag and align from each reviewed routed config. The results alone
lack item identities. Never infer them by zipping a roster onto edits.

The caller authenticates the original selection and published evidence,
training subsets, final weights, route completion before readout, controls,
and the ordered (store index, reference length) roster. Independently pin
each projected sequence as SHA-256 of compact key-sorted ASCII JSON. Keep
inputs stable during the call. C1 has only a pooled shuffled CER, so its
coverage needs upstream verification. This comparison cannot resolve later C2
failures or supply independent confirmation.
"""
import ast
import hashlib
import json
import math
from types import SimpleNamespace
from typing import Sequence

import numpy as np

from . import routing


def _require(ok):
    if not ok:
        raise ValueError("inconsistent paired evidence")


def _pinned(path, blob):
    data = (routing.ROOT / "experiments" / path).read_bytes().replace(b"\r\n", b"\n")
    _require(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob)
    return data


def _rules():
    # f0a8dab5. Only these pure definitions, never the runner or its imports.
    def functions(file, blob, names, **env):
        tree = ast.parse(_pinned("2026-11-19-p15-08-e1-cross-body/" + file, blob))
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
        env.update(np=np, Sequence=Sequence)
        exec(compile(tree, file, "exec"), env)
        return SimpleNamespace(**{name: env[name] for name in names})

    e1 = functions("e1.py", "e9d69b52a5caa492b1264b3743795475084142d4", ("bootstrap_delta", "pooled_cer"))
    cfg = json.loads(_pinned("2026-11-22-p15-36-budget-matched/config.json",
                             "b0fcc6088a085379a5978404e43d87205e2e2ac6"))
    e1.ARMS = cfg["arms"]
    _require(cfg["frr20"]["steps"] == routing.STEPS and list(_STEPS) == cfg["budgets_min"])
    _require(_ROUTED == tuple((a, b, s, False) for s in cfg["seeds"]
                              for b in cfg["frr20_budgets"] for a in ("R", "S")))
    r8 = functions("run.py", "f75381752ec695c00c4a8612fa2d7f1fb11aa622",
                   ("run_name", "beats", "minutes_to", "verdict"), e1=e1)
    raw = json.loads(_pinned("2026-11-20-p15-33-low-data-recipe/config.json",
                             "c6277a4833481cba82a8d5412d41471925a31a5c"))
    return e1, r8, raw


_STEPS = {**routing.STEPS, "100": 2000, "all": 3000}
_GRID = tuple((a, b, s, False) for s in (0, 1) for b in _STEPS for a in "RTES") + (("E", "30", 0, True),)
_ROUTED = tuple((*cell, False) for cell in routing.RUNS)
_FIELDS = set("run arm budget seed label_shuffle steps skipped n_train minutes test_ids "
              "test_ref test_edits_final test_cer_final".split())


def _number(x):
    return type(x) in (int, float) and 0 <= x and math.isfinite(x)


def _checked(rows, pin, grid, roster, e1, r8, raw):
    _require(type(rows) is tuple and len(rows) == len(grid) and type(pin) is str)
    result = {}
    for row, cell in zip(rows, grid, strict=True):
        a, b, s, ls = cell
        fields = _FIELDS.copy()
        if b in routing.STEPS:
            fields.add("recipe")
        if b in raw["c1_budgets"] and not ls:
            fields.add("c1_shuffled_cer")
        if grid is _ROUTED:
            fields.update(("forced_lag", "align"))
        _require(type(row) is dict and all(type(k) is str for k in row) and set(row) == fields)
        r = row.copy()
        _require(all(type(r[k]) is str for k in fields & {"arm", "budget", "run", "recipe", "align"}))
        _require(type(r["seed"]) is int and type(r["label_shuffle"]) is bool
                 and (r["arm"], r["budget"], r["seed"], r["label_shuffle"]) == cell
                 and r["run"] == r8.run_name(*cell) and type(r["steps"]) is int
                 and r["steps"] == _STEPS[b] and type(r["skipped"]) is int
                 and 0 <= r["skipped"] < r["steps"] and type(r["n_train"]) is int
                 and r["n_train"] > 0 and _number(r["minutes"]) and r["minutes"] > 0)
        if "recipe" in fields:
            _require(r["recipe"] == "A+F-R20")
        if grid is _ROUTED:
            lag = r["forced_lag"]
            _require(r["skipped"] == 0 and type(lag) is int and 0 <= lag <= 100)
            _require(r["align"] == routing.controls.choose_alignment(
                dict(align="forced", lag=lag), **routing.BOUNDS))
        if "c1_shuffled_cer" in fields:
            _require(_number(r["c1_shuffled_cer"]))
        for k in ("test_ids", "test_ref", "test_edits_final"):
            v = r[k]
            _require(type(v) in (tuple, list) and len(v) == 80 and all(type(i) is int and i >= 0 for i in v))
            r[k] = tuple(v)
        _require(tuple(zip(r["test_ids"], r["test_ref"])) == roster)
        _require(_number(r["test_cer_final"]) and
                 r["test_cer_final"] == e1.pooled_cer(r["test_edits_final"], r["test_ref"]))
        result[cell] = r
    encoded = json.dumps(list(result.values()), sort_keys=True, separators=(",", ":")).encode("ascii")
    _require(hashlib.sha256(encoded).hexdigest() == pin)
    return result


def _summary(grid, r8, raw):
    v = r8.verdict(list(grid.values()), raw, [0, 1], list(_STEPS))
    # Never return run names, ancillary curves or best-validation results.
    c1 = v["C1"]
    return dict(V1=v["V1"], C1={"n_applicable": c1["n_applicable"], "pass": c1["pass"],
                                "failed": sum(not r["pass"] for r in c1["runs"])},
                C2={k: val for k, val in v["C2"].items() if k != "run"},
                hypotheses={h: v[h] for h in ("H2", "H3", "H4")})


def recheck(original, routed, *, roster, original_sha256, routed_sha256):
    """Return paired aggregate comparisons. Withhold both sets if any control fails."""
    _require(type(roster) is tuple and len(roster) == 80
             and all(type(p) is tuple and len(p) == 2 and type(p[0]) is int and p[0] >= 0
                     and type(p[1]) is int and p[1] > 0 for p in roster)
             and len({p[0] for p in roster}) == 80)
    e1, r8, raw = _rules()
    base = _checked(original, original_sha256, _GRID, roster, e1, r8, raw)
    changes = _checked(routed, routed_sha256, _ROUTED, roster, e1, r8, raw)
    # P35b deranges targets only. Every arm shares the normal E subset
    # for this budget and seed. Counts alone cannot authenticate membership.
    for row in (*base.values(), *changes.values()):
        normal = base["E", row["budget"], row["seed"], False]
        _require(all(row[k] == normal[k] for k in ("minutes", "n_train")))
    pair = [_summary(grid, r8, raw) for grid in (base, base | changes)]
    withheld = not all(side[k]["pass"] for side in pair for k in ("V1", "C1", "C2"))
    if withheld:
        for side in pair:
            side["hypotheses"] = None
    return dict(original=pair[0], routed=pair[1], withheld=withheld, replacements=len(changes))
