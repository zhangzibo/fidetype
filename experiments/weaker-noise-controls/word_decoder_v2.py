"""Build run_study's decoder and lexicon from explicit local text assets.

The P15-56 signal runner at HISTORY uses common.word_decoder for both T15
sets and t12_decoder for T12. The later SDK manifests pin the safe asset
formats, including the numeric export of the historical word trigram.
"""

import json
from pathlib import Path
import re

from fidetype.adapters.b2t25 import phonemes_to_symbols
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
from fidetype.lm.phoneme_words import PhonemeWordDecoder, PronLexicon, unigram_logprobs
from fidetype.pretrained import sha256_file
from fidetype.pretrained._word3 import WordTrigramLM
from fidetype.trust.types import from_lm_hypotheses

from admission import HISTORY, _pinned


ASSET_RELEASE = "e95577e8517f4489447f8c7a4ededae0d1ef38af"
BASE = "experiments/2026-11-10-b2t25-trust"
T12 = "experiments/2026-11-13-confirmatory-t12-v2"


class _WordRoute:
    def __init__(self, beam, wdec):
        self.beam = beam
        self.wdec = wdec
        # FrozenDecoderPipeline resets this on misses. Its exact frame key
        # already supplies the outer memo, so no second stream cache is needed.
        self._wcache = {}

    def words_fn(self, stream):
        hypotheses = ctc_prefix_beam_search(stream, None, **self.beam)
        return from_lm_hypotheses(self.wdec.decode(hypotheses), stream.meta, confidence_variant=None)


def build_word_decoder(set_name, *, files):
    """Return kwargs for run_study. files maps SDK text roles to stable local paths."""
    if set_name not in ("t12", "t15", "m413"):
        raise ValueError("unregistered decoder input")
    base = _pinned(HISTORY, f"{BASE}/config.json")
    settings = dict(phoneme_beam=base["phoneme_beam"], fallback_min_count=base["fallback_min_count"])
    if set_name == "t12":
        config = _pinned(HISTORY, f"{T12}/config.json")
        tuned = config["word_decoder_tuned"]
        settings["word_lm"] = {"beta": config["word_lm"]["beta"]}
        release = "t12-v2"
    else:
        best = _pinned(HISTORY, f"{BASE}/results/tune.json")["best"]
        tuned = {key: best[key] for key in ("lm_weight", "edit_penalty", "word_bonus")}
        release = "t15-m4-13"
    settings["word_decoder"] = {**base["word_decoder_fixed"], **tuned}
    manifest = _pinned(ASSET_RELEASE, f"src/fidetype/pretrained/manifests/{release}.json")
    trust = manifest["trust"]
    if trust["decoder_settings"] != settings or set(files) != set(trust["text_files"]):
        raise ValueError("word decoder settings or asset roles mismatch")
    pins = {row["name"]: row for row in manifest["files"] if row["role"] == "text"}
    paths = {role: Path(path) for role, path in files.items()}
    try:
        for role, name in trust["text_files"].items():
            path, pin = paths[role], pins[name]
            if not path.is_file() or path.stat().st_size != pin["size"] or sha256_file(path) != pin["sha256"]:
                raise ValueError("word decoder asset identity mismatch")
    except OSError:
        raise ValueError("word decoder asset unavailable") from None
    return _assemble(settings, paths)


def _assemble(settings, paths):
    lex = PronLexicon.from_cmudict(paths["lexicon"], phonemes_to_symbols,
                                   keep=lambda word: re.fullmatch(r"[a-z']+", word) is not None)
    counts = json.loads(paths["word_counts"].read_text(encoding="utf-8"))
    uni = unigram_logprobs(counts, lex.words)
    lex.set_fallback_words(w for w in lex.words if counts.get(w, 0) >= settings["fallback_min_count"])
    char = CharNgramLM.load(paths["char_lm"])
    score = char.score_sentence
    options = dict(settings["word_decoder"])
    if "word_lm" in settings:
        word = WordTrigramLM.load(paths["word_lm"])
        beta = settings["word_lm"]["beta"]

        def score(text):
            return char.score_sentence(text) + beta * word.score_sentence(text)

        # P15-56 t12_decoder limits fresh in-memory memos.
        options.update(cand_cache_size=1_000, lm_cache_size=10_000)
        char._cache.resize(50_000)
    route = _WordRoute(settings["phoneme_beam"], PhonemeWordDecoder(lex, uni, sentence_lm=score, **options))
    return {"decoder": route, "lexicon": lex}
