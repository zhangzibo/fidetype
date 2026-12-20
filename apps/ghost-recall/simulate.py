"""Generated participant for testing the protocol. Scores are not human results."""
from itertools import product
from random import Random
import re
from statistics import mean, stdev

import numpy as np

from quiz import Quiz, simulation_model
from recall import ARMS, SLOTS, TOPICS, calibration, controls, script, select

LABEL = "SIMULATION ONLY · generated task, signals, responses and timing. No human results."


def _extract(lines, title):
    for line in lines:
        if title in line:
            match = re.search(r"(?:reserve|requires|brought) (\d+ \w+)", line)
            if match:
                return match[1]
    return ""


def _scripted_keys(day, seed):
    # Exercise the non-hotkey denominator and a successful search in every
    # arm. Only the synthetic operator gets this deliberate positive control.
    targets = {q.slot for q in day.targets}
    shared = next(q.slot for q in day.search_questions if q.slot in targets)
    others = [i for i in range(SLOTS) if i not in targets]
    return [shared, *Random(f"manual/{seed}").sample(others, 5)]


def _exercise(day, arm, manual, seed, model):
    now = 3 * 3600
    quiz = Quiz(day, arm, manual, seed, lambda: now, model)
    lines = quiz.review()
    now = 24 * 3600
    quiz.start()
    # A deliberately simple response script. It can copy only reviewed text.
    now += 300
    quiz.submit("\n".join(lines[::2]))
    for q in day.targets:
        now += 15
        quiz.submit(_extract(lines, day.moments[q.slot].title))
    for q in day.search_questions:
        found = quiz.search(quiz.question)
        answer = _extract(found, day.moments[q.slot].title)
        now += 5 + 2 * len(found) if answer else 120
        quiz.submit(answer)
    return quiz.score()


def simulate(seed=42, material=0, model=simulation_model):
    day = script(seed, material)
    manual = _scripted_keys(day, seed)
    return {
        "mode": LABEL,
        "model": "deterministic simulation stub" if model is simulation_model else "local plugin",
        "minutes": 60, "candidates": len(day.moments), "targets": len(day.targets),
        "arms": {arm: _exercise(day, arm, manual, seed, model) for arm in ARMS},
        "controls": controls(day, manual, seed), "simulated_calibration": calibration(day),
    }


def schedule(seed):
    """Two Latin-square rows for the eight-day simulation, four reserve sets."""
    rng = Random(f"order/{seed}")
    first = rng.sample(ARMS, 4)
    order = first + first[1:] + first[:1]
    materials = rng.sample(range(len(TOPICS)), len(TOPICS))
    return list(zip(order, materials[:8])), materials[8:]


def _paired(differences):
    signs = product((-1, 1), repeat=len(differences))
    observed = sum(differences)
    above = sum(sum(s * d for s, d in zip(row, differences)) >= observed for row in signs)
    return {"gain": mean(differences) / 12, "sd": stdev(differences) / 12,
            "p_one_sided": above / 2 ** len(differences)}


def pilot(seed=42, model=simulation_model):
    """Exercise all eight scheduled days. Only the assigned arm takes each quiz."""
    plan, _ = schedule(seed)
    scores = {arm: [] for arm in ARMS}
    paired = {"r": [], "b": []}
    shifted = []
    coverage_c = []
    for number, (arm, material) in enumerate(plan):
        key = f"{seed}/{number}"
        day = script(key, material)
        manual = _scripted_keys(day, key)
        scores[arm].append(_exercise(day, arm, manual, key, model))
        shifted.append(controls(day, manual, key)["shifted"])
        hits = {name: len({q.slot for q in day.targets}.intersection(select(day.moments, name, manual, key)))
                for name in "cbr"}
        coverage_c.append(hits["c"] / 12)
        for name in paired:
            paired[name].append(hits["c"] - hits[name])
    tests = {name: _paired(delta) for name, delta in paired.items()}
    low, high = sorted(tests.values(), key=lambda t: t["p_one_sided"])
    low["holm"] = min(1., 2 * low["p_one_sided"])
    high["holm"] = max(low["holm"], high["p_one_sided"])
    rng = np.random.default_rng(seed)
    arms = {}
    for arm, rows in scores.items():
        valid = [row for row in rows if row["in_test_window"]]
        stats = {"sessions": len(rows), "excluded_timing": len(rows) - len(valid)}
        for field in ("free_accuracy", "cued_accuracy", "non_hotkey_cued_accuracy",
                      "search_accuracy", "median_correct_seconds", "kept", "estimated_record_mb"):
            values = [row[field] for row in valid if row[field] is not None]
            stats[field] = None
            if values:
                draws = rng.choice(values, size=(5000, len(values))).mean(axis=1)
                stats[field] = {"mean": mean(values), "ci95": np.percentile(draws, [2.5, 97.5]).tolist()}
        arms[arm] = stats
    null = np.mean(shifted, axis=0)
    actual = mean(coverage_c)
    return {"mode": LABEL, "arms": arms, "coverage_c_minus_control": tests,
            "coverage_c": actual, "shifted_coverage": null.tolist(),
            "futility": bool(actual <= np.percentile(null, 95))}
