"""Synthetic only. Real SDK frame path with a generated frozen policy and word readout."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
import traceback

import numpy as np
import pytest
from fidetype.adapters import b2t25
from fidetype.adapters.ctc_logits import CTCVocab
from fidetype.trust import dropin

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_coverage import migrate as m, replay as r  # noqa: E402
from tools.t15_coverage.test_migrate import EXPECTED_WARNING, bundle, evidence  # noqa: E402,F401


def guard(decoder, decode, **policy):
    name = "p6-02b-t15-" + decoder
    config = dropin.FrozenTrustConfig(
        name=name, policy={"offer_max_k": 2, "commit_p": .8, **policy},
        risk_control=dict(alpha=.05, delta=.1, method="ltt"),
    ).with_commit_gate(**dropin.COMMIT_GATE)
    codec = dropin._Codec("logits", dict(name=name, version="0", modality="intracortical"),
                           CTCVocab(b2t25.SYMBOL_VOCAB, 0), .08, "log_probs")
    controls = tuple(dropin.ControlResult(kind, "generated", 300, 0, 15)
                     for kind in ("uniform", "shuffled"))
    sheet = dropin.GuaranteeSheet(
        config_id=config.config_id, input_kind="logits", decoder=dropin._decoder_name(decode),
        alpha=.05, delta=.1, method="generated", n_items=100, n_fit=25, n_policy=37, n_ltt=38,
        n_ltt_min=10, lambda_hat=.8, feasible=True, commit_threshold=policy.get("commit_p", .8),
        commit_gate=config.commit_gate, ltt_commits=1, ltt_wrong_commits=0, controls=controls,
        null_max_commit_rate=.05, seed=0, created_utc="generated")
    return dropin.TrustGuard(config, codec, sheet, decode)


WORDS = ("alpha", "beta", "gamma", "delta")


def decode(x):
    assert type(x) is np.ndarray and x.shape[1] == 41
    return [dict(text=t, score=-i*.5) for i, t in enumerate(WORDS)]


def matrices(refs, seed):
    rng = np.random.default_rng(seed)
    for ref in refs:
        z = rng.normal(size=((ref.bins-14)//4+1, 41))
        lp = (z - np.log(np.exp(z).sum(axis=1, keepdims=True))).astype("<f4")
        lp.flags.writeable = False
        yield ref.key, lp


@pytest.fixture
def inputs(bundle):
    units, refs, _ = bundle
    sources = {}
    for i, (d, (run, checkpoint)) in enumerate(m.MODELS.items()):
        policy = {"abstain_risk": 0.} if i else {"commit_p": 1.}
        sources[d] = r.Source(run, checkpoint, guard(d, decode, **policy), tuple(matrices(refs, i)))
    return units, refs, sources


def pins(refs, sources):
    truth = m.truth_digest(refs)
    return dict(expected_truth_sha256=truth,
                expected_source_sha256={d: r.source_digest(d, s, truth) for d, s in sources.items()})


def expected_manifest(source, refs, truth_pin, action):
    # Independent expectations for the fixed generated hypotheses, before replay.
    rows = []
    texts = WORDS[:2] if action == "offer" else WORDS[:3]
    for ref in refs:
        h = m.v._hash(ref.key.removesuffix("|L0"))
        row = m.sc.unit_row(h, texts, [.455054] + [None]*(len(texts)-1),
                            action=action, score_semantics="calibrated_prob", offer_k=3)
        for kind in ("real", "shuffled", "zeros"):
            rows.append(m.Record(ref.key, m.v.hb._text_hash(ref.text), ((ref.bins-14)//4+1, 41),
                                 source.run, kind, row))
    body = json.dumps(source.guard.to_dict(), sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    return m.Manifest(truth_pin, source.checkpoint_sha256, sha256(body.encode()).hexdigest(), tuple(rows))


def test_six_complete_maps_and_input_parity(inputs, monkeypatch):
    units, refs, sources = inputs
    approved = pins(refs, sources)
    truth_pin = approved["expected_truth_sha256"]
    expected = {d: expected_manifest(s, refs, truth_pin, act)
                for (d, s), act in zip(sources.items(), ("offer", "abstain"), strict=True)}
    output_pins = {d: m.manifest_digest(d, x) for d, x in expected.items()}
    original = dropin.TrustGuard._decide_quiet
    calls = []

    def checked(self, x):
        index, k = divmod(len(calls), 3)
        model, trial = divmod(index, len(refs))
        source = sources[tuple(m.MODELS)[model]]
        assert self is not source.guard
        key, raw = source.matrices[trial]
        h = m.v._hash(key.split("|L")[0])
        order = np.random.default_rng(int(sha256(h.encode()).hexdigest()[:8], 16)).permutation(len(raw))
        wanted = (raw, raw[order], np.full_like(raw, math.log(1.0 / 41)))[k]
        assert not np.shares_memory(x, raw) and np.array_equal(x, wanted)
        calls.append(k)
        return original(self, x)

    monkeypatch.setattr(dropin.TrustGuard, "_decide_quiet", checked)
    reordered = {d: replace(s, matrices=s.matrices[::-1]) for d, s in reversed(sources.items())}
    actual = r.replay(units, refs[1:] + refs[:1], reordered, **approved)
    assert len(calls) == 4206 and actual == expected
    assert approved == pins(refs, sources)
    assert all(not s.guard.audit_log and s.guard._last_nb is None for s in sources.values())
    with pytest.warns(m.RepeatedPromptWarning) as notices:
        truth, outputs = m.migrate(units, refs[::-1], actual, expected_truth_sha256=truth_pin,
                                   expected_manifest_sha256=output_pins)
    assert [(w.category, str(w.message)) for w in notices] == [(m.RepeatedPromptWarning, EXPECTED_WARNING)]
    assert len(truth) == 701 and len(outputs) == 2
    for ref, (h, row) in zip(refs, truth.items(), strict=True):
        assert row["neural_s"] == ref.bins*.02 and row["id"] == ref.key.removesuffix("|L0")
        for d in outputs:
            assert set(outputs[d]) == {"real", "shuffled", "zeros"}
            for stream in outputs[d].values():
                assert stream[h].trial_id == h and stream[h].score == .455054
                assert stream[h].texts == list(WORDS[:2 if d == "m4-12" else 3])


@pytest.mark.parametrize("policy,action", [({"commit_p": 0.}, "commit"), ({}, "offer"),
                                           ({"abstain_risk": 0.}, "abstain")])
def test_sdk_decision_and_guard_row(policy, action):
    g = guard("m4-12", decode, **policy)
    x = np.full((10, 41), -math.log(41), np.float32)
    decision = g.decide(x)
    texts = {"commit": [decision.text], "offer": list(decision.choices),
             "abstain": [c.text for c in g._last_nb.candidates[:3]]}[action]
    expected = m.sc.unit_row("a"*16, texts, [decision.p_top1]+[None]*(len(texts)-1),
                             action=action, score_semantics="calibrated_prob", offer_k=3)
    assert r._row(g, "a"*16, x) == expected
    assert len(g.audit_log) == 1


@pytest.mark.parametrize("issue", [
    "missing_model", "order", "truth", "bins", "run", "checkpoint", "guard", "source_pin",
    "matrix", "swap", "missing", "duplicate", "partition", "lookahead", "frames", "vocab",
    "dtype", "nan", "scale", "mask", "guard_swap", "period", "failed_controls", "threshold", "size", "missing_guard",
    "too_many_actions", "negative_offers", "fractional_commits",
])
def test_reject_before_either_decode(inputs, issue, monkeypatch):
    units, refs, sources = inputs
    approved = pins(refs, sources)
    source = sources["m4-13"]
    (key, x), *rest = source.matrices
    if issue == "missing_model":
        del sources["m4-12"]
    elif issue == "order":
        units = (units[1], units[0], *units[2:])
    elif issue == "truth":
        refs = (replace(refs[0], text="private-marker"), *refs[1:])
    elif issue == "bins":
        refs = (replace(refs[0], bins=refs[0].bins+1), *refs[1:])
    elif issue == "run":
        source = replace(source, run="m4-12-fixed0")
    elif issue == "checkpoint":
        source = replace(source, checkpoint_sha256="0"*64)
    elif issue == "guard":
        source.guard.config.policy["commit_p"] = .3
    elif issue == "source_pin":
        approved["expected_source_sha256"]["m4-13"] = "0"*64
    elif issue == "matrix":
        x = x[::-1]
    elif issue == "swap":
        rest[0], x = (rest[0][0], x), rest[0][1]
    elif issue == "missing":
        rest.pop()
    elif issue == "duplicate":
        rest[-1] = (key, x)
    elif issue == "partition":
        key = key.replace("val_eval", "val_select")
    elif issue == "lookahead":
        key = key[:-1]+"1"
    elif issue == "frames":
        x = x[:-1]
    elif issue == "vocab":
        x = x[:, :-1]
    elif issue == "dtype":
        x = x.astype(float)
    elif issue == "nan":
        x = np.full_like(x, np.nan)
    elif issue == "scale":
        x = np.zeros_like(x)
    elif issue == "mask":
        x = np.ma.array(x, mask=True)
    elif issue == "guard_swap":
        source = replace(source, guard=sources["m4-12"].guard)
    elif issue == "period":
        source.guard._codec.frame_period = .02
    elif issue == "threshold":
        source.guard.sheet = replace(source.guard.sheet, commit_threshold=.1)
    elif issue == "size":
        source.guard.sheet = replace(source.guard.sheet, n_ltt=0)
    elif issue == "missing_guard":
        source.guard.sheet = None
    elif issue == "fractional_commits":
        source.guard.sheet = replace(source.guard.sheet, ltt_commits=.5)
    elif issue in ("too_many_actions", "negative_offers"):
        c, other = source.guard.sheet.controls
        c = replace(c, n_commit=1, n_offer=300 if issue == "too_many_actions" else -1)
        source.guard.sheet = replace(source.guard.sheet, controls=(c, other))
    elif issue == "failed_controls":
        c, other = source.guard.sheet.controls
        source.guard.sheet = replace(source.guard.sheet, controls=(replace(c, n_commit=16), other))
    sources["m4-13"] = replace(source, matrices=((key, x), *rest))
    if issue not in {"truth", "bins", "matrix", "swap", "source_pin"}:
        approved = pins(refs, sources)
    monkeypatch.setattr(dropin.TrustGuard, "_decide_quiet", lambda *a: pytest.fail("early guard access"))
    with pytest.raises(ValueError) as exc:
        r.replay(units, refs, sources, **approved)
    assert exc.value.__context__ is None and exc.value.__cause__ is None


def test_no_private_callback_trace(inputs):
    units, refs, sources = inputs

    calls = []
    def fail(x):
        calls.append(x.shape)
        raise RuntimeError("private-marker")

    sources["m4-12"] = replace(sources["m4-12"], guard=guard("m4-12", fail))
    with pytest.raises(ValueError) as exc:
        r.replay(units, refs, sources, **pins(refs, sources))
    assert exc.value.__context__ is None and exc.value.__cause__ is None
    assert len(calls) == 1
    assert "private-marker" not in "".join(traceback.format_exception(exc.value))


def test_v03_abstention_preserves_same_decode_instead_of_historical_empty_fallback():
    calls = []

    def readout(x):
        calls.append(1)
        return decode(x)

    g = guard("m4-12", readout, abstain_risk=0.)
    x = np.full((10, 41), -math.log(41), np.float32)
    # Historical P6-02 decide + guard_row, also used by P6-02b.
    events, _ = g._codec.events(x)
    decision = g._result(*g._final_gated(events))
    hypotheses = [e for e in events if e.get("type") == "hypothesis"]
    nb = [c["text"] for c in hypotheses[-1]["nbest"]] if hypotheses else []
    assert decision.action == "withhold" and not hypotheses
    assert (nb[:3] or [""]) == [""]
    row = r._row(g, "a"*16, x)
    assert len(calls) == 2  # One historical decision, one proposed decision.
    assert row["action"] == "abstain"
    assert [c["text"] for c in row["nbest"]] == list(WORDS[:3])


@pytest.mark.parametrize("change", [
    dict(n_items=100.), dict(n_items=99), dict(n_fit=25.), dict(n_policy=37.),
    dict(n_ltt=38.), dict(n_ltt_min=10.), dict(n_ltt_min=-1),
    dict(ltt_commits=True), dict(ltt_wrong_commits=False), dict(ltt_wrong_commits=2),
    dict(ltt_gate_blocked=.5), dict(ltt_gate_blocked=-1), dict(ltt_gate_blocked=38),
])
def test_invalid_sheet_counts(change):
    g = guard("m4-12", decode)
    g.sheet = replace(g.sheet, **change)
    with pytest.raises(ValueError):
        r._private_guard(r._guard_bytes(g), "m4-12", decode)


@pytest.mark.parametrize("change", [
    dict(n=300.), dict(allowed=15.), dict(n_commit=False), dict(n_offer=True), dict(n_offer=1.5),
])
def test_noninteger_control_counts(change):
    g = guard("m4-12", decode)
    first, second = g.sheet.controls
    g.sheet = replace(g.sheet, controls=(first, replace(second, **change)))
    with pytest.raises(ValueError):
        r._private_guard(r._guard_bytes(g), "m4-12", decode)


@pytest.mark.parametrize("issue", [None, "real_total", "real_count", "null_count", "allowance"])
def test_optional_offer_counts_and_exact_action_limit(issue):
    g = guard("m4-12", decode)
    controls = tuple(replace(c, n_commit=1, n_offer=299) for c in g.sheet.controls)
    offers = dropin.offer_control(38, 37, controls, rate=.05, mode="warn")
    g.sheet = replace(g.sheet, controls=controls, offers=offers, ltt_gate_blocked=37)
    if issue is None:
        # A blocked commit can become an offer. Both count the same LTT item.
        assert r._private_guard(r._guard_bytes(g), "m4-12", decode).sheet.offers == offers
        return
    if issue == "real_total":
        offers["real"]["n_offer"] = 38
    elif issue == "real_count":
        offers["real"]["n"] = 38.
    elif issue == "null_count":
        offers["controls"][1]["n_offer"] = 298
    else:
        offers["controls"][0]["allowed_without_test"] = 15.
    with pytest.raises(ValueError):
        r._private_guard(r._guard_bytes(g), "m4-12", decode)


@pytest.mark.parametrize("n,fit,groups", [(38., 25, 3), (37, 25, 3), (38, 25., 3),
                                       (38, 24, 3), (38, 25, 3.), (38, 25, 101)])
def test_config_counts_must_agree_with_sheet(n, fit, groups):
    g = guard("m4-13", decode)
    g.config.risk_control["n"] = n
    g.config.recipe["split"] = dict(fit=fit, policy_grid=37, ltt=38, n_groups=groups)
    g.sheet = replace(g.sheet, config_id=g.config_id)
    with pytest.raises(ValueError):
        r._private_guard(r._guard_bytes(g), "m4-13", decode)
