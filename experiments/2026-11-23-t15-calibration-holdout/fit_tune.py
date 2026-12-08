"""Fit the registered A/B pipeline on the full tune set after holdout training.

Run fit_tune.py for aggregate JSON, or use fit_tune() for numerical values.
--reference-smoke exercises the same fit with the pre-training decoder. Its
values are smoke diagnostics only. Arm R uses the separate pinned P15-22 values.
"""
import argparse
import importlib.util
import json
import math
import os
import sys
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decode_tune as D
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.calibration import fit_frame_temperature


def upstream(scratch):
    path = HERE.parent / "2026-11-16-f2-e3-llm-grounding" / "run.py"
    spec = importlib.util.spec_from_file_location("holdout_grounding_fit", path)
    f = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f)
    f.OWN = scratch
    f.LOGF = scratch / "fit.log"
    f.CFG["llm_weight_grid"] = [1.0]
    f.CFG["llm"]["n_threads"] = 1
    if f.CFG["grounding"] != {"coverage": 0.95, "max_variants": 16, "demote_margin": 1.0}:
        raise ValueError("upstream grounding settings differ from the registered pipeline")
    return f


def word_decoder(f):
    bt = f.load_module("holdout_b2t25", HERE.parent / "2026-11-10-b2t25-trust" / "run.py")
    # The historical standalone script sets these to two at import.
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    if not Path(bt.CONFIG["word_counts_cache"]).is_file():
        bt.CONFIG["word_counts_cache"] = str(f.OWN / "word-counts.json")
    best = bt.load_json("tune.json")["best"]
    if best["edit_penalty"] != 12:
        raise ValueError("expected the registered edit-12 decoder")
    return bt.Decoders([], {k: best[k] for k in ("lm_weight", "edit_penalty", "word_bonus")})


def fit_tune(*, reference_smoke=False):
    checkpoint = "reference" if reference_smoke else "holdout"
    batch = D.tune_inputs(checkpoint=checkpoint)
    frames, texts, phonemes = batch
    if not all(len(part) == D.H.N_TUNE for part in batch):
        raise ValueError("expected the complete aligned tune set")
    streams = [NeuralTextStream(log_probs=x, frame_times=np.arange(len(x)) * 0.08,
                                vocab=list(D.B.SYMBOL_VOCAB), blank_id=0, vocab_type="phoneme")
               for x in frames]
    temperature = fit_frame_temperature(streams, phonemes).temperature
    # Both upstream caches can contain text. Start with an empty private cache
    # each time, and close the SQLite handles before removing the scratch folder.
    own = D.H.DERIVED_ROOT.resolve() / "t15-calho"
    if own.resolve() != own:
        raise ValueError("redirected pipeline-fit folder")
    with TemporaryDirectory(prefix="tune-fit-", dir=own) as tmp, ExitStack() as stack:
        f = upstream(Path(tmp))
        dec = word_decoder(f)
        scorer, rewriter = f.make_llm()
        for resource in (scorer, rewriter):
            stack.callback(resource.store.db.close)
        pipe = f.Pipeline("t15", dec, scorer, rewriter)
        prep = f.stage_prep("tune", pipe, batch)
        pipe.fluent_thr = prep["fluent_logp_per_word"]
        ground = f.stage_ground_prep("tune", pipe, batch, temperature)
    return dict(checkpoint=checkpoint, n_tune=len(texts), frame_temperature=temperature,
                tau=ground["tau"], fluent_logp_per_word=pipe.fluent_thr,
                llm_weight=ground["llm_weight"], max_variants=16, demote_margin=1.0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-smoke", action="store_true")
    args = parser.parse_args(argv)
    # Upstream progress goes to stderr. Stdout is a single strict JSON object.
    with redirect_stdout(sys.stderr):
        result = fit_tune(reference_smoke=args.reference_smoke)
    if result["tau"] == math.inf:  # P15-05 conformal rank can land on an OOV truth.
        result["tau"] = "inf"
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
