"""In-memory generated stream, SDK-rule and split regressions."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p11_bound as B


class Scores:
    def score(self, texts):
        assert texts == ["a b"]
        return [-4.]


def test_word_axis_and_fluency_boundary():
    scorer = B.FixtureScorer(Scores())
    assert B.H.is_fluent("a_b", scorer, -2.)
    assert not B.H.is_fluent("a_b", scorer, -1.99)
    vocab = B.emg.key_ctc_vocab()
    lp = np.full((3, len(vocab)), -5.)
    for t, ch in enumerate("a_b"):
        lp[t, vocab.index(ch)] = 0
    st = B.FixtureGrounding(lambda x: "a_b").stats(lp, "a_b")
    assert st.sentence_deficit == 0 and st.word_deficits == (0., 0.)
    with pytest.raises(ValueError):
        B.words("a__b")


def fixture_control(row, weight):
    # Generated source for the shuffled export, independent of real frames.
    source = np.zeros((row["end"], len(B.emg.key_ctc_vocab())), dtype="<f4")
    source[:, 0] = 1 + row["i"] / 8
    source -= np.logaddexp.reduce(source, axis=1, keepdims=True)
    window = source[row["lo"]:row["end"]]
    receipt = dict(source=f"u{row['i']}-s0-shuf33.npy", session=row["session"], unit=row["unit"],
                   weights_sha256=weight, lo=row["lo"], end=row["end"],
                   sha256=hashlib.sha256(window.tobytes()).hexdigest())
    return window.copy(), receipt


@pytest.fixture
def packet():
    users = list("abcdefgh")
    splits = dict(test_users=users, personal={}, generic_train=[], generic_val=[], generic_test=[])
    exports, bindings, truths, roles, controls = {}, {}, {}, {}, {}
    receipts = {}
    owners = {}
    weights = {u: hashlib.sha256(u.encode()).hexdigest() for u in users}
    primary = dict(arm="P", status="guard", config_id="fixture-base")
    units = {"val": [], "test": []}
    vocab = B.emg.key_ctc_vocab()
    for i, user in enumerate(users):
        days = [f"{user}-{k}" for k in range(8)]
        owners.update(dict.fromkeys(days, user))
        pair = days[-2:]
        splits["personal"][user] = dict(test=pair, train=days[:-4], val=days[-4:-2])
        splits["generic_val"].extend(days[-4:-2])
        splits["generic_test"].extend(pair)
        for j, session in enumerate(pair):
            role = ("val", "test")[j]
            roles[session] = role
            unit = B.reader.id_hash("emg2qwerty", session) + "#0"
            units[role].append(unit)
            codes = ("KeyA Space KeyB", "KeyB Space KeyA")[j]
            truths[session] = {unit: codes}
            row = dict(i=i, j=j, session=session, unit=unit, split=role, prompt_index=0,
                       codes=codes, lo=0, hi=3, end=3)
            header = dict(type="header", source="p11-09/p11-01-crt", spec_version="1.0",
                          vocab_type="char", blank_id=0, frame_period=.01, vocab=vocab, latency=0.,
                          clock_domain="other", meta={"data.licence": B.emg.LICENCE, "data.research_only": True,
                          "decoder.name": "fidetype-p11-01-crt + emg2qwerty key-code writer (P11-09)",
                          "decoder.version": "1", "decoder.weights_sha256": weights[user],
                          "decoder.causal": True, "decoder.lookahead_s": 0., "device.modality": "emg",
                          "lm.name": "none"})
            x = np.full((3, len(vocab)), -np.log(len(vocab)))
            frames = [dict(type="frame", t=t/100, log_probs=f.tolist()) for t, f in enumerate(x)]
            events = [header, *frames, dict(type="segment_end", unit="utterance", t=.02), dict(type="end")]
            raw = "\n".join(map(json.dumps, events)).encode()
            exports[session] = B.reader.Export(raw, (row,))
            bindings[session] = dict(sha256=hashlib.sha256(raw).hexdigest(), n_frames=3, units=[unit])
            if not j:
                controls[unit], receipts[unit] = fixture_control(row, weights[user])
    for role, tag in (("val", "cal"), ("test", "eval")):
        primary["n_" + tag] = len(units[role])
        primary[tag + "_digest"] = hashlib.sha256("\n".join(sorted(units[role])).encode()).hexdigest()[:16]
    return dict(splits=splits, track_roles=roles, weights=weights, exports=exports, bindings=bindings,
                session_owners=owners, control_receipts=receipts, truths=truths, shuffled=controls, primary=primary, scorer=Scores(),
                fluent_threshold=-2., anchor=lambda x: "a_b")


def test_matched_handoff_and_pooled_denominators(packet, monkeypatch):
    def calibrate(xs, ys, **kw):
        assert len(xs) == len(kw["null_inputs"]) == 8 and ys == ["a_b"] * 8
        assert kw["halluc_select"] == "fewest_halluc" and kw["halluc_alpha"] == .01
        assert kw["halluc_delta"] == .1 and kw["seed"] == 0 and kw["null_trials"] == 300
        assert kw["halluc_grid"]["tau_word"][-1] == float("inf")
        actions = iter(["commit", "commit", "offer", "withhold"] * 2)
        texts = iter(["a_b", "b_a", "", ""] * 2)
        return SimpleNamespace(sheet=SimpleNamespace(halluc=dict(base_config_id="fixture-base", feasible=True)),
                               decide=lambda x: SimpleNamespace(action=next(actions), text=next(texts)))
    monkeypatch.setattr(B.trust, "calibrate", calibrate)
    result = B.replay_generated(**packet)
    assert result["evaluation_prompts"] == 8 and result["commit"] == 4
    assert result["wrong_rate"] == result["fluent_wrong_rate"] == .25
    assert result["data.research_only"] is True and result["generated_only"] is True


@pytest.mark.parametrize("defect", ["digest", "role", "subset", "threshold", "flags", "shuffled", "ineligible", "rank", "val_removed",
                                    "substitution", "checkpoint", "bounds", "source"])
def test_reject_before_calibration(packet, monkeypatch, defect):
    monkeypatch.setattr(B.trust, "calibrate", lambda *a, **kw: pytest.fail("unexpected calibration"))
    if defect == "digest":
        packet["primary"]["cal_digest"] = "stale"
    elif defect == "role":
        packet["track_roles"]["h-7"] = "val"
    elif defect == "subset":
        packet["primary"]["n_eval"] += 1
    elif defect == "threshold":
        packet["fluent_threshold"] = None
    elif defect == "flags":
        export = packet["exports"]["h-7"]
        raw = export.jsonl.replace(b'"data.research_only": true', b'"data.research_only": false')
        packet["exports"]["h-7"] = B.reader.Export(raw, export.prompts)
        packet["bindings"]["h-7"]["sha256"] = hashlib.sha256(raw).hexdigest()
    elif defect == "ineligible":
        del packet["session_owners"]["a-0"]
    elif defect == "rank":
        # A newly eligible ninth user outranks one of the supplied eight.
        packet["session_owners"].update({f"ninth-{i}": "strong" for i in range(8)})
    elif defect == "val_removed":
        packet["splits"]["personal"]["b"]["val"].pop()
    elif defect == "substitution":
        unit = next(iter(packet["shuffled"]))
        matrix = packet["shuffled"][unit]
        packet["shuffled"][unit] = np.full_like(matrix, -np.log(matrix.shape[1]))
    elif defect in ("checkpoint", "bounds", "source"):
        receipt = next(iter(packet["control_receipts"].values()))
        field, value = {"checkpoint": ("weights_sha256", "0" * 64), "bounds": ("lo", 1),
                        "source": ("source", "u0-s0-real.npy")}[defect]
        receipt[field] = value
    else:
        packet["shuffled"].popitem()
    with pytest.raises(ValueError):
        B.replay_generated(**packet)


def test_sdk_joint_rule_on_matched_generated_roster(packet):
    # Expand just the calibration roster past the real SDK minimum. Uniform
    # fixtures cannot provide enough LTT observations for the 1% bound.
    cal_units = []
    xs = []
    for user in packet["splits"]["test_users"]:
        session = user + "-6"
        export = packet["exports"][session]
        events = [json.loads(line) for line in export.jsonl.splitlines()]
        output = [events[0]]
        rows = []
        for i in range(3):
            unit = export.prompts[0]["unit"].split("#")[0] + f"#{i}"
            row = dict(export.prompts[0], unit=unit, prompt_index=i, lo=3*i, hi=3*i+3, end=9)
            rows.append(row)
            packet["truths"][session][unit] = row["codes"]
            n = row["end"] - row["lo"]
            x = np.full((n, len(B.emg.key_ctc_vocab())), -np.log(len(B.emg.key_ctc_vocab())), dtype=np.float32)
            xs.append(x)
            packet["shuffled"][unit], packet["control_receipts"][unit] = fixture_control(row, packet["weights"][user])
            tick = sum(r["end"] - r["lo"] + 50 for r in rows[:-1])
            output.extend(dict(type="frame", t=(tick+t)/100, log_probs=v.tolist()) for t, v in enumerate(x))
            output.append(dict(type="segment_end", unit="utterance", t=(tick+n-1)/100))
            cal_units.append(unit)
        raw = "\n".join(map(json.dumps, [*output, events[-1]])).encode()
        packet["exports"][session] = B.reader.Export(raw, tuple(rows))
        packet["bindings"][session] = dict(sha256=hashlib.sha256(raw).hexdigest(), n_frames=9,
                                           units=[r["unit"] for r in rows])
    base = B.trust.calibrate(xs, ["a_b"] * len(xs), alpha=.05, delta=.1, input_kind="logits",
                             vocab=B.emg.key_ctc_vocab(), blank=0, input_scale="log_probs", frame_period=.01,
                             null_inputs=[packet["shuffled"][u] for u in cal_units], null_trials=300, seed=0, modality="emg", name="p11-09-P",
                             decoder_name="fidetype-p11-01-crt+e2q-key-writer", decoder_version="1",
                             audit_text=False)
    packet["primary"].update(config_id=base.config_id, n_cal=len(xs),
                             cal_digest=hashlib.sha256("\n".join(sorted(cal_units)).encode()).hexdigest()[:16])
    result = B.replay_generated(**packet)
    assert result["feasible"] is False and result["commit"] == 0
    assert result["calibration_prompts"] == 24 and result["evaluation_prompts"] == 8
