"""CPU replay from frozen decoder output to application text delivery, with paired controls.

The real command takes --data-root ROOT and --speech-profile PROFILE. Use the original
profile.json from derived/p3-08-collector-replay/m4-13. The same directory supplies
nbest-val_eval.json. Under ROOT/derived, m4-13 supplies logprobs-m4-13-long0-val_eval.npz
and decode-m4-13-long0-val_eval.json (also accepted together in trust-reruns-m4-13).
m4-01-02-lookahead supplies sessions.json and texts.json. Under ROOT, supply
lexicon/cmudict/cmudict.dict, lm/eng_tatoeba_word_counts.json and lm/eng_tatoeba_6gram_mkn.npz.
The historical speech replay's results.md documents the original decoder and calibration.
The measurement reads these files locally. Only its aggregate report goes to stdout.
For paired null-window false activation, see docs/paired-null-replay.md.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import time

import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.benchmark.safe_wpm import prefix_outcome
from fidetype.collector.exporters import OsTextExporter
from fidetype.trust.personal import UserProfile
from fidetype.streams.spec import NeuralTextStream


ROOT = Path(__file__).resolve().parents[2]
HISTORICAL = ROOT / "experiments/2026-11-17-p3-08-b2t25-collector-replay"


def t15_inputs(profile, root):
    spec = importlib.util.spec_from_file_location("published_replay", HISTORICAL / "run.py")
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    derived = root / "derived"
    source.D_IN = derived / "m4-01-02-lookahead"
    outputs = derived / "m4-13"
    if not (outputs / "logprobs-m4-13-long0-val_eval.npz").is_file():
        outputs = derived / "trust-reruns-m4-13"
    summary = json.loads((HISTORICAL / "results/m4-13-summary.json").read_bytes())
    if json.loads((outputs / "decode-m4-13-long0-val_eval.json").read_bytes())["checkpoint_sha256"] != summary["decoder_checkpoint_sha256"]:
        raise ValueError("held-out decoder revision differs from the recorded replay")
    guard = UserProfile.load(profile).load_guard(audit_text=False)
    if guard.config_id != "tcfg-aee7fe896ecfca23":
        raise ValueError("supply the original calibration profile for the long-lookahead speech replay")
    ids, arrays, refs = source.load_part(outputs / "logprobs-m4-13-long0-val_eval.npz", "val_eval")
    if len(ids) != summary["replay"]["of"]:
        raise ValueError("held-out trial inventory differs")
    archived = json.loads((derived / "p3-08-collector-replay/m4-13/nbest-val_eval.json").read_bytes())
    rows = [(ids[i], arrays[i], refs[i], archived[ids[i]]) for i in source.pick_trials(len(ids), summary["replay"]["trials"])]
    module = source.load_module("speech_word_decoder", ROOT / "experiments/2026-11-10-b2t25-trust/run.py")
    # Use the original decoder implementation with relocatable, existing assets.
    for key, rel in {"cmudict": "lexicon/cmudict/cmudict.dict", "char_lm": "lm/eng_tatoeba_6gram_mkn.npz",
                     "word_counts_cache": "lm/eng_tatoeba_word_counts.json"}.items():
        if not (root / rel).is_file():
            raise ValueError(f"missing replay dependency: {rel}")
        module.CONFIG[key] = str(root / rel)
    tune = module.load_json("tune.json")["best"]
    model = module.Decoders([], {k: tune[k] for k in ("lm_weight", "edit_penalty", "word_bonus")})

    def decode(lp):
        stream = NeuralTextStream(log_probs=lp, frame_times=np.arange(len(lp))*source.FRAME_PERIOD,
                                  vocab=list(source.B.SYMBOL_VOCAB), blank_id=0, vocab_type="phoneme")
        model._wcache = {}
        return [{"text": c.text, "score": round(float(c.score), 4)} for c in model.words_fn(stream).candidates
                if math.isfinite(float(c.score))]

    return rows, decode, guard, "Brain-to-Text speech replay, CC0"


def generated_inputs():
    from fidetype.collector import bench
    rng = np.random.default_rng(42)
    rows = [(f"{i//3}|demo|{i}", bench.implant_nbest(t, rng), t, None) for i, t in enumerate(bench.PHRASES * 2)]
    return rows, lambda scores: scores, bench.implant_nbest_guard(), "generated smoke"


def uniform(x):
    if isinstance(x, np.ndarray):
        return np.full_like(x, -np.log(x.shape[1]))
    return [dict(c, score=0.) for c in x]


def deliver(decode, guard, sample, sink):
    start = time.perf_counter_ns()
    candidates = decode(sample)
    decision_start = time.perf_counter_ns()
    if guard is None:
        text = candidates[0]["text"] if candidates else ""
        event = {"type": "trust_decision", "action": "COMMIT" if text.strip() else "ABSTAIN",
                 "is_final": True, "shown": [text]}
    else:
        result = guard.decide(candidates or [{"text": "", "score": 0.}])
        event = dict(result.event, shown=list(result.choices), is_final=True)
    before = len(sink.typed)
    sink.deliver([("replay", event)])
    stop = time.perf_counter_ns()
    typed = sink.typed[-1] if len(sink.typed) > before else None
    return (stop-start)/1e6, (stop-decision_start)/1e6, typed, event.get("complete", True), candidates


def wrong_delivery(text, reference, complete):
    if text is None:
        return False
    words = normalize_words(text)
    return not words or not prefix_outcome(words, normalize_words(reference), complete)["correct"]


def collect(rows, decode, guard):
    sinks = [OsTextExporter("application", lambda _: None) for _ in range(2)]
    # Warm both paths on the same first input before taking measurements.
    for g in (None, guard):
        deliver(decode, g, rows[0][1], OsTextExporter("warmup", lambda _: None))
    values = []
    for i, (_, sample, ref, archived) in enumerate(rows):
        arms = [[], []]
        for control, x in enumerate((sample, uniform(sample))):
            first_candidates = None
            for arm in ((0, 1) if (i+control) % 2 == 0 else (1, 0)):
                elapsed, decision_ms, text, complete, candidates = deliver(decode, guard if arm else None, x, sinks[arm])
                if first_candidates is not None and first_candidates != candidates:
                    raise ValueError("paired decodes disagree")
                if not control and archived is not None and candidates != archived:
                    raise ValueError("decoded candidates differ from the archived output")
                first_candidates = candidates
                if control:
                    arms[arm].append(float(text is not None))
                else:
                    wrong = wrong_delivery(text, ref, complete)
                    arms[arm].extend((elapsed, decision_ms, float(wrong)))
        values.append(arms)
    return np.array(values), np.array([r[0].split("|")[0] for r in rows])


def inventory_digest(rows):
    digest = hashlib.sha256()
    for key, sample, ref, archived in rows:
        array = isinstance(sample, np.ndarray)
        meta = [key, ref, archived, sample.shape if array else sample]
        payload = json.dumps(meta, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
        digest.update(len(payload).to_bytes(8, "big"))
        digest.update(payload)
        if array:
            digest.update(np.asarray(sample, dtype="<f4").tobytes())
    return digest.hexdigest()


def statistics(values):
    result = {}
    for arm, label in enumerate(("unguarded", "guarded")):
        for q in (50, 95):
            result[f"{label}_replay_p{q}_ms"] = np.percentile(values[:, arm, 0], q)
        result[label+"_wrong_per_trial"] = values[:, arm, 2].mean()
        result[label+"_commits_per_uniform_trial"] = values[:, arm, 3].mean()
    for q in (50, 95):
        result[f"paired_overhead_p{q}_ms"] = np.percentile(values[:, 1, 1]-values[:, 0, 1], q)
    return result


def measure(rows, decode, guard, source, draws=2000):
    values, groups = collect(rows, decode, guard)
    clusters = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    if len(clusters) < 2:
        raise ValueError("session intervals require at least two clusters")
    observed = statistics(values)
    samples = {k: [] for k in observed}
    rng = np.random.default_rng(0)
    for _ in range(draws):
        idx = np.concatenate([clusters[i] for i in rng.integers(len(clusters), size=len(clusters))])
        for k, v in statistics(values[idx]).items():
            samples[k].append(v)
    return {"source": source, "trials": len(rows), "sessions": len(clusters), "input_sha256": inventory_digest(rows),
            "boundary": "in-memory decoder output through word decoding, policy and local application sink",
            "ci": {"method": "paired session bootstrap", "level": .95, "draws": draws, "seed": 0},
            "metrics": {k: {"value": float(v), "ci": np.percentile(samples[k], [2.5, 97.5]).tolist()}
                        for k, v in observed.items()}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--generated", action="store_true")
    group.add_argument("--speech-profile", type=Path, help="original local speech replay calibration profile")
    group.add_argument("--generated-null", action="store_true", help="paired false activation on generated idle windows")
    group.add_argument("--null-bank", type=Path, help="local annotated null windows and frozen n-best lists")
    p.add_argument("--null-profile", type=Path, help="matching local calibration profile for --null-bank")
    p.add_argument("--data-root", type=Path,
                   default=Path(os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data"))
    p.add_argument("--expect-input-sha256", help="verify the entire ordered replay inventory before measurement")
    args = p.parse_args(argv)
    for var, expected in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("OMP_NUM_THREADS", "1")):
        if os.environ.get(var) != expected:
            p.error(f"set {var}={expected} before the CPU replay")
    if args.null_profile and not args.null_bank:
        p.error("--null-profile requires --null-bank")
    if args.generated_null or args.null_bank:
        from fidetype.benchmark import paired_null
        if args.generated_null:
            if args.expect_input_sha256:
                p.error("--generated-null uses a built-in fixture")
            bank, guard = paired_null.generated_bank()
            digest = hashlib.sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest()
        else:
            if not args.null_profile or not args.expect_input_sha256:
                p.error("--null-bank requires --null-profile and --expect-input-sha256")
            bank, guard, digest = paired_null.read_bank(args.null_bank, args.null_profile, args.expect_input_sha256)
        report = paired_null.measure(bank, guard, deliver)
        print(json.dumps(dict(report, input_sha256=digest), allow_nan=False))
        return
    inputs = generated_inputs() if args.generated else t15_inputs(args.speech_profile, args.data_root.expanduser())
    if args.expect_input_sha256 and inventory_digest(inputs[0]) != args.expect_input_sha256:
        p.error("ordered replay inputs differ from the requested inventory")
    print(json.dumps(measure(*inputs), allow_nan=False))


if __name__ == "__main__":
    main()
