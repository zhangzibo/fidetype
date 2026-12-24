"""P15-42. Called by an admitted P36 worker, never a launcher."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = spec_from_file_location("alignment_controls",
    ROOT / "experiments/2026-12-17-alignment-controls/controls.py")
controls = module_from_spec(_spec)
_spec.loader.exec_module(controls)

BOUNDS = dict(min_lag=1, max_lag=98)
STEPS = {"3": 1200, "10": 2000, "30": 4000}
RUNS = tuple((a, b, s) for s in (0, 1) for b in STEPS for a in ("R", "S"))


def run_dir(arm, budget, seed):
    if type(seed) is not int or (arm, budget, seed) not in RUNS:
        raise ValueError("expected an R/S normal-label run")
    return f"p1542-lag1-98-{arm}-b{budget}-s{seed}-normal"


def train_one(p36, ctx, store, pool, arm, budget, seed, *, max_steps=None):
    """One validation-only F-R20 run. ctx.out is also its pause and clock root."""
    out = ctx.out.resolve()
    if (out.name != run_dir(arm, budget, seed) or ROOT in out.parents
            or ctx.repo_results is not None or ctx.c33.repo_results is not None
            or ctx.c33.out.resolve() != out):
        raise ValueError("need a dedicated private P15-42 run context")

    L, B = p36.L, p36.B
    bc = p36.bctx(ctx, budget)  # fresh candidate dict, shared clock and stop files
    spec = bc.cfg["candidates"][p36.FR]
    if spec != dict(code=3524, align="forced", mode="replace", synth_frac=0.2, steps=STEPS[budget]):
        raise ValueError("unexpected F-R20 recipe")
    name = p36.R8.run_name(arm, budget, seed, False)
    # Otherwise aligner_weights can silently start a new recipe-A run.
    if not Path(bc.cfg["aligner_sources"][name]).is_file():
        raise ValueError("missing original aligner")

    def check():
        if L.stop_requested(bc):
            raise p36.p33.Paused()
        L.check_cap(bc)

    def load(mode):
        check()
        return L.get_library(bc, store, mode, arm, seed, False)

    lib, lag = controls.select_library(load, **BOUNDS)
    if lag > 100 or (lib.stats["align"] == "uniform" and lib.stats["lag"] is not None):
        raise ValueError("invalid builder lag")
    n = len(L.usable_texts(pool, lib))
    if not n:
        raise ValueError("no usable synthetic text")
    # train_b reloads the selected cache by spec['align'] and persists the
    # candidate (including the original lag) alongside its actual library stats.
    spec.update(align=lib.stats["align"], forced_lag=lag)
    d = B.sdir(bc, p36.FR, arm, seed, False)
    if any((d / f).exists() for f in ("latest.pt", "DONE.json", "config.json")):
        saved = json.loads((d / "config.json").read_bytes())
        if saved["candidate"] != spec or saved["library"] != lib.stats or saved["n_texts"] != n:
            raise ValueError("inconsistent saved library route")
    check()
    return B.train_b(bc, store, pool, p36.FR, arm, seed, False, d, False, max_steps)
