"""Generated scalar identities, phonemes, word lexicon and SDK guard only."""
from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
from fidetype.adapters.ctc_logits import CTCVocab
from fidetype.lm.phoneme_words import PronLexicon
from fidetype.trust import dropin

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import scoring as s  # noqa: E402


def guard(*, temperature=.5, threshold=.3, abstain=1.01):
    lex = PronLexicon({"one": [s.b.SYMBOL_VOCAB[2]], "two": [s.b.SYMBOL_VOCAB[3]]})
    route = s.Words(lex, {"one": -.25, "two": -1.}, lambda _: -1.)
    cfg = dropin.FrozenTrustConfig(name="generated", frame_temperature=temperature,
                                   policy=dict(commit_p=threshold, abstain_risk=abstain))
    cfg = cfg.with_commit_gate(**dropin.COMMIT_GATE)
    codec = dropin._Codec("logits", dict(name="generated", version="0", modality="intracortical"),
                           CTCVocab(s.b.SYMBOL_VOCAB, 0), .08, "log_probs")
    # Only the ID is needed by this layer. No simulated certificate.
    return dropin.TrustGuard(cfg, codec, SimpleNamespace(config_id=cfg.config_id), route)


def frames(ids, alternative=False):
    lp = np.full((len(ids), 41), -40., np.float32)
    lp[np.arange(len(ids)), ids] = 0.
    if alternative:
        # Acoustic odds favour column 3 by .50, the unigram favours
        # column 2 by .75. The guard doubles the acoustic log odds.
        lp[0, 2:4] = (-.5, 0.)
    return lp - np.logaddexp.reduce(lp, axis=1, keepdims=True)


def inputs(*, phones=(2,), words="One!", bins=14, centered=False, **policy):
    point = s.selection.Point("centered" if centered else "causal", 5750, 0, "a"*64,
                              722, 20083, 2418, 2418 / 20083, 1., "b"*64)
    ref = s.Reference("c"*64, 0, phones, words)
    text = s.b.normalize_words(words)
    trial = s.paired.Trial(ref.unit, ref.digest(), len(phones), len(text.split()), len(text), bins)
    g = guard(**policy)
    return dict(decoder=s.checkpoint.Decoder(point, None), x=np.zeros((1, bins, 2), np.float32),
                sess=np.array([0]), lengths=np.array([bins]), trials=(trial,), references=(ref,),
                guard=g, config_id=g.config_id, calibrated_checkpoint_sha256=point.checkpoint_sha256)


def run(data, *matrices):
    with patch.object(s.checkpoint.Decoder, "log_probs", return_value=matrices):
        return s.score(**data)


@pytest.mark.parametrize("text,raw,sorted_exact,commit", [
    ("  ONE! ", True, False, "wrong"), ("Two", False, True, "correct"),
])
def test_raw_vs_guard_temperature(text, raw, sorted_exact, commit):
    data = inputs(words=text)
    lp = frames([2], alternative=True)
    before = lp.copy()
    row, = run(data, lp)
    assert row == s.paired.Row(data["trials"][0], 1, int(not raw), raw, sorted_exact, commit)
    np.testing.assert_array_equal(lp, before)
    assert not data["guard"].audit_log


@pytest.mark.parametrize("policy", [dict(threshold=1.), dict(abstain=0.)])
def test_sorted_choice_survives_no_commit(policy):
    data = inputs(words="two", **policy)
    row, = run(data, frames([2], alternative=True))
    assert row.sorted_exact and not row.raw_exact and row.commit == "none"


@pytest.mark.parametrize("ids,edits", [
    ([2, 2, 0, 2, 1, 1, 3], 0), ([2, 2, 2, 2, 1, 1, 3], 1),
    ([1, 2, 0, 2, 1, 3, 1], 2), ([0]*7, 4), ([2, 0, 2, 1, 0, 1, 3], 1),
])
def test_ctc_collapse_then_blank_removal_preserves_silence(ids, edits):
    data = inputs(phones=(2, 2, 1, 3), words="one two", bins=41)
    row, = run(data, frames(ids))
    assert row.phone_edits == edits
    if not any(ids):
        assert row.word_edits == 2 and row.commit == "none"


@pytest.mark.parametrize("centered", [False, True])
def test_patch_end_clock_and_relative_guard_grid(centered):
    data = inputs(bins=23, centered=centered)
    route = data["guard"]._user_decode
    with patch.object(route, "_words", wraps=route._words) as read:
        row, = run(data, frames([2, 2, 0]))
    raw, calibrated = (call.args[0] for call in read.call_args_list)
    np.testing.assert_array_equal(raw.frame_times, np.array([14, 18, 22]) * .02)
    np.testing.assert_array_equal(calibrated.frame_times, np.arange(3) * .08)
    assert raw.latency == (.08 if centered else 0)
    assert raw.meta["decoder.causal"] is (not centered)
    assert row.trial.bins == 23 and row.raw_exact and row.word_edits == 0


@pytest.mark.parametrize("change", [
    dict(phones=(0,)), dict(phones=(True,)), dict(phones=(41,)), dict(phones=(3,)),
    dict(words="two"), dict(session=1), dict(unit="d"*64),
])
def test_mismatched_reference(change):
    data = inputs()
    data["references"] = (replace(data["references"][0], **change),)
    with pytest.raises(ValueError):
        run(data, frames([2]))


