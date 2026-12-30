"""Fixed four-target synchronous comparison. No I/O or execution authority.

A separate custodian must resolve the cohort.md discrepancies, authenticate
all 57 eligible identities and publish the ordered plans with a trusted pin.
Each full metadata pin covers every trial position, practice flag, split and
key list. The caller supplies immutable declarations and a private load(identity)
returning exactly that SDK block on demand. Never establish trust by pinning
candidate blocks here. No outcomes or trial lists enter the manifest.
"""

from dataclasses import asdict
from itertools import product
from math import fsum
import re

import numpy as np

from . import blocks, cohort
from .cohort import require


def manifest_digest(eligible, plans):
    """Publisher format. Bind the raw-clock sets, SDK mapping and ordered plans."""
    roster = [(hz, key, blocks.run.person(key[0]))
              for hz in sorted(eligible) for key in sorted(eligible[hz])]
    return blocks._digest(["meg-personalization-v1", roster, [asdict(p) for p in plans]])


def _validate(eligible, plans, pin):
    require(type(eligible) is dict and eligible.keys() == cohort.INVENTORY.keys())
    seen = set()
    for hz, keys in eligible.items():
        require(type(hz) is int and type(keys) in (set, frozenset))
        for key in keys:
            require(type(key) is tuple and len(key) == 3 and key not in seen)
            require(key[1] in ("ses1", "ses2") and key[2] in cohort.PAIR)
            seen.add(key)
    require(len(seen) == cohort.MATCHED)
    require(type(plans) is tuple and len(plans) == 4)
    require(type(pin) is str and pin == manifest_digest(eligible, plans))
    shared = {}
    for fold, p in zip(cohort.select(eligible), plans, strict=True):
        require(type(p) is blocks.Plan and (p.sources, p.target, p.raw_hz) ==
                (fold.sources, fold.target, fold.hz))
        require(type(p.shots) is int and p.shots == cohort.SHOTS)
        require(type(p.test_trials) is int and p.test_trials > 0)
        require(type(p.channels) is tuple and all(type(pair) is tuple for pair in p.channels))
        require(p.mne_version == plans[0].mne_version)
        blocks._Audit(p)  # Check even the final fold's declaration before opening the first.
        # Practice restarts in each block. The exact split is checked on lazy access.
        for pair, needed in ((p.blocks[-4:-2], p.shots), (p.blocks[-2:], p.test_trials)):
            require(sum(ref.trials - cohort.sb.N_TRAINING_TRIALS for ref in pair) >= needed)
        for ref in p.blocks:
            require(type(ref) is blocks.Expected and type(ref.identity) is tuple)
            require(all(re.fullmatch("[0-9a-f]{64}", h) for h in
                        (ref.source_sha256, ref.metadata_sha256, ref.data_sha256)))
            value = (ref, p.channels)
            require(shared.setdefault(ref.identity, value) == value)
    require(len(shared) == 34)
    for field in ("source_sha256", "metadata_sha256", "data_sha256"):
        require(len({getattr(ref, field) for ref, _ in shared.values()}) == len(shared))


def _fold(plan, load):
    counts = {}

    def role(name, refs, split, limit=None):
        trials = keys = 0
        for ref in refs:
            try:
                block = load(ref.identity)
            except Exception:
                # Discard private archive details and exception chains before failing.
                block = None
            require(type(block) is blocks.pp.CachedBlock and type(block.data) is type(block.ch_pos) is np.ndarray)
            yield block  # compare_blocks authenticates the entire block before extracting keys.
            for row in block.sidecar["segments"]:
                if not row["is_training"] and row["split"] == split and trials != limit:
                    trials += 1
                    keys += sum(blocks.key_class(c) is not None for c in row["key_chars"])
            del block
        counts[name + "_trials"] = trials
        counts[name + "_keys"] = keys

    refs = plan.blocks
    result = blocks.compare_blocks(plan, role("pool", refs[:-4], "train"),
                                  role("calibration", refs[-4:-2], "train", plan.shots),
                                  role("test", refs[-2:], "test"))
    require(len(counts) == 6 and all(result[k] == n for k, n in counts.items()))
    return result


def _summary(reports):
    """Central empirical 95% range, inverse CDF at .025 and .975 over 256 draws."""
    rates = {arm: [r["arms"][arm]["errors"] / r["test_keys"] for r in reports]
             for arm in ("frozen", "personal", "target_only")}
    paired = {}
    for control in ("frozen", "target_only"):
        differences = [a - b for a, b in zip(rates["personal"], rates[control], strict=True)]
        draws = sorted(fsum(draw) / 4 for draw in product(differences, repeat=4))
        paired["personal_minus_" + control] = {
            "mean": fsum(differences) / 4, "empirical_95_range": [draws[6], draws[-7]]}
    return {
        "targets": 4, "shots_per_target": cohort.SHOTS,
        "test_trials": sum(r["test_trials"] for r in reports),
        "test_keys": sum(r["test_keys"] for r in reports),
        "mean_target_key_error_rate": {k: fsum(v) / 4 for k, v in rates.items()},
        "paired_key_error_rate_deltas": paired, "paired_target_draws": 256,
        "limits": "Descriptive only. Only four targets, with overlapping source pools. Known key onsets "
                  "and whole-block preprocessing limit interpretation to synchronous classification.",
    }


def compare(eligible, plans, load, *, expected_sha256):
    """Use all four plans in cohort.select order. Negative deltas favor personalization.

    eligible maps each raw Hz to its set of fully matched block identities.
    expected_sha256 must come from independent review of the entire manifest.
    """
    try:
        _validate(eligible, plans, expected_sha256)
        return _summary([_fold(plan, load) for plan in plans])
    except (ValueError, TypeError, LookupError, AttributeError, ArithmeticError, OSError):
        pass
    raise ValueError("invalid MEG cohort, declaration or block") from None
