"""Generated P15-67 complete-study replay, plan sections 4-6. No execution grant.

Upstream verifies admission, source identity, assignments, evaluation provenance,
audit and clock completion, then independently pins the ordered roster and
attempts with evidence_digest. Do not derive expected_sha256 from the candidate.
A matching digest establishes consistency only. Partial/capped reports are separate.
Inject the reviewed training controls and frozen Plan B emg_seeds_rules.
"""

from hashlib import sha256
import json
from typing import NamedTuple

from . import session_controls, session_pair, session_verdict


# Project F3 result metadata to these fields plus c1_shuffled_cer only when
# applicable. Represent private trial arrays once, in the bound Row sequences.
FIELDS = frozenset("""
    stage arm sessions budget lr seed j steps run attempt init_seed label_deranged
    n_train blank_bias source_sha256 copy_head prior_loss final_train_loss trained
    test_cer_final
""".split())


class Attempt(NamedTuple):
    """One chronological attempt, including unsuccessful retries.

    trials uses control='normal', draw=None or control='C2', draw=j.
    c1 uses control='C1', draw=None for normal CER <= 0.70 only.
    """
    result: dict
    trials: tuple[session_pair.Row, ...]
    c1: tuple[session_pair.Row, ...] = ()


def evidence_digest(roster, attempts):
    raw = json.dumps(["P15-67", roster, attempts], sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode("ascii")
    return sha256(raw).hexdigest()


def _cer(rows, roster, meta, control):
    if type(rows) is not tuple or len(rows) != 50:
        raise ValueError("expected 50 ordered trials")
    j = meta["j"]
    for i, row in enumerate(rows):
        if (type(row) is not session_pair.Row or type(row.arm) is not str or row.arm != meta["arm"]
                or type(row.control) is not str or row.control != control
                or type(row.draw) is not type(j) or row.draw != j
                or any(type(v) is not int for v in row[1:8])
                or (row.budget, row.seed, row.attempt) != (meta["budget"], meta["seed"], meta["attempt"])
                or row.index != i or (row.uid, row.ref) != roster[i] or not 0 <= row.edits <= 2**53 // 50):
            raise ValueError("mismatched trial evidence")
    return sum(r.edits for r in rows) / sum(r.ref for r in rows)


def _snapshot(item, roster):
    if type(item) is not Attempt or type(item.result) is not dict:
        raise ValueError("expected retained or retried attempt")
    r = item.result.copy()
    if not FIELDS <= r.keys() or type(r["sessions"]) is not list:
        raise ValueError("missing attempt metadata")
    r["sessions"] = r["sessions"].copy()
    if (any(type(s) is not str for s in r["sessions"])
            or any(type(k) is not str or (k != "sessions" and type(v) not in (str, int, float, bool, type(None)))
                   for k, v in r.items())):
        raise ValueError("invalid attempt metadata")
    normal = r["j"] is None
    cer = _cer(item.trials, roster, r, "normal" if normal else "C2")
    applies = normal and cer <= 0.70
    if r.keys() != (FIELDS | {"c1_shuffled_cer"} if applies else FIELDS):
        raise ValueError("unexpected or missing attempt fields")
    if type(r["test_cer_final"]) not in (int, float) or r["test_cer_final"] != cer:
        raise ValueError("inconsistent pooled CER")
    if applies:
        if (type(r["c1_shuffled_cer"]) not in (int, float)
                or r["c1_shuffled_cer"] != _cer(item.c1, roster, r, "C1")):
            raise ValueError("inconsistent shuffled CER")
    elif type(item.c1) is not tuple or item.c1:
        raise ValueError("unexpected shuffle")
    return Attempt(r, item.trials, item.c1)


def report(attempts, *, roster, expected_sha256, source_sha256, controls, rules):
    """Replay one complete generated sequence against 50 trusted (uid, length) pairs."""
    if (type(attempts) not in (list, tuple) or type(roster) not in (list, tuple)
            or type(source_sha256) is not str):
        raise ValueError("expected ordered sequences and source digest")
    roster = tuple(roster)
    if (len(roster) != 50 or any(type(p) is not tuple or len(p) != 2
            or type(p[0]) is not int or p[0] < 0 or type(p[1]) is not int
            or not 1 <= p[1] <= 2**53 // 50 for p in roster)
            or len({uid for uid, _ in roster}) != 50):
        raise ValueError("invalid paired roster")
    snapshot = tuple(_snapshot(item, roster) for item in tuple(attempts))
    if type(expected_sha256) is not str or evidence_digest(roster, snapshot) != expected_sha256:
        raise ValueError("changed evidence")
    retained = controls.validate_attempts("emg", [a.result for a in snapshot], source_sha256=source_sha256)
    by_run = {a.result["run"]: a for a in snapshot}
    if (evidence_digest(roster, snapshot) != expected_sha256
            or any(by_run[r["run"]].result is not r for r in retained.values())):
        raise ValueError("changed attempt during retention")
    normal, evidence, details, pairs = {}, {}, {}, {}
    for budget in (12, 3, 24):
        for arm in ("R", "E0", "E"):
            key = f"{arm}_{budget}"
            rows = [r for r in retained.values() if r["budget"] == budget and r["arm"] == arm]
            ev, seeds = session_controls.assess(arm, budget, rows)
            if ev.missing:
                raise ValueError("incomplete control evidence")
            evidence[key] = ev
            details[key] = dict(**ev._asdict(), seeds=seeds)
            normal[key] = tuple(t for r in rows if r["j"] is None for t in by_run[r["run"]].trials)
            if arm != "R":
                pairs[key] = session_pair.compare(arm, budget, normal[key], normal[f"R_{budget}"],
                                                  roster=roster, rules=rules)
    decisions = {k: p["verdict"] for k, p in pairs.items()}
    result = session_verdict.classify(decisions, evidence)
    for key, cell in result["cells"].items():
        # Keep the statistical direction separate from the qualified decision.
        pairs[key].update(raw_verdict=cell["raw"], verdict=cell["verdict"])
        for side in ("arm", "baseline"):
            cell[side] = cell[side]._asdict()
    counts = dict(attempts=len(snapshot), retries=len(snapshot) - len(retained),
                  normals=sum(r["j"] is None for r in retained.values()),
                  c1_applicable=sum(e.applicable for e in evidence.values()),
                  first_draws=sum(r["j"] == 0 for r in retained.values()),
                  extras=sum(r["j"] in (1, 2) for r in retained.values()),
                  flagged=sum(not r["trained"] for r in retained.values()))
    return dict(result, generated_only=True, source_sha256=source_sha256,
                counts=counts, controls=details, comparisons=pairs)
