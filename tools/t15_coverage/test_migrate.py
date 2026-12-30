"""Generated in-memory evidence, including a hole before a repeated prompt."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import traceback
import warnings

import pytest
from fidetype.benchmark import scorecard as sc
from fidetype.benchmark.submission import TrialOutput

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_coverage import migrate as m  # noqa: E402


EXPECTED_WARNING = (
    "T15 v0.3 copy-task draft (M4-12 fixed0 and M4-13 long0). The published split audit "
    "found no shared physical trials with training. Text fingerprints for 81/701 draft trials "
    "matched eligible training labels (70 distinct matching fingerprints). Truncated fingerprints can collide. "
    "The comparison cannot show what historical runs sampled and supports no unseen-text claim."
)


@pytest.fixture(scope="module")
def evidence():
    sessions = [dict(session=f"demo{s}", n_val_eval=17 + (s < 7), excluded=[1] if s < 3 else [])
                for s in range(41)]
    src = dict(dataset="generated", id_sessions=sessions, trials=[])
    truth = []
    for j, (old, pos) in enumerate(m.v.hb.ids_from_rule(src)):
        text = "same words" if j % 3 != 2 else "other words"
        src["trials"].append(dict(h=m.v.hb.trial_hash("generated", old),
                                  text_sha256=m.v.hb._text_hash(text)))
        key = old.replace("|val|", "|val_eval|") + "|L0"
        truth.append(m.Reference(key, pos, text, 50 + j % 17))
    units = tuple(m.v._units(src))
    draft = m.v._split(units)["digest"]
    records = {}
    for i, (decoder, (run, _)) in enumerate(m.MODELS.items()):
        rows = []
        for kind, action in zip(("real", "shuffled", "zeros"), ("offer", "commit", "abstain"), strict=True):
            for j, (u, ref) in enumerate(zip(units, truth, strict=True)):
                texts = [f"generated {i} {kind} {j}"]
                if action == "offer":
                    texts.append("alternative")
                row = sc.unit_row(m.v._hash(u.id), texts, [.625] + [None]*(len(texts)-1),
                                  action=action, offer_k=3, score_semantics="calibrated_prob")
                rows.append(m.Record(ref.key, u.ref["hash"], ((ref.bins-14)//4+1, 41), run, kind, row))
        records[decoder] = tuple(rows)
    return draft, units, tuple(truth), records


@pytest.fixture
def bundle(evidence, monkeypatch):
    draft, units, refs, records = evidence
    monkeypatch.setattr(m, "DRAFT", draft)  # Only the generated roster. No registry or salt patch.
    order = b"\n".join(m.v._hash(u.id).encode("ascii") for u in units)
    monkeypatch.setattr(m, "ORDER_SHA256", sha256(order).hexdigest())
    manifests = {d: m.Manifest(m.truth_digest(refs), m.MODELS[d][1], str(i+1)*64, rows)
                 for i, (d, rows) in enumerate(records.items())}
    return units, refs, manifests


def pins(refs, manifests):
    return dict(expected_truth_sha256=m.truth_digest(refs),
                expected_manifest_sha256={d: m.manifest_digest(d, x) for d, x in manifests.items()})


def test_all_rows_join_by_original_key_despite_independent_orders(bundle):
    units, refs, manifests = bundle
    shuffled = {d: replace(x, records=x.records[i::2] + x.records[1-i::2])
                for i, (d, x) in enumerate(manifests.items())}
    with pytest.warns(m.RepeatedPromptWarning) as notices:
        truth, outputs = m.migrate(units, refs[::-1], shuffled, **pins(refs, manifests))
    assert [(w.category, str(w.message)) for w in notices] == [(m.RepeatedPromptWarning, EXPECTED_WARNING)]
    canonical = [m.v._hash(u.id) for u in units]
    assert list(truth) == canonical
    assert all(list(stream) == canonical for streams in outputs.values() for stream in streams.values())
    assert len(truth) == 701 and len({r["group"] for r in truth.values()}) == 41
    assert set(outputs) == set(m.MODELS)
    assert refs[0].text == refs[1].text and refs[1].position == 5
    for j, (u, ref) in enumerate(zip(units, refs, strict=True)):
        h = m.v._hash(u.id)
        assert truth[h] == dict(unit=h, id=u.id, group=ref.key.split("|")[0],
                                text=ref.text, neural_s=ref.bins*.02, payload=u.payload)
        for i, decoder in enumerate(m.MODELS):
            assert set(outputs[decoder]) == {"real", "shuffled", "zeros"}
            for kind, act in (("real", "offer"), ("shuffled", "commit"), ("zeros", "abstain")):
                stream = outputs[decoder][kind]
                assert len(stream) == 701
                out = stream[h]
                assert type(out) is TrialOutput and out.trial_id == h
                assert out.action == act and out.top1 == f"generated {i} {kind} {j}"
                assert out.score == .625 and out.score_semantics == "calibrated_prob"
                assert out.offer_k == 3 and out.complete and out.commit_events is None
                if act == "offer":
                    assert out.texts[1:] == ["alternative"]
    outputs["m4-12"]["real"][m.v._hash(units[0].id)].texts.clear()
    assert manifests["m4-12"].records[0].row["nbest"]


def test_independent_pins_bind_native_tail_and_decisions(bundle):
    units, refs, manifests = bundle
    expected = pins(refs, manifests)
    # The extra bin does not change the number of emitted frames.
    with pytest.raises(ValueError):
        m.migrate(units, (replace(refs[0], bins=51), *refs[1:]), manifests, **expected)
    # Even a separately approved truth revision requires matching replay manifests.
    revised = (replace(refs[0], bins=51), *refs[1:])
    with pytest.raises(ValueError):
        m.migrate(units, revised, manifests, **pins(revised, manifests))
    for d, manifest in manifests.items():
        record = manifest.records[-1]
        altered = replace(record, row=dict(record.row, nbest=[dict(text="different", score=.625)]))
        other = replace(manifest, records=(*manifest.records[:-1], altered))
        with pytest.raises(ValueError):
            m.migrate(units, refs, {**manifests, d: other}, **expected)
    with pytest.raises(ValueError):
        m.migrate(units, refs, manifests, expected_truth_sha256=expected["expected_truth_sha256"],
                  expected_manifest_sha256={"m4-12": expected["expected_manifest_sha256"]["m4-12"]})


@pytest.mark.parametrize("issue", ["group", "draft", "missing", "duplicate", "part", "even",
                                    "wrong_odd", "excluded", "bins", "boolean", "text", "unknown"])
def test_bad_native_evidence_even_with_new_pin(bundle, issue):
    units, refs, manifests = bundle
    r = refs[1]
    if issue == "group":
        units = (replace(units[0], group=units[-1].group), *units[1:])
    elif issue == "draft":
        units = units[:-1]
    elif issue == "missing":
        refs = refs[:-1]
    elif issue == "duplicate":
        r = refs[0]
    elif issue == "part":
        r = replace(r, key=r.key.replace("val_eval", "val_select"))
    elif issue == "even":
        r = replace(r, position=4)
    elif issue == "wrong_odd":
        r = replace(r, position=3)
    elif issue == "excluded":
        r = replace(r, key=r.key.replace("|2|", "|1|"), position=3)
    elif issue == "bins":
        r = replace(r, bins=13)
    elif issue == "boolean":
        refs = (replace(refs[0], position=True), *refs[1:])
    elif issue == "text":
        r = replace(r, text="different")
    else:
        manifests = {"m4-12": manifests["m4-12"]}
    refs = (refs[0], r, *refs[2:])
    manifests = {d: replace(x, truth_sha256=m.truth_digest(refs)) for d, x in manifests.items()}
    with pytest.raises(ValueError):
        m.migrate(units, refs, manifests, **pins(refs, manifests))


@pytest.mark.parametrize("issue", ["run", "checkpoint", "missing", "duplicate", "wrong_control", "unknown",
                                    "legacy", "lookahead", "reference", "frames", "width", "unit",
                                    "extra", "action", "score", "offer", "nbest", "surrogate", "hidden"])
def test_invalid_replay_with_fresh_pin_fails_privately(bundle, issue):
    units, refs, manifests = bundle
    manifest = manifests["m4-12"]
    r, *rest = manifest.records
    if issue == "run":
        r = replace(r, run="m4-13-long0")
    elif issue == "checkpoint":
        manifest = replace(manifest, checkpoint_sha256=manifests["m4-13"].checkpoint_sha256)
    elif issue == "missing":
        rest.pop()
    elif issue == "duplicate":
        rest[-1] = rest[-2]
    elif issue == "wrong_control":
        r = replace(r, kind="shuffled")
    elif issue == "unknown":
        r = replace(r, kind="uniform")
    elif issue == "legacy":
        r = replace(r, key=r.key.replace("val_eval", "val"))
    elif issue == "lookahead":
        r = replace(r, key=r.key[:-1]+"1")
    elif issue == "reference":
        r = replace(r, reference_hash="0"*16)
    elif issue == "frames":
        r = replace(r, shape=(r.shape[0]+1, 41))
    elif issue == "width":
        r = replace(r, shape=(r.shape[0], 40))
    elif issue == "unit":
        r = replace(r, row=rest[0].row)  # Equal prompt, different physical trial.
    else:
        updates = {"extra": {"complete": False}, "action": {"action": "private-marker"},
                   "score": {"nbest": [dict(text="generated", score=True)]},
                   "offer": {"offer_k": 2}, "nbest": {"nbest": []},
                   "surrogate": {"nbest": [dict(text="\ud800", score=.5)]},
                   "hidden": {"nbest": [dict(text="generated", score=.5, truth="private-marker")]}}
        r = replace(r, row=dict(r.row, **updates[issue]))
    manifests = {**manifests, "m4-12": replace(manifest, records=(r, *rest))}
    with pytest.raises(ValueError) as exc:
        m.migrate(units, refs, manifests, **pins(refs, manifests))
    assert exc.value.__context__ is None and exc.value.__cause__ is None
    assert "private-marker" not in "".join(traceback.format_exception(exc.value))


@pytest.mark.parametrize("order", ["repeat_swap", "reverse"])
def test_candidate_order_required_even_when_sdk_digest_matches(bundle, order):
    units, refs, manifests = bundle
    assert refs[0].text == refs[1].text
    changed = (units[1], units[0], *units[2:]) if order == "repeat_swap" else units[::-1]
    assert m.v._split(changed)["digest"] == m.DRAFT
    with pytest.raises(ValueError):
        m.migrate(changed, refs, manifests, **pins(refs, manifests))


def test_one_public_copy_task_warning_per_successful_pair(bundle):
    units, refs, manifests = bundle
    expected = pins(refs, manifests)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("default", m.RepeatedPromptWarning)
        for _ in range(2):
            truth, outputs = m.migrate(units, refs, manifests, **expected)
            assert len(truth) == 701 and set(outputs) == {"m4-12", "m4-13"}
    assert len(notices) == 2
    for notice in notices:
        assert notice.category is m.RepeatedPromptWarning
        message = str(notice.message)
        for phrase in ("T15 v0.3 copy-task draft", "M4-12 fixed0", "M4-13 long0", "published split",
                       "no shared physical trials", "81/701", "70 distinct", "fingerprints can collide",
                       "historical runs sampled", "no unseen-text claim"):
            assert phrase in message
        assert all(s not in message for s in (refs[0].text, refs[0].key, units[0].group,
                                              m.v._hash(units[0].id), manifests["m4-13"].guard_sha256))


def test_strict_filter_promotes_warning_before_return(bundle):
    units, refs, manifests = bundle
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(m.RepeatedPromptWarning) as error:
            m.migrate(units, refs, manifests, **pins(refs, manifests))
    assert str(error.value) == EXPECTED_WARNING
    assert error.value.__cause__ is error.value.__context__ is None


def test_no_warning_on_stale_draft_or_late_second_decoder_failure(bundle):
    units, refs, manifests = bundle
    last = manifests["m4-13"]
    bad = replace(last.records[-1], row=dict(last.records[-1].row, action="private-marker"))
    broken = {**manifests, "m4-13": replace(last, records=(*last.records[:-1], bad))}
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        for roster, pair in ((units[::-1], manifests), (units, broken)):
            with pytest.raises(ValueError):
                m.migrate(roster, refs, pair, **pins(refs, pair))
    assert not notices
