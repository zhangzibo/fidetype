"""Offline matched-budget comparison for the EEG gate. Internal benchmark only."""
from __future__ import annotations

import numpy as np


BUDGETS = (5, 10, 20, 30, 40)


def _check_probabilities(values, size, *, allow_hold=False):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError("expected one score per preview")
    for value in values:
        if allow_hold and value is None:
            continue
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError("expected a finite probability in [0, 1]")


def _orders(eeg, confidence, rng):
    """Order only eligible positions, highest estimated error first. No labels."""
    n = len(eeg)
    ties = rng.permutation(n)
    orders = {
        "real": np.lexsort((ties, -eeg)),
        "shuffled": np.lexsort((rng.permutation(n), -rng.permutation(eeg))),
        "random": rng.permutation(n),
    }
    if confidence is not None:
        ai = 1.0 - confidence
        orders["ai"] = np.lexsort((ties, -ai))
        orders["mixed"] = np.lexsort((ties, -(eeg + ai) / 2))
    return orders


def _interval(samples):
    return np.percentile(samples, [2.5, 97.5]).tolist()


def _condition(missed, sampled_rates, total, wrong, held):
    automatic = total - held
    return {
        "wrong_automatic": missed,
        "correct_automatic": automatic - missed,
        "wrong_held": wrong - missed,
        "correct_held": held - (wrong - missed),
        "wrong_rate": missed / total,
        "wrong_rate_ci95": _interval(sampled_rates),
        "wrong_among_automatic": missed / automatic if automatic else None,
    }


def compare(people, *, seed=42, draws=5000):
    """Compare simulated holds using pooled wrong automatic actions / all previews.

    Supply one dict per person with aligned lists of Boolean `wrong` labels,
    `eeg` error probabilities (None forces a hold), and optionally AI
    `confidence` in correctness for every preview. No individual rows are returned.
    The same subject resamples pair every method and budget. Intervals condition
    on the seeded rankings, including the shuffled and random controls.
    """
    if not isinstance(people, list) or not people or not all(isinstance(p, dict) for p in people):
        raise ValueError("expected a nonempty list of people")
    if type(seed) is not int or seed < 0 or type(draws) is not int or draws <= 0:
        raise ValueError("expected a nonnegative integer seed and positive integer draws")
    has_ai = "confidence" in people[0]
    if any(("confidence" in person) != has_ai for person in people):
        raise ValueError("supply AI confidence for everyone or no one")

    ranking_seed, bootstrap_seed = np.random.SeedSequence(seed).spawn(2)
    rng = np.random.default_rng(ranking_seed)
    sizes = []
    wrong = mandatory = mandatory_wrong = 0
    optional = np.zeros(len(BUDGETS), dtype=np.int64)
    # Each method collects one vector of wrong automatic counts per person.
    counts: dict[str, list[np.ndarray]] = {}
    for person in people:
        labels = person.get("wrong")
        if not isinstance(labels, list) or not labels or any(type(y) is not bool for y in labels):
            raise ValueError("expected a nonempty list of Boolean labels")
        scores = person.get("eeg")
        _check_probabilities(scores, len(labels), allow_hold=True)
        eligible = np.array([s is not None for s in scores])
        eeg = np.asarray(scores, dtype=float)[eligible]
        confidence = None
        if has_ai:
            _check_probabilities(person["confidence"], len(labels))
            confidence = np.asarray(person["confidence"], dtype=float)[eligible]

        # Prefixes of one ranking give nested holds at every budget.
        orders = _orders(eeg, confidence, rng)
        quota = len(eeg) * np.asarray(BUDGETS) // 100
        optional += quota
        sizes.append(len(labels))
        truth = np.asarray(labels)
        wrong += int(truth.sum())
        mandatory += len(labels) - len(eeg)
        mandatory_wrong += int(truth[~eligible].sum())
        available = truth[eligible]
        for name, order in orders.items():
            held_wrong = np.r_[0, np.cumsum(available[order])]
            counts.setdefault(name, []).append(held_wrong[-1] - held_wrong[quota])

    total = sum(sizes)
    n = len(people)
    matrices = {name: np.stack(vectors) for name, vectors in counts.items()}
    # Resample people once. Recompute the pooled denominator in every draw
    # because different people can contribute different numbers of previews.
    resamples = np.random.default_rng(bootstrap_seed).integers(n, size=(draws, n))
    denominators = np.asarray(sizes)[resamples].sum(axis=1)
    comparisons = [("real", "shuffled"), ("real", "random")]
    if has_ai:
        comparisons.append(("mixed", "ai"))
    budgets = []
    for i, pct in enumerate(BUDGETS):
        held = mandatory + int(optional[i])
        conditions = {}
        sampled = {}
        for name, vectors in matrices.items():
            per_person = vectors[:, i]
            missed = int(per_person.sum())
            sampled[name] = per_person[resamples].sum(axis=1)
            conditions[name] = _condition(missed, sampled[name] / denominators, total, wrong, held)
        gains = {}
        for method, control in comparisons:
            saved = conditions[control]["wrong_automatic"] - conditions[method]["wrong_automatic"]
            gains[f"{method}-{control}"] = {
                "gain": 100 * saved / total,
                "ci95": _interval(100 * (sampled[control] - sampled[method]) / denominators),
            }
        budgets.append({
            "budget_pct": pct,
            "eligible_holds": int(optional[i]),
            "eligible_hold_fraction": int(optional[i]) / (total - mandatory) if total > mandatory else None,
            "total_holds": held,
            "hold_fraction": held / total,
            "automatic": total - held,
            "conditions": conditions,
            "gains_pp": gains,
        })

    return {
        "licence": "internal benchmark",
        "subjects": n, "trials": total, "eligible": total - mandatory,
        "mandatory_holds": mandatory, "mandatory_wrong": mandatory_wrong,
        "wrong_without_gate": wrong, "wrong_rate_without_gate": wrong / total,
        "ai_confidence": "available" if has_ai else "N/A",
        "seed": seed, "draws": draws,
        "allocation": "Floor the eligible budget per person, then include all mandatory holds.",
        "controls": "One within-person EEG shuffle and one independent random ordering of eligible actions.",
        "ties": "Seeded random order, shared by real EEG, AI and mixed rankings.",
        "bootstrap": "Paired participant resampling with replacement, fixed rankings, 95% percentile intervals.",
        "wrong_rate": "Wrong automatic actions divided by all previews.",
        "gains_pp": "Control minus method wrong rate in percentage points. Positive means fewer errors.",
        "budgets": budgets,
    }
