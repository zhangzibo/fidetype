"""Optional draft floor-only WordPolicy. No study entry point or default policy.

Pin manifest_sha256() separately, then pass that pin to load_policy and produce.
A loaded policy uses private snapshots of verified resources. A fresh construction
rechecks every dependency. The identity conservatively includes all Fidetype Python
sources so changes in transitive guard and beam helpers require a new pin.
"""
from __future__ import annotations

import ast
from collections import Counter
import dataclasses
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from typing import Callable

import numpy as np

import fidetype
from fidetype import trust
from fidetype.adapters import b2t25
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
from fidetype.lm.phoneme_words import PhonemeWordDecoder, PronLexicon, unigram_logprobs
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.adaptive import GuardedUpdateLoop


HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
CG = EXPERIMENTS / "2026-12-04-commit-guard-v2"
BT = EXPERIMENTS / "2026-11-10-b2t25-trust"
PACKAGE = Path(fidetype.__file__).resolve().parent
SOURCES = {
    "cg2": CG / "cg2.py",
    "e2": EXPERIMENTS / "2026-11-23-e2-self-teaching-t15/e2.py",
    "beam": BT / "run.py",
    "replay": EXPERIMENTS / "2026-11-16-p14-03-replay-validation/run.py",
}
TEXT = {"cmudict": "cmudict.dict", "char_lm": "eng_tatoeba_6gram_mkn.npz",
        "word_counts_cache": "eng_tatoeba_word_counts.json"}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _inputs():
    cg = json.loads((CG / "config.json").read_bytes())
    frozen = cg["frozen"]
    guard = frozen["guard_dir"] + "/" + frozen["start_guard"]
    release = json.loads((PACKAGE / "pretrained/manifests/t15-m4-13.json").read_bytes())
    pins = {row["name"]: row["sha256"] for row in release["files"] if row["role"] == "text"}
    resources = {role: pins[name] for role, name in TEXT.items()}
    resources["guard"] = frozen["sha256"][guard]
    bt = json.loads((BT / "config.json").read_bytes())
    settings = {key: bt[key] for key in ("phoneme_beam", "word_decoder_fixed", "fallback_min_count")}
    best = json.loads((BT / "results/tune.json").read_bytes())["best"]
    settings["tuned"] = {key: best[key] for key in ("lm_weight", "edit_penalty", "word_bonus")}
    settings["floor"] = cg["guard_rule"]["floor"]
    if settings["floor"] != 0.90 or cg["guard_rule"]["max_commit_words"] != 1:
        raise ValueError("cg2 first-word settings differ from the draft")
    source = {key: path.read_bytes() for key, path in SOURCES.items()}
    code = {key: _sha(data) for key, data in source.items()}
    code["adapter"] = _sha(Path(__file__).read_bytes())
    for path in sorted(PACKAGE.rglob("*.py")):
        code["fidetype/" + path.relative_to(PACKAGE).as_posix()] = _sha(path.read_bytes())
    manifest = {"code": code, "settings": settings, "resources": resources, "numpy": np.__version__}
    digest = _sha(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())
    return digest, settings, resources, source


def manifest_sha256():
    """Compute the proposed pin from source and manifest metadata alone."""
    return _inputs()[0]


def _definitions(source, names, namespace):
    """Load only historical inference definitions. Runner imports set threads and create study directories."""
    tree = ast.parse(source)
    tree.body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                 and node.name in names]
    if {node.name for node in tree.body} != set(names):
        raise ValueError("missing frozen inference definition")
    exec(compile(tree, "<frozen inference>", "exec"), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in names})


def _runtime(source, settings, paths):
    ns = dict(B=b2t25, CONFIG={**settings, **paths}, np=np, re=re, math=math, json=json,
              hashlib=hashlib, Path=Path, Counter=Counter, dataclasses=dataclasses,
              PronLexicon=PronLexicon, CharNgramLM=CharNgramLM, PhonemeWordDecoder=PhonemeWordDecoder,
              unigram_logprobs=unigram_logprobs, ctc_prefix_beam_search=ctc_prefix_beam_search,
              NeuralTextStream=NeuralTextStream)
    beam = _definitions(source["beam"], ("build_lexicon", "word_counts", "Decoders"), ns)
    replay = _definitions(source["replay"], ("make_decode_fn",), ns)
    decode = replay.make_decode_fn(beam.Decoders([], settings["tuned"]))
    e2 = _definitions(source["e2"], ("norm", "NBestTap"), ns)
    cg = _definitions(source["cg2"], ("prefix_out", "gate_ok"), dict(ns, E=e2))
    tap = e2.NBestTap(decode)
    guard = trust.load(paths["guard"], decode_fn=tap, audit_text=False)
    loop = GuardedUpdateLoop()
    return lambda lp: cg.prefix_out(guard, tap, lp), lambda view: cg.gate_ok(loop, view)


@dataclasses.dataclass(frozen=True, repr=False)
class _StaticPolicy:
    sha256: str
    _view: Callable[[np.ndarray], dict]
    _gate: Callable[[dict], bool]
    _floor: float

    def decide(self, log_probs: np.ndarray) -> tuple[str, ...] | None:
        lp = np.asarray(log_probs)
        if lp.ndim != 2 or lp.shape[1] != 41 or lp.dtype.kind != "f":
            raise ValueError("expected floating T15 phoneme frames")
        if not np.isfinite(lp).all():
            raise FloatingPointError("nonfinite phoneme output")
        if not len(lp):
            return None
        v = self._view(lp)
        if not math.isfinite(v["risk"]) or not np.isfinite(v["mono"]).all():
            raise FloatingPointError("nonfinite guard output")
        if not v["mono"].size:
            return None  # cg2 uses -inf as the absent-prefix sentinel
        if not math.isfinite(v["score"]):
            raise FloatingPointError("nonfinite first-word score")
        if self._gate(v) and v["score"] >= self._floor:
            return tuple(v["words"])
        return None


def load_policy(start_guard, text_directory, expected_sha256):
    """Load exactly the pinned policy into memory. No references, weights or recordings are inputs."""
    digest, settings, pins, source = _inputs()
    if digest != expected_sha256:
        raise ValueError("static policy manifest drift")
    origins = {role: Path(text_directory) / name for role, name in TEXT.items()}
    origins["guard"] = Path(start_guard)
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for role, origin in origins.items():
            data = origin.read_bytes()
            if _sha(data) != pins[role]:
                raise ValueError(f"static policy resource drift ({role})")
            path = Path(tmp) / (TEXT.get(role) or "start_guard.json")
            path.write_bytes(data)
            paths[role] = path
        view, gate = _runtime(source, settings, paths)
    return _StaticPolicy(digest, view, gate, settings["floor"])