@pytest.mark.parametrize("issue", ["session", "length", "partial", "duplicate", "pin", "guard", "period", "prefix"])
def test_bad_scope(issue):
    data = inputs()
    if issue == "session":
        data["sess"][0] = 1
    elif issue == "length":
        data["lengths"][0] = 15
    elif issue == "partial":
        data["references"] = ()
    elif issue == "duplicate":
        for key in ("trials", "references"):
            data[key] *= 2
        for key in ("x", "sess", "lengths"):
            data[key] = np.repeat(data[key], 2, axis=0)
    elif issue == "pin":
        data["calibrated_checkpoint_sha256"] = "0"*64
    elif issue == "guard":
        data["config_id"] = "other"
    elif issue == "period":
        data["guard"]._codec = replace(data["guard"]._codec, frame_period=.02)
    else:
        data["guard"].commit_unit = "prefix"
    with patch.object(s.checkpoint.Decoder, "log_probs") as infer, pytest.raises(ValueError):
        s.score(**data)
    infer.assert_not_called()


@pytest.mark.parametrize("bad", [(), (frames([2, 3]),), (frames([2]), frames([3])),
                                 (frames([2])[:, :-1],), (frames([2]).astype(float),),
                                 (np.ma.array(frames([2])),), (frames([2]) + 1,),
                                 (np.full((1, 41), np.nan, np.float32),)])
def test_malformed_or_padded_output(bad):
    with pytest.raises(ValueError):
        run(inputs(), *bad)


@pytest.mark.parametrize("old,new", [(1.01, 0.), (0., 1.01)])
def test_stale_layer_cannot_add_or_suppress_commit(old, new):
    data = inputs(abstain=old)
    g = data["guard"]
    replacement = guard(abstain=new)
    lp = frames([2], alternative=True)
    assert {g._decide_quiet(lp).action, replacement._decide_quiet(lp).action} == {"commit", "withhold"}
    g.config, g.sheet = replacement.config, replacement.sheet
    data["config_id"] = replacement.config_id
    assert g._layer.config_id != data["config_id"]
    with patch.object(s.checkpoint.Decoder, "log_probs") as infer, pytest.raises(ValueError):
        s.score(**data)
    infer.assert_not_called()


@pytest.mark.parametrize("policy,action", [({}, "commit"), (dict(threshold=1.), "offer"),
                                            (dict(abstain=0.), "withhold")])
@pytest.mark.parametrize("missing", [False, True])
def test_decision_event_requires_matching_identity(policy, action, missing):
    data = inputs(**policy)
    g = data["guard"]
    original = g._decide_quiet
    actions = []

    def inconsistent(lp):
        result = original(lp)
        actions.append(result.action)
        event = dict(result.event)
        if missing:
            del event["config_id"]
        else:
            event["config_id"] = "stale"
        return replace(result, event=event)

    with patch.object(g, "_decide_quiet", inconsistent), pytest.raises(ValueError):
        run(data, frames([2], alternative=True))
    assert actions == [action]


def test_recipe_and_commit_mismatch():
    data = inputs()
    g = data["guard"]
    lp = frames([2], alternative=True)
    original = g._decide_quiet

    def inconsistent(matrix):
        return replace(original(matrix), text="one")

    with patch.object(g, "_decide_quiet", inconsistent), pytest.raises(ValueError):
        run(data, lp)
    g._user_decode._decoder.edit_penalty = 8.
    with pytest.raises(ValueError):
        run(data, lp)


@pytest.mark.parametrize("change", [dict(phones=True), dict(words=2), dict(chars=4), dict(reference="d"*64)])
def test_invalid_reference_counts_fail_before_decoder(change):
    data = inputs()
    data["trials"] = (replace(data["trials"][0], **change),)
    with patch.object(s.checkpoint.Decoder, "log_probs") as infer, pytest.raises(ValueError):
        s.score(**data)
    infer.assert_not_called()


def test_private_failures_and_stale_choice():
    data = inputs()
    lp = frames([2], alternative=True)
    run(data, lp)
    g = data["guard"]
    result = g._decide_quiet(lp)
    with patch.object(g, "_decide_quiet", return_value=result), pytest.raises(ValueError):
        run(data, lp)
    with patch.object(g, "_decide_quiet", side_effect=OSError("private marker")), pytest.raises(ValueError) as err:
        run(data, lp)
    assert "private marker" not in repr(err.value)
    assert err.value.__context__ is err.value.__cause__ is None


@pytest.mark.parametrize("centered", [False, True])
def test_tiny_checkpoint_batch(centered):
    torch = pytest.importorskip("torch")
    if not hasattr(torch, "Tensor") or torch.__version__ != "2.9.1+cpu":
        pytest.skip("isolated CPU Torch required")
    data = inputs(centered=centered)
    tiny = replace(s.checkpoint._CFG, n_in=2, hidden=4, layers=1, la_proj=2)
    with patch.object(s.checkpoint, "_CFG", tiny), torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = s.checkpoint._model(data["decoder"].winner.smoothing).eval()
    with torch.no_grad():
        model.out.weight.zero_()
        model.out.bias.copy_(torch.from_numpy(frames([2], alternative=True)[0]))
    ref = replace(data["references"][0], unit="d"*64, session=1, words="two")
    trial = replace(data["trials"][0], unit=ref.unit, reference=ref.digest(), bins=23)
    data.update(decoder=replace(data["decoder"], _model=model), x=torch.zeros(2, 23, 2),
                sess=torch.tensor([0, 1]), lengths=torch.tensor([14, 23]),
                trials=data["trials"] + (trial,), references=data["references"] + (ref,))
    data["x"][0, 14:] = 100
    rows = s.score(**data)
    assert tuple(r.trial for r in rows) == data["trials"]
    assert rows[0].raw_exact and not rows[0].sorted_exact
    assert [r.phone_edits for r in rows] == [1, 1]
