"""Read-only binding of the M4-06 split and its unwrapped 'ours' decoder."""

from collections import Counter
from copy import copy
from dataclasses import replace
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
from unittest.mock import patch

from caller import Decoder
from parity import NoCache, require


SOURCE = Path(__file__).resolve().parents[1] / "2026-11-10-b2t25-trust"
DECODER = "Decoders.words_fn/90b62b77f54bd2a0/splitA"
ASSETS = {
    "cmudict": ("lexicon/cmudict/cmudict.dict", "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22"),
    "char_lm": ("lm/eng_tatoeba_6gram_mkn.npz", "616a201e4c846490f99849aad0eaa98877d19ac05380f2c180f4d25fbcc3c538"),
    "word_counts_cache": ("lm/eng_tatoeba_word_counts.json", "a6143894c6b64d13852656774c63f492547ec17e684ac4be8fd5cd2dfa8c393f"),
}


def historical():
    path = SOURCE / "run.py"
    for p, digest in (
        (path, "90b62b77f54bd2a06f2c6bef8a742c24218b5c95b4af5be1e0bc0132a941ab09"),
        (SOURCE / "config.json", "7e7caa79c193fd0d229f3340134ed4bf02dd82fe547f28174c7db813585034e5"),
    ):
        require(sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest, "decoder_provenance")
    spec = importlib.util.spec_from_file_location("historical_b2t", path)
    bt = importlib.util.module_from_spec(spec)
    # This script sets thread counts at import. Confine its assignments to a
    # temporary mapping so they never reach the process or native libraries.
    with patch.object(os, "environ", dict(os.environ)):
        spec.loader.exec_module(bt)
    best = bt.load_json("tune.json")["best"]
    options = {k: best[k] for k in ("lm_weight", "edit_penalty", "word_bonus")}
    require(options == dict(lm_weight=1, edit_penalty=12, word_bonus=3)
            and bt.CONFIG["vocab_size_main"] == 125000, "decoder_provenance")
    return bt, options


def streams(bt, root):
    """Independently reconstruct the split and the historical symbol stream metadata."""
    trials = bt.B.load_copytask(root / "brain-to-text-25/t15_copyTask.pkl", verify=True)
    fit, test = bt.split(trials)
    require(len(fit) == 812 and len(test) == 816, "manifest")
    for trial in test:
        stream = bt.B.to_symbol_stream(bt.B.trial_stream(trial))
        # Only these five keys and the package version changed since d63e6fdd.
        for key in ("implant.features", "implant.bin_s", "implant.areas", "data.licence", "data.research_only"):
            del stream.meta[key]
        stream.meta["adapter.version"] = "0.0.1"
        yield stream


def assets(root):
    for name, (relative, digest) in ASSETS.items():
        path = root / relative
        data = path.read_bytes()
        require(sha256(data).hexdigest() == digest, "decoder_provenance")
        yield name, path, data


def resources(bt, root, options):
    for name, path, data in assets(root):
        bt.CONFIG[name] = str(path)
        if name == "word_counts_cache":
            counts = Counter(json.loads(data))
    # No corpus fallback, writing, published sentence lookup or DiskCachedDecoder.
    bt.word_counts = lambda: counts
    return bt.Decoders([], options)


def fresh(base):
    # Share static model tables and lexicon only. make_wdec would share memos.
    dec = copy(base)
    dec.lm = copy(base.lm)
    dec.wdec = replace(base.wdec, sentence_lm=dec.lm.score_sentence)
    dec._wcache, dec.lm._cache = NoCache(), NoCache()
    dec.wdec._cand_cache, dec.wdec._lm_cache = NoCache(), NoCache()

    def disabled():
        return (dec.words_fn.__func__ is type(base).words_fn and dec.words_fn.__self__ is dec
                and dec.wdec.sentence_lm.__self__ is dec.lm
                and all(type(c) is NoCache for c in
                        (dec._wcache, dec.lm._cache, dec.wdec._cand_cache, dec.wdec._lm_cache)))

    return Decoder(DECODER, dec.words_fn, disabled)
