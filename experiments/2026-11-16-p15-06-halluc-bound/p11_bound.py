"""Generated, in-memory P11 arm-P replay of the P15-06 joint rule."""
from importlib.util import module_from_spec, spec_from_file_location
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np

from fidetype import trust
from fidetype.adapters import emg2qwerty as emg
from fidetype.trust import halluc_bound as H
from fidetype.utils.binomial import clopper_pearson


HERE = Path(__file__).resolve().parent
# Reuse the experiment's in-memory P11-09 parser, never its study runner.
_spec = spec_from_file_location("p11_window_reader", HERE.parent / "2026-11-16-p5-01-personal/p11_personal.py")
reader = module_from_spec(_spec)
_spec.loader.exec_module(reader)


def require(condition):
    if not condition:
        raise ValueError("Incompatible generated P11 bound inputs.")


def words(keys):
    # This generated subdomain has a bijection, including literal Space keys.
    require(isinstance(keys, str) and re.fullmatch("[a-z]+(?:_[a-z]+)*", keys))
    return keys.replace("_", " ")


class FixtureGrounding(H.CommitGrounding):
    def __init__(self, anchor):
        require(callable(anchor))
        vocab = emg.key_ctc_vocab()
        super().__init__(lambda phrase: [[vocab.index(c) for c in phrase.replace(" ", "_")]],
                         word_sep_id=vocab.index("_"), anchor_fn=lambda lp: words(anchor(lp)),
                         name="generated letter words, base key-beam top-1")

    def stats(self, log_probs, text):
        return super().stats(log_probs, words(text))


class FixtureScorer:
    """SDK sees one key token. Supply the rendered per-word score for that token."""
    def __init__(self, scorer):
        require(callable(getattr(scorer, "score", None)))
        self.scorer = scorer

    def score(self, texts):
        phrases = [words(text) for text in texts]
        values = self.scorer.score(phrases)
        require(len(values) == len(phrases))
        return [value / len(phrase.split()) for value, phrase in zip(values, phrases)]


def check_splits(splits, session_owners):
    sessions = {}
    for session, user in session_owners.items():
        sessions.setdefault(user, []).append(session)
    eligible = [user for user, days in sessions.items() if len(days) >= 8]
    ranked = sorted(eligible, key=lambda u: hashlib.sha256(("fidetype-p11-01-2026-11-16" + u).encode()).digest())
    users = sorted(ranked[:8])
    require(len(users) == 8 and splits["test_users"] == users)
    personal = {}
    for user in users:
        days = sorted(sessions[user])
        personal[user] = dict(train=days[:-4], val=days[-4:-2], test=days[-2:])
    require(splits["personal"] == personal)
    require(splits["generic_train"] == sorted(s for s, u in session_owners.items() if u not in personal))
    for role in ("val", "test"):
        require(splits["generic_" + role] == sorted(s for parts in personal.values() for s in parts[role]))


def checked_control(value, receipt, row, weight):
    matrix = reader._matrix(value, row["end"] - row["lo"])
    digest = hashlib.sha256(matrix.astype("<f4", copy=False).tobytes(order="C")).hexdigest()
    require(receipt == dict(source=f"u{row['i']}-s0-shuf33.npy", session=row["session"], unit=row["unit"],
                            weights_sha256=weight, lo=row["lo"], end=row["end"], sha256=digest))
    return matrix


def replay_generated(splits, track_roles, weights, exports, bindings, truths, shuffled,
                     primary, *, session_owners, control_receipts, scorer, fluent_threshold, anchor):
    """Use independent arm-P status and full-session bindings. Return pooled counts only."""
    require(type(fluent_threshold) in (int, float) and math.isfinite(fluent_threshold))
    llm = FixtureScorer(scorer)
    grounding = FixtureGrounding(anchor)
    check_splits(splits, session_owners)
    users = splits["test_users"]
    require(len(set(users)) == len(users) == 8 and primary["arm"] == "P"
            and primary["status"] == "guard" and primary["config_id"])
    control_rows = {}
    seen = set()
    inputs = {"val": [], "test": []}
    labels = {"val": [], "test": []}
    units = {"val": [], "test": []}
    for i, user in enumerate(users):
        personal = splits["personal"][user]
        val, test = personal["test"]
        require(val < test and re.fullmatch("[0-9a-f]{64}", weights[user]))
        for session, role in ((val, "val"), (test, "test")):
            require(session not in seen and session not in personal["train"] and session not in personal["val"]
                    and track_roles[session] == role and session in splits["generic_test"]
                    and session not in splits["generic_train"] and session not in splits["generic_val"])
            seen.add(session)
            xs, ys = reader._windows(exports[session], session, role, i, weights[user],
                                     bindings[session], truths[session])
            if role == "val":
                for row in exports[session].prompts:
                    control_rows[row["unit"]] = row, weights[user]
            for y in ys:
                words(y)
            inputs[role].extend(xs)
            labels[role].extend(ys)
            units[role].extend(bindings[session]["units"])
    for role, tag in (("val", "cal"), ("test", "eval")):
        roster = units[role]
        digest = hashlib.sha256("\n".join(sorted(roster)).encode()).hexdigest()[:16]
        require(len(set(roster)) == len(roster) == primary["n_" + tag] and digest == primary[tag + "_digest"])
    require(set(units["val"]).isdisjoint(units["test"]))
    xs = inputs["val"]
    pick = sorted(np.random.default_rng(0).choice(len(xs), min(300, len(xs)), replace=False))
    require(set(shuffled) == {units["val"][i] for i in pick})
    require(set(control_receipts) == set(shuffled))
    nulls = []
    for i in pick:
        unit = units["val"][i]
        nulls.append(checked_control(shuffled[unit], control_receipts[unit], *control_rows[unit]))
    method = json.loads((HERE / "config.json").read_text(encoding="utf-8"))["halluc"]
    grid = {key: [math.inf if v == "inf" else v for v in values] for key, values in method["grid"].items()}
    guard = trust.calibrate(xs, labels["val"], alpha=.05, delta=.1, input_kind="logits",
                            vocab=emg.key_ctc_vocab(), blank=0, input_scale="log_probs", frame_period=.01,
                            null_inputs=nulls, null_trials=300, seed=0, modality="emg", name="p11-09-P",
                            decoder_name="fidetype-p11-01-crt+e2q-key-writer", decoder_version="1",
                            audit_text=False, grounding=grounding, llm=llm, fluent_threshold=fluent_threshold,
                            halluc_select=method["select"], halluc_grid=grid, halluc_alpha=method["alpha_h"],
                            halluc_delta=method["delta_h"])
    bound = guard.sheet.halluc
    require(bound["base_config_id"] == primary["config_id"])
    actions = dict(commit=0, offer=0, withhold=0)
    wrong = fluent = 0
    for x, label in zip(inputs["test"], labels["test"]):
        decision = guard.decide(x)
        actions[decision.action] += 1
        if decision.action == "commit":
            words(decision.text)
            if decision.text != label:
                wrong += 1
                fluent += H.is_fluent(decision.text, llm, fluent_threshold)
    n = sum(actions.values())
    return {"data.licence": emg.LICENCE, "data.research_only": True, "generated_only": True,
            "feasible": bound["feasible"], "calibration_prompts": len(xs), "evaluation_prompts": n,
            **actions, "wrong_commits": wrong, "fluent_wrong_commits": fluent, "wrong_rate": wrong / n,
            "fluent_wrong_rate": fluent / n, "wrong_cp95": clopper_pearson(wrong, n),
            "fluent_wrong_cp95": clopper_pearson(fluent, n)}
