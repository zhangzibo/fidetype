"""Prospective simulator-only guard comparison. Read plan.md before launch."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from fidetype.eval.harness import HarnessConfig, Item, TrustPipeline
from fidetype.lm import RETUNED, CharNgramLM, ctc_prefix_beam_search
from fidetype.streams.corpus import sentences
from fidetype.streams.simulator import NoisyDecoderSimulator, SimConfig
from fidetype.trust.guard import auroc, shuffle_stream, uniform_stream
from fidetype.trust.types import from_lm_hypotheses
from fidetype.utils.atomic import write_text_atomic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMMON = HERE.parent / "2026-11-12-paper1-r1-analyses/common.py"
BEAM = dict(RETUNED, n_best=10)
CONDITIONS = ((10, "median", 0.5), (11, "median", 1.0),
              (20, "worst", 0.5), (21, "worst", 1.0))
ARMS = {"default": (None,), "inconsistency": (0.0,), "p_top1": (1.0,),
        "blend": (0.25, 0.5, 0.75)}
NULLS = ("shuffled", "uniform", "near_uniform")


class StopRequested(Exception):
    """The operator requested a pause at a decode boundary."""


@dataclass(frozen=True)
class Row:
    wrong: bool
    default: float
    inconsistency: float
    uncertainty: float
    eligible: bool = True

    def risk(self, weight):
        if not self.eligible:
            return 1.0
        if weight is None:
            return self.default
        return (1 - weight) * self.inconsistency + weight * self.uncertainty


def adapt_beam(hypotheses, meta):
    """Attach validity to each hypothesis before the SDK merges normalized texts."""
    checked = []
    for hypothesis in hypotheses:
        h = hypothesis if isinstance(hypothesis, dict) else vars(hypothesis)
        # The SDK maps nonfinite frames to zero and can fall back to fused
        # confidences. Supply only verified acoustic evidence, or none.
        frames = (h.get("confidence_variants") or {}).get("frame", h.get("char_frame_posteriors"))
        try:
            frames = np.asarray(frames, dtype=float)
            valid = (frames.shape == (len(h["text"]),) and np.isfinite(frames).all()
                     and ((frames >= 0) & (frames <= 1)).all())
        except (TypeError, ValueError, OverflowError):
            valid = False
        checked.append(dict(h, char_confidences=frames if valid else ()))
    return from_lm_hypotheses(checked, meta, confidence_variant=None)


def score(pipe, stream, truth=None):
    raw = pipe.decode(Item(stream, ""), 0)
    if not len(raw) or not raw.top.text.strip():
        return Row(True, 1, 1, 1, False)
    wrong = raw.top.text != truth
    evidence = raw.top.char_confidences
    if (not np.isfinite(raw.scores).all() or not evidence
            or not all(0 <= x <= 1 for x in evidence)):
        return Row(wrong, 1, 1, 1, False)
    analysis = pipe.analyze(raw)
    p = float(analysis.inputs.p_top1)
    g = analysis.guard
    if not all(0 <= x <= 1 for x in (p, g.consistency, g.risk, *analysis.posteriors)):
        return Row(wrong, 1, 1, 1, False)
    return Row(wrong, float(g.risk), 1 - float(g.consistency), 1 - p)


@dataclass(frozen=True)
class Rule:
    weight: float | None
    threshold: float | None

    def commits(self, row):
        return row.eligible and self.threshold is not None and row.risk(self.weight) <= self.threshold


def counts(rule, rows):
    selected = [r for r in rows if rule.commits(r)]
    wrong = sum(r.wrong for r in selected)
    return len(selected) - wrong, wrong


def tune(batch, weights):
    clean = batch["clean"]
    if not clean or any(len(batch[key]) != len(clean) for key in NULLS):
        raise ValueError("one control per clean trial required")
    best = Rule(weights[0], None)
    rank = (0, 0)
    for weight in weights:
        for step in range(100):
            rule = Rule(weight, step / 100)
            right, wrong = counts(rule, clean)
            if 20 * wrong > len(clean) or (right, -wrong) <= rank:
                continue
            if any(rule.commits(r) for key in NULLS for r in batch[key]):
                continue
            rank, best = (right, -wrong), rule
    return best


def report(rule, batch):
    clean = batch["clean"]
    right, wrong = counts(rule, clean)
    n = len(clean)
    if not n or any(len(batch[key]) != n for key in NULLS):
        raise ValueError("incomplete evaluation")
    nulls = {key: sum(rule.commits(r) for r in batch[key]) for key in NULLS}
    auc = auroc([r.risk(rule.weight) for r in clean], [r.wrong for r in clean])
    return dict(n=n, top1_wrong=sum(r.wrong for r in clean),
                correct_commits=right, wrong_commits=wrong, abstained=n-right-wrong,
                coverage=(right+wrong)/n, wrong_per_trial=wrong/n,
                wrong_per_commit=wrong/(right+wrong) if right+wrong else None,
                null_commits=nulls, wrong_auroc=auc if math.isfinite(auc) else None,
                invalid={key: sum(not r.eligible for r in rows) for key, rows in batch.items()},
                meets_screen=bool(right and 20 * wrong <= n and not any(nulls.values())))


def compare(cal, held_out):
    # Delay even generating test streams until all four rules are immutable.
    rules = {arm: tune(cal, weights) for arm, weights in ARMS.items()}
    test = held_out()
    return {arm: dict(rule=asdict(rule), calibration=report(rule, cal), test=report(rule, test))
            for arm, rule in rules.items()}


def split(texts):
    if len(texts) != 3760 or len(set(texts[400:])) != 3360:
        raise ValueError("unexpected corpus size or overlapping prompts")
    return texts[400:3400], texts[3400:3520], texts[3520:3640], texts[3640:]


def batch(pipe, items, seed):
    rows = {key: [] for key in ("clean", *NULLS)}
    rng = np.random.default_rng(seed)
    for item in items:
        s = item.stream(0)
        rows["clean"].append(score(pipe, s, item.text))
        rows["shuffled"].append(score(pipe, shuffle_stream(s, rng)))
        rows["uniform"].append(score(pipe, uniform_stream(s, rng, 0)))
        rows["near_uniform"].append(score(pipe, uniform_stream(s, rng, 0.05)))
    return rows


def condition(decode, simulator, seed, fit, cal, test):
    def items(prompts, offset):
        return [Item(simulator.simulate(text, seed=100_000 * seed + 1000 * (offset+i)).stream, text)
                for i, text in enumerate(prompts)]

    pipe = TrustPipeline(decode, HarnessConfig(fit_policy=False, max_attempts=1))
    pipe.fit(items(fit, 0))
    arms = compare(batch(pipe, items(cal, 120), 20261217 + 2*seed),
                   lambda: batch(pipe, items(test, 240), 20261218 + 2*seed))
    baseline, blend = (arms[name]["test"] for name in ("default", "blend"))
    delta = blend["correct_commits"] - baseline["correct_commits"]
    return dict(delta_correct=delta,
                improvement=baseline["meets_screen"] and blend["meets_screen"] and delta > 0,
                frame_temperature=float(pipe.frame_scaler.temperature),
                sentence_temperature=float(pipe.calibrator.sentence.temperature), arms=arms)


def cached_decoder(fn, folder):
    # Use the historical interface with an explicit, experiment-local cache.
    spec = importlib.util.spec_from_file_location("retune_common", COMMON)
    module = importlib.util.module_from_spec(spec)
    old_path = sys.path[:]
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = old_path
    return module.DiskCachedDecoder(fn, "retuned", cache_dir=folder)


def write(path, obj):
    write_text_atomic(path, json.dumps(obj, allow_nan=False, indent=2, sort_keys=True) + "\n")


def run_one(folder, fn, simulator, seed, splits):
    cache = cached_decoder(fn, folder)

    def decode(stream):
        if (folder.parent / "STOP").exists():
            raise StopRequested("STOP requested")
        result = cache(stream)
        if cache.new >= 20:
            cache.save()
        return result

    try:
        return condition(decode, simulator, seed, *splits)
    finally:
        cache.save()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--resume", action="store_true", help="only your own trusted scratch directory")
    args = parser.parse_args(argv)
    env = {"OMP_NUM_THREADS": "1", "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1",
           "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    if any(os.environ.get(k) != v for k, v in env.items()):
        parser.error("set the CPU-only environment in plan.md before launch")
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("use a dedicated scratch directory outside the repository")
    lm_text, *splits = split(sentences(3760, seed=0))
    sources = [Path(__file__).resolve(), HERE / "plan.md", COMMON]
    for package in ("streams", "lm", "trust", "eval"):
        sources.extend(sorted((ROOT / "src/fidetype" / package).glob("*.py")))
    manifest = dict(beam=BEAM, python=sys.version, numpy=np.__version__,
                    corpus=hashlib.sha256(json.dumps([lm_text, *splits]).encode()).hexdigest(),
                    files={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sources})
    if args.resume:
        if json.loads((out / "manifest.json").read_bytes()) != manifest:
            parser.error("protocol, code or environment changed")
    else:
        out.mkdir(parents=True, exist_ok=False)
        write(out / "manifest.json", manifest)
    if (out / "summary.json").exists():
        parser.error("already complete")
    lm = CharNgramLM(order=6).train(lm_text)

    def decode(stream):
        return adapt_beam(ctc_prefix_beam_search(stream, lm, **BEAM), stream.meta)

    results = {}
    for seed, preset, temp in CONDITIONS:
        key = f"{preset}-{temp}"
        sim = NoisyDecoderSimulator(SimConfig.preset(preset, confidence_temperature=temp), seed=seed)
        try:
            results[key] = run_one(out / key, decode, sim, seed, splits)
        except StopRequested:
            return 3
        write(out / f"{key}.json", results[key])
        print(key, "saved", flush=True)
    write(out / "summary.json", results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
