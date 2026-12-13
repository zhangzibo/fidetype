"""Load the ordinary real/noise guards of the registered replay, without training.

build_guards(set_name, pipe, *, repo_root, derived_root) returns (guards, failures),
both keyed by historical system name. Pass guards to pipeline_v2.run_pipeline
and retain the loader reasons for omitted systems. derived_root is the private
derived directory, not its parent. pipe supplies the historical run(arm, lp)
and commit_grounding() interfaces for this decoder input.
"""

from pathlib import Path

import numpy as np
import fidetype.trust as ft
from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.trust.halluc_bound import HallucGate

from admission import HISTORY, RESULTS, SETS, _pinned


def _sources(set_name, repo, derived):
    if set_name == "m413":
        root = derived / "f2-reruns-m4-13"
        return {
            "m4-13-p15-05-A0_ngram": ("A0_ngram", root / "p15-05/guard-t15-A0_ngram.json"),
            "m4-13-p15-05-B0_rescore": ("B0_rescore", root / "p15-05/guard-t15-B0_rescore.json"),
            "m4-13-p15-06-B1_rescore_G": ("B1_rescore_G", root / "p15-06/guard-B1_rescore_G.json"),
            "m4-13-p15-06-B1_rescore_G@single": ("B1_rescore_G", root / "p15-06/guard-B1_rescore_G-single.json"),
        }
    p5 = derived / "f2-e3-llm-grounding"
    p6 = derived / "p15-06-halluc-bound"
    if set_name == "t12":
        p5, p6 = p5 / "t12", p6 / "t12"
    p14 = repo / "experiments/2026-11-16-p14-03-replay-validation/results"
    return {
        "p14-03-guard": ("A0_ngram", p14 / f"guard-{set_name}-a0.05.json"),
        "p15-05-B0_rescore": ("B0_rescore", p5 / f"guard-{set_name}-B0_rescore.json"),
        "p15-06-B1_rescore_G": ("B1_rescore_G", p6 / "guard-B1_rescore_G.json"),
    }


def _load(path, arm_name, decoder_name, pipe):
    grounded = arm_name == "B1_rescore_G"
    arm = {"rescore": arm_name != "A0_ngram", "rewrite": None, "ground": grounded}

    def decode(lp):
        # ft.load applies the saved frame temperature before invoking this callback.
        return pipe.run(arm, np.asarray(lp, dtype=np.float32))

    kw = {"grounding": pipe.commit_grounding()} if grounded else {}
    guard = ft.load(path, decode_fn=decode, **kw)
    # Calibrate used B.SYMBOL_VOCAB as a list (char codec) for all ten
    # systems. The word decoder interprets the columns as phoneme symbols.
    expected_input = {
        "kind": "logits", "input_scale": "log_probs", "frame_period": 0.08,
        "vocab": list(SYMBOL_VOCAB), "blank_id": 0, "vocab_type": "char",
        "decoder": {"name": decoder_name, "version": "0", "modality": "intracortical"},
    }
    codec = guard.to_dict()["input"]
    if codec != expected_input or type(codec["blank_id"]) is not int or guard.offer_gates:
        raise ValueError("unexpected input or offer gate")
    # The saved gate also lives outside the config ID. Check it against the
    # calibrated selection inside that ID, including the both-thresholds-off case.
    expected = None
    if grounded:
        bound = guard.config.recipe["halluc_bound"]
        if kw["grounding"].name != bound["grounding"]:
            raise ValueError("unexpected grounding")
        selected = HallucGate.from_dict(bound["selected"])
        if not selected.is_off:
            expected = selected
    if guard.halluc_gate != expected:
        raise ValueError("unexpected commit grounding gate")
    return guard


def build_guards(set_name, pipe, *, repo_root, derived_root):
    if set_name not in SETS:
        raise ValueError("unregistered decoder input")
    sources = _sources(set_name, Path(repo_root), Path(derived_root))
    summary = _pinned(HISTORY, f"{RESULTS}/results.json")[set_name]
    if ((summary["dataset"], summary["decoder"], summary["n"]) != SETS[set_name]
            or set(summary["systems"]) != set(sources)):
        raise ValueError("historical roster mismatch")
    guards, failures = {}, {}
    for system, (arm_name, path) in sources.items():
        entry = summary["systems"][system]
        try:
            if entry["status"] != "ok":
                raise ValueError("historical system unavailable")
            participant = "t12" if set_name == "t12" else "t15"
            decoder_name = (f"p14-03-{participant}" if system == "p14-03-guard"
                            else f"f2-e3-{participant}-{arm_name}")
            guard = _load(path, arm_name, decoder_name, pipe)
            if guard.config_id != entry["guard_config_id"]:
                failures[system] = "guard identity mismatch"
            else:
                guards[system] = guard
        except MemoryError:
            raise
        except Exception:
            failures[system] = "guard loading failed"
    return guards, failures
