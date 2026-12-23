"""T15 evidence checks in memory. No admission, inference, external files or trial logging."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

EXP = Path(__file__).resolve().parents[1]
ONLINE, JOINT = "P5-25", "P5-26"
EVAL, CAL = "val_eval", "val_select"
SCORES = "authenticated-historical-score-record"
OUTPUTS = "authenticated-historical-outputs"
REBUILD = "independent-decoder-reconstruction"

# No external authority has supplied either kind of trusted commitment.
# Neither table is populated by this tool, its caller, a file or an environment variable.
WITNESS_PINS = frozenset()
REVIEW_PINS = frozenset()


@contextmanager
def _imports():
    # Both studies use unqualified imports of different modules named replay.
    names = ("replay", "prepare_t12", "prepare_t15")
    old = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    paths = sys.path[:]
    try:
        yield
    finally:
        sys.path[:] = paths
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(old)


def _load(folder, name):
    with _imports():
        spec = importlib.util.spec_from_file_location(name, EXP / folder / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


online = _load("frozen-score-online-replay", "prepare_t15")
audit = _load("learned-score-joint-replay", "audit_sources")
joint = audit.prep
require = joint.require


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _finite(value):
    result = float(value)
    require(math.isfinite(result), "nonfinite number")
    return result


def _parse(data):
    require(type(data) is bytes, "expected exact bytes")
    return json.loads(data.decode("utf-8"), object_pairs_hook=joint.unique_object,
                      parse_float=_finite, parse_constant=_finite)


def _dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _recipe(study, basis):
    require(study in (ONLINE, JOINT) and (basis in (OUTPUTS, REBUILD) or
            (study == ONLINE and basis == SCORES)), "wrong evidence route")
    assets = _parse((EXP.parent / "src/fidetype/pretrained/manifests/t15-m4-13.json").read_bytes())
    words = {f["name"]: f["sha256"] for f in assets["files"] if f["role"] == "text"}
    require(len(words) == 3, "word resource pins")
    head = joint.replay.frozen_head()
    require(head.threshold == .87 and tuple(head.features) == tuple(audit.FEATURES)
            and len(head.features) == 13 and joint.replay.GUARD_SHA == online.GUARD_SHA
            and joint.replay.CONFIG_ID == online.GUARD_ID, "guard recipe")
    meta = dict(schema="t15-witness/1", study=study, basis=basis, config_id=online.GUARD_ID,
                protocol=online.PROTOCOL if study == ONLINE else joint.REGISTRATION,
                archive_sha256=online.ARCHIVE_SHA, checkpoint_sha256=online.CHECKPOINT_SHA,
                guard_sha256=online.GUARD_SHA, word_assets=words, word_point=[1, 12, 3],
                cutoff=0.87, word_slots=False, frame_temperature=2.37015800035291)
    if study == JOINT:
        meta.update(llm_sha256=joint.QWEN, features=list(audit.FEATURES), seed=0,
                    split=[180, 271, 271], controls=[300, 300])
    return meta


def _sessions():
    # Public prep counts and session order only. Never use private mixed metadata.
    rows = _parse(online.PREP.read_bytes())["sessions"]
    names = [r["session"] for r in rows]
    require(len(names) == 45 and names == sorted(set(names)), "session order")
    return rows


def _check_roster(part, roster, sessions, chronological):
    require(type(roster) is list and len(roster) == joint.SIZES[part], "incomplete roster")
    expected = ["session", "index", "bins", "key"] + (["block", "trial"] if chronological else [])
    counts = [0] * len(sessions)
    previous = (-1, -1)
    for row in roster:
        require(set(row) == set(expected) and joint.digest_key(row["key"])
                and all(type(row[k]) is int and row[k] >= 0 for k in expected if k != "key"),
                "invalid roster row")
        s, i = row["session"], row["index"]
        require(s < len(sessions) and (s, i) > previous and i < sessions[s]["n_" + part]
                and row["bins"] >= 14, "position or length")
        previous = s, i
        counts[s] += 1
        if chronological:
            token = f"b2t25/t15-m4-13/{sessions[s]['session']}/{row['block']}/{row['trial']}"
            require(sha(token.encode("ascii")) == row["key"], "chronological identity")
    require(counts == [s["n_" + part] - s["n_" + part + "_oov"] for s in sessions],
            "eligible counts")
    require(len({r["key"] for r in roster}) == len(roster), "duplicate trial")


def _archive_key(sessions, part, row):
    text = f"{sessions[row['session']]['session']}|{part}|{row['index']}|L0"
    return sha(text.encode("ascii"))


def _order(part, roster):
    # Stable sort retains pooled ordinal on ties, including across batch boundaries.
    return sorted(range(len(roster)), key=lambda i: (
        roster[i]["session"] if part == CAL else 0, roster[i]["bins"]))


def _matrix(value, frames):
    require(type(value) is np.ndarray and value.dtype == np.dtype("<f4")
            and value.shape == (frames, 41) and np.isfinite(value).all(), "invalid matrix")
    return np.ascontiguousarray(value)


def _matrices(part, roster, sessions, archive, rebuilt=None, pins=None):
    """Compare producer order, then recover the pooled order for controls."""
    n = len(roster)
    require(part in (CAL, EVAL) and n and len(archive) == n and (rebuilt is None or len(rebuilt) == n)
            and (pins is None or type(pins) is list and len(pins) == n), "matrix coverage")
    pooled = [None] * n
    byte_changes = numeric_changes = different = total = mismatches = 0
    maximum = absolute = 0.
    for j, i in enumerate(_order(part, roster)):
        key = _archive_key(sessions, part, roster[i])
        frames = (roster[i]["bins"] - 14) // 4 + 1
        require(frames > 0 and len(archive[j]) == 2 and archive[j][0] == key, "archive order")
        a = pooled[i] = _matrix(archive[j][1], frames)
        if pins is not None:
            require(joint.digest_key(pins[j]), "invalid output digest")
            mismatches += sha(a.tobytes()) != pins[j]
        if rebuilt is not None:
            require(len(rebuilt[j]) == 2 and rebuilt[j][0] == key, "reconstruction order")
            b = _matrix(rebuilt[j][1], frames)
            require(not np.shares_memory(archive[j][1], rebuilt[j][1]), "aliased reconstruction")
            diff = np.abs(a.astype(np.float64) - b)
            byte_changes += a.tobytes() != b.tobytes()
            numeric_changes += bool(diff.any())
            different += int(np.count_nonzero(diff))
            total += diff.size
            maximum = max(maximum, float(diff.max()))
            absolute += float(diff.sum())
    result = dict(n=n, pin_mismatches=mismatches if pins is not None else None,
                  compared=n if rebuilt is not None else 0)
    if rebuilt is not None:
        result.update(byte_changed=byte_changes, numeric_changed=numeric_changes, changed_values=different,
                      max_abs=maximum, mean_abs=absolute / total)
    return result, pooled


def _check_scores(rows, keys, is_online):
    require(type(rows) is list and len(rows) == len(keys), "score coverage")
    fields = {"key", "score", "eligible", "action", "candidate"}
    if is_online:
        fields.update(("guard_risk", "p_top1"))
    for key, row in zip(keys, rows, strict=True):
        require(set(row) == fields and row["key"] == key
                and joint.digest_key(key) and joint.digest_key(row["candidate"])
                and type(row["score"]) is float and 0 <= row["score"] <= 1
                and type(row["eligible"]) is bool and row["action"] in ("COMMIT", "OFFER", "ABSTAIN"),
                "invalid score record")
        if is_online:
            require(all(joint.replay.number(row[f]) and 0 <= row[f] <= 1
                    for f in ("guard_risk", "p_top1")), "invalid gate inputs")
        require((row["action"] == "COMMIT") == (row["eligible"] and row["score"] >= .87),
                "inconsistent frozen decision")


def _differences(before, after):
    deltas = [abs(a["score"] - b["score"]) for a, b in zip(before, after, strict=True)]
    return dict(n=len(before), numeric_changed=sum(x != 0 for x in deltas),
                score_bits=sum(a["score"].hex() != b["score"].hex()
                for a, b in zip(before, after)), max_abs=max(deltas),
                mean_abs=math.fsum(deltas) / len(deltas),
                threshold=sum((a["score"] >= .87) != (b["score"] >= .87) for a, b in zip(before, after)),
                commits=sum((a["action"] == "COMMIT") != (b["action"] == "COMMIT")
                            for a, b in zip(before, after)),
                **{f: sum(a[f] != b[f] for a, b in zip(before, after))
                   for f in ("eligible", "action", "candidate")})


def _chronological(roster, rows):
    return sorted(zip(roster, rows, strict=True),
                  key=lambda pair: tuple(pair[0][k] for k in ("session", "block", "trial")))


def _ordered(roster, rows):
    digest = hashlib.sha256()
    for i, (item, row) in enumerate(_chronological(roster, rows)):
        bit = int(row["action"] == "COMMIT")
        digest.update(f"{i} {item['key']} {row['score'].hex()} {bit}\n".encode("ascii"))
    return digest.hexdigest()


def _sentence_policy():
    cfg = _parse(joint.replay.GUARD.read_bytes())["config"]
    gate = online.CommitGate.from_dict(cfg["commit_gate"])
    policy = online.DecisionPolicy(online.PolicyConfig(**{**cfg["policy"], "commit_p": math.inf}))
    return gate, policy


def _online(projection, roster, scores):
    obj = _parse(projection)
    require(set(obj) == {"dataset", "config_id", "rows"} and obj["dataset"] == "t15"
            and obj["config_id"] == online.GUARD_ID and _dump(obj) == projection, "online projection")
    rows = obj["rows"]
    online.replay.validate(rows, .87)
    gate, policy = _sentence_policy()
    commits = wrong = 0
    for r, (item, native) in zip(rows, _chronological(roster, scores), strict=True):
        committed = native["action"] == "COMMIT"
        # The pinned sentence gate tests non-emptiness and risk. No words enter this check.
        top = "x" if r["top_words"] else ""
        risk = native["guard_risk"]
        require(native["eligible"] == (bool(top) and gate.violation(top, risk) is None), "gate")
        inputs = online.PolicyInputs((top,) if top else (), native["p_top1"], (), guard_risk=risk)
        fallback = policy.decide(inputs, final_attempt=True).action
        require(r["fallback_offer"] == (fallback == online.Action.OFFER), "fallback")
        require(r["item_sha256"] == item["key"] and r["neural_bins"] == item["bins"], "chronology or timing")
        require((type(r["score"]) is float and r["score"].hex() == native["score"].hex())
                if committed else r["score"] is None and native["action"] ==
                ("OFFER" if r["fallback_offer"] else "ABSTAIN"), "score mask or fallback")
        commits += committed
        wrong += committed and not r["exact"]
    return (commits, wrong) == (113, 10)


def _draw_digests(xs, roster):
    rng = np.random.default_rng(0)
    rng.permutation(722)
    indices = deepcopy(rng).integers(0, len(xs), size=300).tolist()
    draws = {"uniform": [], "shuffled": []}
    for kind, x in audit.controls(xs, rng):
        i = len(draws[kind])
        y = np.ascontiguousarray(x)
        origin = indices[i]
        h = hashlib.sha256(_dump([kind, i, roster[kind][i], origin, roster[CAL][origin],
                                  y.dtype.str, list(y.shape)]))
        h.update(y)
        draws[kind].append(h.hexdigest())
    return draws


def _sidecar(part):
    cfg = _parse((EXP / "2026-11-15-m4-13-long-train/config.json").read_bytes())
    details = (dict(device="cuda", which="dedicated_0", limit=None) if part == EVAL
               else dict(device="cpu", threads=4, limit=0, sessions=None))
    return dict(run="m4-13-long0", step=115000, checkpoint_sha256=joint.CHECKPOINT,
                model_config=dict(cfg["model"], n_sessions=45), lookahead_bins=[0],
                part=part, n_items=joint.SIZES[part], **details)


def _metadata(sidecars, parts):
    require(_dump(sidecars) == _dump({p: _sidecar(p) for p in parts}), "sidecar mismatch")


def diagnose(part, sidecar, roster=None, archive=None, rebuilt=None):
    """Untrusted diagnostic without a historical pin. JSON arguments are exact UTF-8 bytes."""
    result = dict(hold=True, authenticated=False, metadata_match=False)
    try:
        require(part in (CAL, EVAL), "unknown partition")
        _metadata({part: _parse(sidecar)}, [part])
        result["metadata_match"] = True
        if archive is None and roster is None and rebuilt is None:
            return result
        rows, sessions = _parse(roster), _sessions()
        _check_roster(part, rows, sessions, False)
        result["outputs"], _ = _matrices(part, rows, sessions, archive, rebuilt)
    except (LookupError, ValueError, TypeError, OverflowError, RecursionError, AttributeError, OSError):
        result["invalid"] = True
    return result


def _joint_actions(features, score, gate, policy):
    # commit_features leaves log_n_words missing for no candidate and writes
    # log1p(0) for an empty top choice. The gate needs only presence and risk.
    values = dict(zip(audit.FEATURES, features, strict=True))
    risk, prob, words = (values[k] for k in ("guard_risk", "p_top1", "log_n_words"))
    require(all(joint.replay.number(x) and 0 <= x <= 1 for x in (risk, prob)), "invalid gate inputs")
    if words is None:
        require(prob == 0, "missing candidate")
        texts = ()
    else:
        require(words == 0 or words >= math.log1p(1), "invalid word count")
        texts = ("x" if words else "",)
    inputs = online.PolicyInputs(texts, prob, (), guard_risk=risk)
    fallback = policy.decide(inputs, final_attempt=True).action.value
    eligible = bool(texts) and gate.violation(texts[0], risk) is None
    return ("COMMIT" if eligible else fallback, "COMMIT" if eligible and score >= .87 else fallback)


def _joint(source, projection, scores):
    fields = dict(references={"reference_logp_per_word"},
                  decisions={"candidate", "zero_cutoff_action", "native_score", "features"},
                  losses={"candidate", "truth", "logp_per_word", "sentence_deficit", "max_word_deficit"})
    require(set(source) == {"metadata", "roster", *fields}, "unexpected source fields")
    for name, extra in fields.items():
        require(all(set(r) == extra | {"partition", "position"} for r in source[name].values()),
                "unexpected record fields")
    # The registered assembler verifies the frozen head, positions, joins, fit-only
    # references and all native scores. No policy selection or replay.
    data = joint.assemble(source)
    require(projection == (json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n").encode(),
            "joint projection")
    gate, policy = _sentence_policy()
    for rows in scores.values():
        for r in rows:
            d = source["decisions"][r["key"]]
            zero, final = _joint_actions(d["features"], d["native_score"], gate, policy)
            require(r["candidate"] == d["candidate"] and d["zero_cutoff_action"] == zero
                    and r["eligible"] == (zero == "COMMIT") and r["action"] == final
                    and r["score"].hex() == float(d["native_score"]).hex(), "decision evidence")

    commits = {r["key"] for rows in scores.values() for r in rows if r["action"] == "COMMIT"}
    for role, expected in (("ltt", (61, 8)), ("eval", (113, 10)),
                           ("uniform", (0, 0)), ("shuffled", (0, 0))):
        chosen = [r for r in data["parts"][role] if r["key"] in commits]
        if (len(chosen), sum(r.get("wrong", False) for r in chosen)) != expected:
            return False
    return True


def _verify(report, study, witness, observed, projection, sources, archive, rebuilt):
    w, obs = _parse(witness), _parse(observed)
    require(type(projection) is bytes and set(obs) == {"roster", "scores", "sidecars"}, "observations")
    is_online = study == ONLINE
    basis = w["metadata"]["basis"]
    require(_dump(w["metadata"]) == _dump(_recipe(study, basis)), "recipe mismatch")
    specific = {"ordered_scores_sha256"} if is_online else {"controls", "sources_sha256"}
    require(set(w) == {"metadata", "roster", "outputs", "scores", "projection_sha256", "paired"} | specific
            and w["paired"] is (rebuilt is not None), "witness fields or comparison mode")
    require(joint.digest_key(w["projection_sha256"]) and (sources is None) == is_online, "study inputs")
    parts = [EVAL] if is_online else [CAL, EVAL]
    sessions = _sessions()
    roster = w["roster"]
    require(set(roster) == set(parts) and _dump(roster) == _dump(obs["roster"]), "roster mismatch")
    keys = {}
    for p in parts:
        _check_roster(p, roster[p], sessions, is_online)
        keys[p] = [r["key"] for r in roster[p]]
    outputs = report["outputs"] = {}
    _metadata(obs["sidecars"], parts)
    if basis == SCORES:
        require(archive is rebuilt is None and w["outputs"] == {}, "unexpected outputs")
    else:
        require(set(archive) == set(w["outputs"]) == set(parts) and
                (rebuilt is not None or basis != REBUILD), "output coverage")
        if rebuilt is not None:
            require(set(rebuilt) == set(parts), "reconstruction coverage")
        for p in parts:
            other = None if rebuilt is None else rebuilt[p]
            require(type(w["outputs"][p]) is list and (rebuilt is None or other is not None),
                    "missing ordered evidence")
            outputs[p], pooled = _matrices(p, roster[p], sessions, archive[p], other, w["outputs"][p])
            if p == CAL:
                calibration = pooled

    if not is_online:
        source = _parse(sources)
        require(joint.digest_key(w["sources_sha256"]), "source digest")
        report["sources_match"] = sha(sources) == w["sources_sha256"]
        for p in parts:
            require(source["roster"][p] == keys[p], "source join")
        fit = set(np.random.default_rng(0).permutation(722)[:180])
        keys[CAL] = [k for i, k in enumerate(keys[CAL]) if i not in fit]
        for p in ("uniform", "shuffled"):
            keys[p] = source["roster"][p]
            require(len(keys[p]) == 300 and len(w["controls"][p]) == 300
                    and all(joint.digest_key(x) for x in w["controls"][p]), "draw coverage")
        report["draws_match"] = _draw_digests(calibration, source["roster"]) == w["controls"]

    scores = obs["scores"]
    require(set(w["scores"]) == set(scores) == set(keys), "score partitions")
    changes = report["changes"] = {}
    for p, order in keys.items():
        for table in (w["scores"], scores):
            _check_scores(table[p], order, is_online)
        changes[p] = _differences(w["scores"][p], scores[p])
    if is_online:
        ordered = w["ordered_scores_sha256"]
        require(ordered == _ordered(roster[EVAL], w["scores"][EVAL]), "ordered witness")
        report["ordered_scores_match"] = ordered == _ordered(roster[EVAL], scores[EVAL])
        controls = _online(projection, roster[EVAL], scores[EVAL])
    else:
        controls = _joint(source, projection, scores)
    report["historical_counts_match"] = controls
    report["projection_match"] = sha(projection) == w["projection_sha256"]
    report["scores_match"] = _dump(scores) == _dump(w["scores"])
    report["witness_pinned"] = (study, basis, sha(witness)) in WITNESS_PINS
    review = (study, sha(witness), sha(observed), sha(projection), None if is_online else sha(sources))
    report["review_pinned"] = review in REVIEW_PINS
    report["consistent"] = (controls and report["projection_match"] and report["scores_match"]
                            and (report["ordered_scores_match"] if is_online else
                                 report["sources_match"] and report["draws_match"])
                            and all(r["pin_mismatches"] == 0 and r.get("byte_changed", 0) == 0
                                    for r in outputs.values()))
    report["evidence_complete"] = report["consistent"] and report["witness_pinned"] and report["review_pinned"]


def verify(study, witness, observed, projection, *, sources=None, archive=None, rebuilt=None):
    """Check private evidence in memory. Return aggregates only, never an admission."""
    report = dict(hold=True, evidence_complete=False, consistent=False, invalid=False)
    try:
        _verify(report, study, witness, observed, projection, sources, archive, rebuilt)
    except (LookupError, ValueError, TypeError, OverflowError, RecursionError, AttributeError, OSError):
        report["invalid"] = True
    return report
