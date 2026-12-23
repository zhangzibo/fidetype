"""Generated inputs only. No historical matrices, labels, trial records or admissions."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence as e


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


@pytest.fixture(autouse=True)
def sessions(monkeypatch):
    def counts(total, i):
        return total // 41 + int(i < total % 41) if i < 41 else 0

    rows = [dict(session=f"generated-{i:02d}", n_val_eval=counts(704, i),
                 n_val_eval_oov=int(i < 3), n_val_select=counts(722, i),
                 n_val_select_oov=0) for i in range(45)]
    monkeypatch.setattr(e, "_sessions", lambda: rows)
    return rows


def roster(part, chronological):
    rows = []
    for s, session in enumerate(e._sessions()):
        for i in range(session["n_" + part]):
            if i == 2 and session["n_" + part + "_oov"]:
                continue
            key = digest(f"generated/{part}/{len(rows)}")
            row = dict(session=s, index=i, bins=14 + (i * 3 + s) % 8, key=key)
            if chronological:
                row.update(block=3 - i % 4, trial=25 - i,
                           key=digest(f"b2t25/t15-m4-13/generated-{s:02d}/{3-i%4}/{25-i}"))
            rows.append(row)
    return rows


def outputs(part, rows):
    batches = []
    for i, r in enumerate(rows):
        key = digest(f"generated-{r['session']:02d}|{part}|{r['index']}|L0")
        x = np.full((1 + (r["bins"] - 14) // 4, 41), -np.log(41.), dtype="<f4")
        x[0, 0] = -float(i) / 1000.
        x[0, 1:] = -100 if i == 0 else np.log((1 - np.exp(-i / 1000.)) / 40)
        batches.append((key, x))
    ix = sorted(range(len(rows)), key=lambda i: rows[i]["bins"])
    if part == e.CAL:
        ix.sort(key=lambda i: rows[i]["session"])
    return [batches[i] for i in ix], [x for _, x in batches]


def case(study, basis, rosters, scores, projection, source=None):
    archive, pins = {}, {}
    meta = {p: e._sidecar(p) for p in rosters}
    w = dict(metadata=e._recipe(study, basis), roster=rosters, scores=scores,
             outputs=pins, projection_sha256=e.sha(projection), paired=basis == e.REBUILD)
    if basis != e.SCORES:
        for part, rows in rosters.items():
            archive[part], pooled = outputs(part, rows)
            pins[part] = [e.sha(x.tobytes()) for _, x in archive[part]]
            if part == e.CAL:
                w["controls"] = e._draw_digests(pooled, source["roster"])
    if study == e.ONLINE:
        order = sorted(zip(rosters[e.EVAL], scores[e.EVAL]),
                       key=lambda pair: tuple(pair[0][k] for k in ("session", "block", "trial")))
        w["ordered_scores_sha256"] = digest("".join(
            f"{i} {r['key']} {r['score'].hex()} {int(r['action'] == 'COMMIT')}\n"
            for i, (_, r) in enumerate(order)))
    else:
        w["sources_sha256"] = e.sha(dump(source))
    return dict(study=study, witness=dump(w), observed=dump(dict(roster=rosters, scores=scores, sidecars=meta)),
                projection=projection, sources=dump(source) if source else None, archive=archive or None,
                rebuilt=deepcopy(archive) if basis == e.REBUILD else None)


def online(basis=e.SCORES):
    rows = roster(e.EVAL, True)
    scores, project = [], []
    for i, r in enumerate(rows):
        score = .87 if i < 113 or i == 300 else .6
        scores.append(dict(key=r["key"], candidate=digest(str(i)), eligible=i != 300,
                           guard_risk=float(i == 300), p_top1=.5, score=score,
                           action="COMMIT" if i < 113 else "OFFER"))
        project.append(dict(item_sha256=r["key"], neural_bins=r["bins"], score=score if i < 113 else None,
                            fallback_offer=True, exact=i >= 10, top_words=2, truth_words=2, truth_chars=8))
    order = sorted(range(701), key=lambda i: tuple(rows[i][k] for k in ("session", "block", "trial")))
    projection = dict(dataset="t15", config_id=e.online.GUARD_ID,
                      rows=[dict(project[i], ordinal=j) for j, i in enumerate(order)])
    return case(e.ONLINE, basis, {e.EVAL: rows}, {e.EVAL: scores}, dump(projection))


@pytest.fixture(scope="module")
def generated():
    return e._load("learned-score-joint-replay", "test_prepare_t15").source.__wrapped__()


@pytest.fixture
def joint(generated):
    source = deepcopy(generated)
    head = e.joint.replay.frozen_head()
    scores = {p: [] for p in e.joint.SIZES}
    cert = np.random.default_rng(0).permutation(722).tolist()[451:]
    for key, d in source["decisions"].items():
        part, i = d["partition"], d["position"]
        rank = cert.index(i) if part == e.CAL and i in cert else 999
        commit = rank < 61 or (part == e.EVAL and i < 113)
        wrong = rank < 8 or (part == e.EVAL and i < 10)
        if key in source["losses"]:
            source["losses"][key]["truth"] = digest(key) if wrong else d["candidate"]
        action = "COMMIT" if commit else "OFFER"
        risk = math.nextafter(1., 0.) if commit else 1.
        features = [.9, math.log(9), .8, .2, .9, .99, .98, risk, math.log1p(1), -.1, -3., .1, 3.]
        score = float(head.score(features))
        assert score > .87
        d.update(native_score=score, features=features, zero_cutoff_action=action)
        scores[part].append(dict(key=key, candidate=d["candidate"], score=score, eligible=commit, action=action))
    projection = (json.dumps(e.joint.assemble(source), separators=(",", ":")) + "\n").encode()
    return case(e.JOINT, e.OUTPUTS, {p: roster(p, False) for p in (e.CAL, e.EVAL)},
                scores, projection, source)


def authority(monkeypatch, c, *, witness=True, review=True):
    # Simulate two independent fixed commitments before any mutations.
    study = c["study"]
    basis = json.loads(c["witness"])["metadata"]["basis"]
    w = e.sha(c["witness"])
    if witness:
        monkeypatch.setattr(e, "WITNESS_PINS", frozenset([(study, basis, w)]))
    if review:
        parts = (study, w, e.sha(c["observed"]), e.sha(c["projection"]),
                 e.sha(c["sources"]) if c["sources"] else None)
        monkeypatch.setattr(e, "REVIEW_PINS", frozenset([parts]))


@pytest.mark.parametrize("basis", [e.SCORES, e.OUTPUTS, e.REBUILD])
def test_online_trust_and_hold(monkeypatch, basis):
    c = online(basis)
    report = e.verify(**c)
    assert report["consistent"] and report["hold"] and not report["evidence_complete"]
    authority(monkeypatch, c, review=False)
    assert not e.verify(**c)["evidence_complete"]
    authority(monkeypatch, c)
    report = e.verify(**c)
    assert report["evidence_complete"] and report["hold"]
    assert report["ordered_scores_match"] and report["changes"][e.EVAL]["n"] == 701


def test_joint_trust_and_hold(monkeypatch, joint):
    authority(monkeypatch, joint, witness=False)
    report = e.verify(**joint)
    assert report["consistent"] and not report["evidence_complete"]
    authority(monkeypatch, joint)
    report = e.verify(**joint)
    assert report["evidence_complete"] and report["hold"]
    assert report["draws_match"] and report["sources_match"]
    assert [report["changes"][k]["n"] for k in e.joint.SIZES] == [542, 701, 300, 300]


@pytest.mark.parametrize("change", ["risk limit", "missing risk", "negative risk", "empty", "no candidate",
                                    "false veto", "ASK", "low ASK", "low ABSTAIN", "low OFFER", "absent"])
def test_joint_recheck_actions_even_with_matching_attestations(monkeypatch, joint, change):
    source = json.loads(joint["sources"])
    part = "uniform" if change in ("ASK", "false veto", "absent") else e.EVAL
    index = 200 if change.startswith("low ") else 0
    key = source["roster"][part][index]
    d = source["decisions"][key]
    features = d["features"]
    action = d["zero_cutoff_action"]
    risk, words = (e.audit.FEATURES.index(name) for name in ("guard_risk", "log_n_words"))
    if change in ("risk limit", "missing risk", "negative risk", "false veto"):
        features[risk] = {"risk limit": 1., "missing risk": None, "negative risk": -.1, "false veto": .5}[change]
    elif change == "empty":
        features[words] = 0.
    elif change == "no candidate":
        features[words] = None
    elif change == "ASK":
        d["zero_cutoff_action"] = action = "ASK"
    elif change == "absent":
        features[:] = [0., -30., None, None, None, None, None, 1., None, None, None, None, None]
        d["zero_cutoff_action"] = action = "ABSTAIN"
    else:
        features[:8] = [.1, -math.log(9), .01, .9, .05, .3, .2, .1]
        features[9:11] = [-1., -12.]
        d["zero_cutoff_action"] = "COMMIT"
        action = change.split()[1]
    score = d["native_score"] = float(e.joint.replay.frozen_head().score(features))
    if change != "absent":
        assert (score < .87) == change.startswith("low ")
    joint["sources"] = dump(source)
    joint["projection"] = (json.dumps(e.joint.assemble(source), separators=(",", ":")) + "\n").encode()
    for name in ("witness", "observed"):
        obj = json.loads(joint[name])
        obj["scores"][part][index].update(score=score, action=action, eligible=d["zero_cutoff_action"] == "COMMIT")
        if name == "witness":
            obj.update(sources_sha256=e.sha(joint["sources"]), projection_sha256=e.sha(joint["projection"]))
        joint[name] = dump(obj)
    authority(monkeypatch, joint)
    result = e.verify(**joint)
    assert result["hold"]
    if change in ("low OFFER", "absent"):
        assert result["consistent"] and result["evidence_complete"]
    else:
        assert result["invalid"] and not result["consistent"] and not result["evidence_complete"]


def test_control_identity_and_rng(joint):
    source = json.loads(joint["sources"])
    witness = json.loads(joint["witness"])
    rng = np.random.default_rng(0)
    rng.permutation(722)
    origin = int(rng.integers(0, 722, size=300)[0])
    bins = witness["roster"][e.CAL][origin]["bins"]
    shape = [1 + (bins - 14) // 4, 41]
    x = -np.log(41.) + .05 * rng.standard_normal(shape)
    identity = ["uniform", 0, source["roster"]["uniform"][0], origin,
                source["roster"][e.CAL][origin], "<f8", shape]
    assert witness["controls"]["uniform"][0] == e.sha(dump(identity) + x.tobytes())


def test_optional_pair_cannot_be_silently_dropped(monkeypatch):
    c = online(e.OUTPUTS)
    w = dict(json.loads(c["witness"]), paired=True)
    c.update(witness=dump(w), rebuilt=deepcopy(c["archive"]))
    authority(monkeypatch, c)
    assert e.verify(**c)["evidence_complete"]
    c["rebuilt"] = None
    assert e.verify(**c)["invalid"]


def test_attested_projection_checks_noncommit_counts(monkeypatch):
    c = online()
    authority(monkeypatch, c)
    projection = json.loads(c["projection"])
    projection["rows"][-1]["truth_chars"] += 1
    c["projection"] = dump(projection)
    r = e.verify(**c)
    assert r["ordered_scores_match"] and r["historical_counts_match"]
    assert not r["projection_match"] and not r["review_pinned"] and not r["evidence_complete"]


def test_matrix_exact_vs_numeric(monkeypatch):
    c = online(e.REBUILD)
    authority(monkeypatch, c)
    a, b = c["archive"][e.EVAL], c["rebuilt"][e.EVAL]
    assert np.signbit(a[0][1][0, 0])
    b[0][1][0, 0] = 0.
    report = e.verify(**c)
    r = report["outputs"][e.EVAL]
    assert r["byte_changed"] == 1 and r["numeric_changed"] == r["max_abs"] == 0
    assert not report["evidence_complete"] and report["scores_match"]
    x = b[1][1]
    x[0, 1] = np.nextafter(x[0, 1], np.float32(0))
    delta = float(x[0, 1] - a[1][1][0, 1])
    report = e.verify(**c)
    r = report["outputs"][e.EVAL]
    assert r["byte_changed"] == 2 and r["numeric_changed"] == r["changed_values"] == 1
    assert r["max_abs"] == delta and r["mean_abs"] == delta / sum(x.size for _, x in a)
    assert not report["evidence_complete"]
    a[1][1][:] = x
    b[0][1][:] = a[0][1]
    report = e.verify(**c)
    r = report["outputs"][e.EVAL]
    assert r["pin_mismatches"] == 1 and r["byte_changed"] == 0 and not report["evidence_complete"]


@pytest.mark.parametrize("change", ["dtype", "shape", "nan", "key", "boundary tie", "missing",
                                   "alias", "skipped", "unlisted partition", "no pins"])
def test_matrix_fail_closed(change):
    c = online(e.REBUILD)
    part = c["rebuilt"][e.EVAL]
    key, x = part[15]
    if change == "dtype":
        part[15] = key, x.astype(float)
    elif change == "shape":
        part[15] = key, np.vstack((x, x))
    elif change == "nan":
        x[0, 0] = np.nan
    elif change == "key":
        part[15] = part[14]
    elif change == "boundary tie":
        part[15], part[16] = part[16], part[15]
    elif change == "missing":
        part.pop()
    elif change == "alias":
        c["rebuilt"] = c["archive"]
    elif change == "skipped":
        c["rebuilt"] = None
    elif change == "unlisted partition":
        c["rebuilt"][e.CAL] = []
    else:
        w = json.loads(c["witness"])
        w["outputs"][e.EVAL] = None
        c["witness"] = dump(w)
    assert e.verify(**c)["invalid"]


def test_diagnostic_no_authentication():
    p = e.CAL
    sidecar = e._sidecar(p)
    assert e.diagnose(p, dump(sidecar)) == dict(metadata_match=True, hold=True, authenticated=False)
    rows = roster(p, False)
    pairs, _ = outputs(p, rows)
    result = e.diagnose(p, dump(sidecar), dump(rows), pairs, deepcopy(pairs))
    assert result["outputs"]["byte_changed"] == 0 and result["outputs"]["pin_mismatches"] is None
    assert result["hold"] and not result["authenticated"]
    pairs.sort(key=lambda pair: len(pair[1]))
    assert e.diagnose(p, dump(sidecar), dump(rows), pairs)["invalid"]
    for field, bad in (("threads", 1), ("device", "cuda"), ("limit", False),
                       ("step", 1000), ("checkpoint_sha256", digest("other"))):
        assert not e.diagnose(p, dump(dict(sidecar, **{field: bad})))["metadata_match"]


def test_masked_score_and_crossings(monkeypatch):
    c = online()
    authority(monkeypatch, c)
    data = json.loads(c["observed"])
    rows = data["scores"][e.EVAL]
    rows[200]["score"] = float(np.nextafter(.6, 1.))
    c["observed"] = dump(data)
    r = e.verify(**c)
    d = r["changes"][e.EVAL]
    assert d["score_bits"] == d["numeric_changed"] == 1 and d["action"] == 0
    assert r["projection_match"] and r["historical_counts_match"] and not r["ordered_scores_match"]
    assert not r["review_pinned"] and not r["evidence_complete"]
    # Cancel a lost commit with a gain. Keep counts and the gate consistent.
    rows[0].update(score=.86, action="OFFER")
    rows[300].update(eligible=True, guard_risk=.1, action="COMMIT", candidate=digest("changed"))
    rows[299].update(score=.9, eligible=False, guard_risk=1.)
    c["observed"] = dump(data)
    projection = json.loads(c["projection"])
    for row in projection["rows"]:
        if row["item_sha256"] == rows[0]["key"]:
            row["score"] = None
        if row["item_sha256"] == rows[300]["key"]:
            row.update(score=.87, exact=False)
    c["projection"] = dump(projection)
    r = e.verify(**c)
    d = r["changes"][e.EVAL]
    assert r["historical_counts_match"] and not r["consistent"]
    assert d["eligible"] == d["action"] == d["commits"] == d["threshold"] == 2
    assert d["candidate"] == 1 and d["score_bits"] == 3


def test_two_matching_writable_records_and_forged_pin(monkeypatch):
    c = online()
    authority(monkeypatch, c)
    for name in ("observed", "witness"):
        data = json.loads(c[name])
        data["scores"][e.EVAL][350]["candidate"] = digest("common edit")
        c[name] = dump(data)
    report = e.verify(**c)
    assert report["consistent"] and not report["witness_pinned"] and not report["review_pinned"]
    assert not report["evidence_complete"]
    forged = dict(json.loads(c["witness"]), approved=True, witness_sha256=e.sha(c["witness"]))
    c["witness"] = dump(forged)
    assert e.verify(**c)["invalid"]


@pytest.mark.parametrize("change", ["fallback", "gate", "duration", "ordinal", "wrong protocol",
                                   "duplicate", "nan", "bool", "score mask", "oov", "extra", "joint"])
def test_bad_input_no_detail(change):
    c = online()
    projection = json.loads(c["projection"])
    row = projection["rows"][0]
    obs = json.loads(c["observed"])
    w = json.loads(c["witness"])
    if change == "fallback":
        row["fallback_offer"] = False
    elif change == "gate":
        obs["scores"][e.EVAL][300]["guard_risk"] = 0.
    elif change == "duration":
        row["neural_bins"] += 1
    elif change == "ordinal":
        row["ordinal"] = 1
    elif change == "wrong protocol":
        w["metadata"]["protocol"] = e.joint.REGISTRATION
    elif change == "bool":
        obs["scores"][e.EVAL][300]["eligible"] = 0
    elif change == "score mask":
        projection["rows"][-1]["score"] = .9
    elif change == "oov":
        for obj in (w, obs):
            obj["roster"][e.EVAL][2]["index"] = 20
    elif change == "extra":
        obs["private-marker"] = 42
    elif change == "joint":
        c["study"] = e.JOINT
    c.update(projection=dump(projection), observed=dump(obs), witness=dump(w))
    if change == "duplicate":
        c["observed"] = b'{"scores":{},' + c["observed"][1:]
    if change == "nan":
        c["observed"] = c["observed"].replace(b'0.87', b'NaN', 1)
    report = e.verify(**c)
    public = json.dumps(report, allow_nan=False)
    assert report["invalid"] and not report["evidence_complete"]
    assert "private-marker" not in public and row["item_sha256"] not in public


@pytest.mark.parametrize("change", ["fit", "feature", "native", "action", "loss", "extra", "cal order",
                                   "score only", "draw", "candidate", "projection", "source bytes", "null"])
def test_joint_rejects_bad_sources(monkeypatch, joint, change):
    authority(monkeypatch, joint)
    source = json.loads(joint["sources"])
    key = source["roster"][e.EVAL][0]
    w = json.loads(joint["witness"])
    if change == "fit":
        source["references"].pop(next(iter(source["references"])))
    elif change == "feature":
        source["metadata"]["features"].reverse()
    elif change == "native":
        source["decisions"][key]["native_score"] -= .01
    elif change == "action":
        source["decisions"][key]["zero_cutoff_action"] = "OFFER"
    elif change == "loss":
        source["losses"][key]["truth"] = source["decisions"][key]["candidate"]
    elif change == "extra":
        source["decisions"][key]["extra"] = None
    elif change == "candidate":
        source["losses"][key]["candidate"] = digest("wrong")
    elif change == "cal order":
        source["roster"][e.CAL].reverse()
    elif change == "score only":
        w["metadata"]["basis"] = e.SCORES
    elif change == "null":
        source["roster"]["uniform"][0] = source["roster"]["shuffled"][0]
    elif change == "projection":
        joint["projection"] += b" "
    elif change == "draw":
        w["controls"]["shuffled"].reverse()
    joint.update(witness=dump(w), sources=dump(source) + (b" " if change == "source bytes" else b""))
    report = e.verify(**joint)
    assert not report["evidence_complete"] and report["hold"]
    if change == "draw":
        assert not report["draws_match"] and not report["consistent"]
    elif change == "source bytes":
        assert not report["sources_match"] and not report["consistent"]
    else:
        assert report["invalid"]
