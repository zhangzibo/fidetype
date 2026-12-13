"""In-memory ordinary real/noise decoder pipeline for guards_v2.build_guards.

Construct one FrozenDecoderPipeline per decoder input. Supply its configured
historical word decoder (words_fn and _wcache), pronunciation lexicon, shared
FrozenFluency, and already decoded n-best cache mappings. Supply P5 even when
empty; P6 and the prior signal-run cache are optional. Keep input mappings and
decoder settings stable during replay. No private files are opened here.
The registered P5 config and decoder-specific calibration results come from
the historical Git tree. Frame temperature is applied by the loaded guard.
"""

from copy import deepcopy
import hashlib
import math

import numpy as np

from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.lm.llm import rescore
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.grounding import GroundingCheck, lexicon_label_fn
from fidetype.trust.halluc_bound import CommitGrounding

from admission import HISTORY, _pinned


P5 = "experiments/2026-11-16-f2-e3-llm-grounding"
RESULTS = {
    "t15": f"{P5}/results/results-t15.json",
    "t12": f"{P5}/results/results-t12.json",
    "m413": "experiments/2026-11-17-f2-m4-13/results/results-t15.json",
}
GROUNDING_NAME = "cmudict-phonemes (16 variants), anchor = base top-1 without LLM"


def _input(x):
    # B1 grounds on the guard's float32 layout; row reductions can depend on it.
    lp = np.asarray(x, dtype=np.float32)
    # The historical byte key omits shape; it is specific to this vocabulary.
    if lp.ndim != 2 or not len(lp) or lp.shape[1] != len(SYMBOL_VOCAB):
        raise ValueError("expected a nonempty frame matrix in the registered phoneme vocabulary")
    return lp, hashlib.sha1(lp.tobytes(order="C")).digest()


class FrozenDecoderPipeline:
    def __init__(self, set_name, *, lexicon, decoder, scorer, p5_cache, p6_cache=None, previous=None):
        if set_name not in RESULTS:
            raise ValueError("unregistered decoder input")
        config = _pinned(HISTORY, f"{P5}/config.json")
        prep = _pinned(HISTORY, RESULTS[set_name])["ground_prep"]
        self._arms = tuple(config["arms"][name] for name in ("A0_ngram", "B0_rescore", "B1_rescore_G"))
        settings = config["grounding"]
        symbols = {symbol: i for i, symbol in enumerate(SYMBOL_VOCAB)}
        self._sep = symbols[" "]
        labels = lexicon_label_fn(lexicon.prons, symbols, word_sep=" ", max_variants=settings["max_variants"])
        self._grounding = GroundingCheck(labels, tau=prep["tau"], blank=0, demote_margin=settings["demote_margin"])
        self._weight = prep["llm_weight"]
        self._decoder = decoder
        self._scorer = scorer
        self._base = dict(p5_cache)
        if p6_cache is not None:
            self._base.update(p6_cache)
        self._mine = {} if previous is None else dict(previous)

    def _nbest(self, lp, key):
        hit = self._base.get(key)
        if hit is None:
            hit = self._mine.get(key)
        if hit is not None:
            return hit

        stream = NeuralTextStream(log_probs=np.ascontiguousarray(lp), frame_times=np.arange(len(lp)) * 0.08,
                                  vocab=list(SYMBOL_VOCAB), blank_id=0, vocab_type="phoneme")
        # The historical words_fn has a coarse stream key. Two new noise inputs
        # can share its rounded sum even though their byte keys differ.
        self._decoder._wcache = {}
        candidates = self._decoder.words_fn(stream).candidates
        rows = []
        for candidate in candidates:
            row = {"text": candidate.text, "score": float(candidate.score)}
            for field in ("logp_acoustic", "logp_lm"):
                value = float(getattr(candidate, field))
                if math.isfinite(value) and value <= 0:
                    row[field] = value
            if candidate.char_confidences:
                row["char_confidences"] = [min(1., max(0., float(c))) for c in candidate.char_confidences]
            rows.append(row)
        self._mine[key] = rows
        return rows

    def run(self, arm, x):
        """Decode the guard-tempered matrix with its own language side."""
        if arm not in self._arms:
            raise ValueError("unregistered decoder arm")
        lp, key = _input(x)
        base = self._nbest(lp, key)
        if not base:
            return []
        items = deepcopy(base)
        if arm["rescore"]:
            items = rescore(items, self._scorer, self._weight)
        if arm["ground"]:
            anchor = base[0]["text"]
            if not anchor:
                return []
            items, _ = self._grounding.apply(items, lp, anchor, key=key)
        return items

    def _anchor(self, x):
        lp, key = _input(x)
        rows = self._nbest(lp, key)
        return rows[0]["text"] if rows else ""

    def commit_grounding(self):
        return CommitGrounding.from_grounding_check(self._grounding, word_sep_id=self._sep,
                                                    anchor_fn=self._anchor, name=GROUNDING_NAME)
