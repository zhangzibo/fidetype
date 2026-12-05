"""Run the two real S8 pseudo-sessions on CPU. Invoke with a CPU Python and -I.

Uses the frozen v2 inputs and the earlier dry run's F/FB, U1, seed 0 and tiny
fits. Each invocation creates a private child of ~/fidetype-scratch/commit-guard-v2-s8
for item records, checkpoints and diagnostics. This plumbing check produces no verdict.
"""

import argparse
import json
import math
import os
import sys
import tempfile
import traceback
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
THREAD_LIMITS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
for variable in THREAD_LIMITS:
    os.environ[variable] = "1"

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))  # -I omits the script directory

import torch  # noqa: E402

if torch.version.cuda is not None or torch.version.hip is not None or torch.cuda.is_initialized():
    raise RuntimeError("The S8 dry run requires a CPU-only build of PyTorch.")

import cg2  # noqa: E402

E = cg2.E
E.T.set_threads(1)  # importing the M4-13 trainer sets these limits to four
torch.set_num_threads(1)
if torch.get_num_interop_threads() != 1:
    torch.set_num_interop_threads(1)


def single_thread_word_route():
    # The synchronous legacy import assigns two threads. Restore one before
    # the first decode, including when Run2.resume rebuilds the route.
    try:
        return E.word_route()
    finally:
        E.T.set_threads(1)
        torch.set_num_threads(1)


class S8Store(E.Store):
    """Parse the shared prepared index. Only S8 labels and features enter the run."""

    def __init__(self, derived):
        self.derived = Path(derived)
        self.sessions = E.read_json(self.derived / "sessions.json")
        session = self.sessions[8]
        with (self.derived / "texts.json").open(encoding="utf-8") as index:
            self.texts = {session: json.load(index)[session]}
        self._z = {}

    def z(self, si):
        if si != 8:
            raise ValueError("The dry run can open only the S8 neural archive.")
        return super().z(si)


def reserve_scratch():
    path = (Path.home() / "fidetype-scratch" / "commit-guard-v2-s8").resolve()
    if path.is_relative_to(cg2.ROOT) or path.is_relative_to(cg2.DERIVED.resolve()) or any(
        part.casefold() == "derived" for part in path.parts
    ):
        raise ValueError("Scratch must be outside the repository and derived data.")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run-", dir=path))


def check_route_inputs():
    # common.word_decoder -> Decoders.word_counts writes on a cache miss.
    # E.word_route imports the P14 adapter, which calls mkdir on these two paths.
    experiments = HERE.parent
    route_cfg = E.read_json(experiments / "2026-11-10-b2t25-trust" / "config.json")
    if not Path(route_cfg["word_counts_cache"]).is_file():
        raise FileNotFoundError("The Tatoeba word-count cache is required.")
    for path in (E.DERIVED / "p14-03-replay-validation",
                 experiments / "2026-11-16-p14-03-replay-validation" / "results"):
        if not path.is_dir():
            raise FileNotFoundError("The inherited word route needs its existing directories.")


def run_sessions(ctx, grid):
    sessions = [E.SessionSpec(8, 0, 100, "S08a"), E.SessionSpec(8, 100, 200, "S08b")]
    if len(ctx.store.items(8)) < 200:
        raise ValueError("The dry run requires 200 labelled S8 items.")
    if cg2.MAX_COMMIT_WORDS != 1 or not cg2.library_cap_status()["available"]:
        raise RuntimeError("The library one-word cap is required.")
    # A real session can be offer-only. Exercise the live cap call site even then.
    if cg2.committed_words([1.0, 1.0], 1.0) != 1:
        raise RuntimeError("The library cap failed on a two-word prefix.")
    settings = dict(cg2.fit_settings(ctx.cfg, grid), update1_steps=2, nightly_steps=2)

    def runner(arm, folder):
        return DryRun(ctx, arm, "U1", 0, settings, sessions, ctx.out / folder)

    frozen = runner("F", "F").run()
    full = runner("FB", "FB").run()
    partial = runner("FB", "FB-resume")
    try:
        partial.run(stop_after=1)
    except E.Paused:
        if partial.done != ["S08a"] or not (partial.out / "LATEST").is_file():
            raise
    else:
        raise RuntimeError("FB did not pause at the first checkpoint.")
    del partial
    ctx.tap = E.NBestTap()
    resumed = runner("FB", "FB-resume")
    replay = resumed.run()
    if {row["session"] for row in resumed.decode_log} != {"S08b"}:
        raise RuntimeError("FB did not resume at the second session.")
    for result in (frozen, full, replay):
        if result["sessions"] != ["S08a", "S08b"] or not result["h_id_pass"]:
            raise RuntimeError("Session coverage or a runner identity check failed.")
    for spec in sessions:
        items = Path("items") / (spec.name() + ".jsonl")
        if cg2.sha256_file(ctx.out / "FB" / items) != cg2.sha256_file(resumed.out / items):
            raise RuntimeError("Resumed FB item records differ from uninterrupted FB.")
    for key in ("final_live", "final_loop_config_id", "n_accepted_updates", "aci", "counters"):
        if E.jsonable(replay[key]) != E.jsonable(full[key]):
            raise RuntimeError(f"Resumed FB differs on {key}.")


class DryRun(cg2.Run2):
    def session(self, spec):
        row = super().session(spec)
        if self.arm == "FB":
            for stage in ("u1", "nightly"):
                fit = row["fits"][stage]
                if fit["n_labels"] <= 0 or fit["broken"] or not math.isfinite(fit["loss"]):
                    raise RuntimeError(f"{spec.name()} {stage} needs a nonempty, successful fit with finite loss.")
        return row


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        out = reserve_scratch()
    except (OSError, ValueError) as exc:
        print(f"Could not reserve fresh S8 scratch ({type(exc).__name__}).", file=sys.stderr)
        return 2
    print(f"S8 scratch: {out}", flush=True)
    with (out / "run.log").open("x", encoding="utf-8", buffering=1) as log:
        try:
            with redirect_stdout(log), redirect_stderr(log):
                cfg = cg2.merged_config()
                check_route_inputs()
                cg2.check_frozen_hashes(cfg)
                ctx = cg2.Ctx(cfg, out, "cpu", print, dry={"batch": 4, "null_trials": 20},
                              store=S8Store(Path(cfg["t15_derived"])))
                ctx.route_fn = single_thread_word_route
                ctx.ensure_model(cg2.resolve(cfg["frozen"]["base_ckpt"]))
                run_sessions(ctx, E.read_json(cg2.ROOT / cfg["e2_grid"]))
        except Exception:
            traceback.print_exc(file=log)
            print("S8 dry run failed. See the private scratch run.log.", file=sys.stderr)
            return 1
    print("S8 dry run passed. FB resumed from S08a and matched uninterrupted FB.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
