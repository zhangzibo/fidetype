"""Draft-only composition of the weaker-noise stages for one decoder input."""

from pathlib import Path

import admission
from decoder_v2 import FrozenDecoderPipeline
from fluency_v2 import FrozenFluency
from guards_v2 import build_guards
from inputs_v2 import load_inputs
from nbest_v2 import prepare_nbest_caches
from pipeline_v2 import run_pipeline


def run_study(set_name, *, repo_root, derived_root, decoder, lexicon, p5_cache,
              p5_scores_db, p6_scores_db, model_path, p6_cache=None,
              previous_nbest=None, previous_scores_db=None, archive_reader=None):
    """Return the pipeline's draft flags, cards and per-system failures in memory."""
    if set_name not in admission.SETS:
        raise ValueError("unregistered decoder input")
    stage = "source checkout"
    try:
        if Path(repo_root).resolve() != admission.ROOT.resolve():
            raise ValueError
        stage = "ordered input"
        held = load_inputs(set_name, derived_root=derived_root, archive_reader=archive_reader)
        stage = "n-best cache"
        caches = prepare_nbest_caches(p5_cache, p6_cache=p6_cache, previous=previous_nbest)
        stage = "fluency cache"
        scorer = FrozenFluency.from_databases(p5_scores_db, p6_scores_db, previous=previous_scores_db,
                                              model_path=model_path)
        stage = "decoder setup"
        pipe = FrozenDecoderPipeline(set_name, decoder=decoder, lexicon=lexicon, scorer=scorer, **caches)
        stage = "guard setup"
        guards, load_failures = build_guards(set_name, pipe, repo_root=repo_root, derived_root=derived_root)
        stage = "replay or evidence verification"
        result = run_pipeline(set_name, held.trial_ids, held.signals, held.truths, guards, scorer.table)
        for system, reason in load_failures.items():
            if result["failures"].get(system) == "missing guard":
                result["failures"][system] = reason
        return result
    except MemoryError:
        error_type = MemoryError
    except Exception:
        error_type = ValueError
    # Construct a new exception after leaving the handler to discard its chain.
    raise error_type(f"study {stage} failed")
