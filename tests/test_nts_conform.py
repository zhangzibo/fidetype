"""P7-01: the conformance kit (spec/conformance/kit/) and the nts-conform command line.

P7-02 (levels, certified list) and P1-16 (MET-11 advisory check): see the tests at the end.

All kit files are synthetic and small. No raw data, no network, no GPU.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from fidetype.conformance import nts_conform as NC
from fidetype.conformance.kit import VERDICTS, WIRE_FORMS, build_kit, kit_dir, load_index, write_kit
from fidetype.conformance.rules import load_rule_map, render_rule_map, rule_map_path, rules_for

KIT = kit_dir()
N_KIT = 36  # P7-01: 31; P7-02 / P1-16 (kit 0.2.0): K32-K36


def test_kit_dir_is_the_repository_copy():
    assert KIT == Path(__file__).resolve().parents[1] / "spec" / "conformance" / "kit"
    assert len(load_index()["entries"]) == N_KIT


def test_committed_kit_matches_the_generator(tmp_path):
    idx = write_kit(tmp_path)
    assert idx == load_index()
    for e in idx["entries"]:
        a, b = tmp_path / e["path"], KIT / e["path"]
        if e["format"] == "npz":
            try:
                with np.load(a, allow_pickle=False) as za, np.load(b, allow_pickle=False) as zb:
                    assert sorted(za.files) == sorted(zb.files)
                    for k in za.files:
                        np.testing.assert_array_equal(za[k], zb[k])
            except ValueError:  # the pickled-object entry
                assert e["id"] == "K05"
        else:
            assert a.read_bytes() == b.read_bytes().replace(b"\r\n", b"\n"), e["id"]
    for prof in {e["profile"] for e in idx["entries"]}:
        assert json.loads((tmp_path / prof / "manifest.json").read_text(encoding="utf-8")) == \
            json.loads((KIT / prof / "manifest.json").read_text(encoding="utf-8"))


def test_rule_map_is_up_to_date():
    assert rule_map_path().read_text(encoding="utf-8").replace("\r\n", "\n") == render_rule_map(), \
        "spec/conformance/kit/rule-map.json is stale: run nts-conform rules --write"
    rm = load_rule_map()
    assert "FRM-3" in rm["checks"]["NTS-NORM"]
    assert "HDR-1" in rm["checks"]["NTS-JSONL-HEADER"]
    assert rm["checks"]["NTS-NPZ-DTYPE"] == ["FIL-5"]
    assert {"INT-D1", "INT-D2", "INT-D3", "INT-D4"} <= set(rm["checks"]["FEP3-DECL"])  # range "INT-D1 … INT-D4"


def test_rules_for_narrows_to_rules_named_in_the_message():
    assert rules_for("NTS-EVT-HYPOTHESIS", "line 3: t_start must be a number (HYP-5)") == ["HYP-5"]
    assert set(rules_for("NTS-EVT-HYPOTHESIS", "no rule named")) == {"HYP-1", "HYP-5"}
    assert rules_for("NO-SUCH-CHECK") == []


def test_kit_covers_every_wire_form_and_verdict():
    es = load_index()["entries"]
    assert {e["wire_form"] for e in es} == set(WIRE_FORMS)
    assert {e["verdict"] for e in es} == set(VERDICTS)
    assert len({e["id"] for e in es}) == len(es)
    rules = load_rule_map()["rules"]
    for e in es:
        assert e["rules"], e["id"]
        assert all(r in rules for r in e["rules"]), (e["id"], [r for r in e["rules"] if r not in rules])
        if e["verdict"] == "reject":
            assert e["failing_checks"] and e["schema_class"], e["id"]
        if e["verdict"] == "accept-with-warnings":
            assert e["warning_checks"], e["id"]


def test_reference_passes_the_whole_kit():
    rep = NC.run_kit()
    bad = [f"{r['id']}: {r['detail']}" for r in rep["entries"] if not r["ok"]]
    assert not bad, "\n".join(bad)
    assert rep["passed"] == rep["total"] == N_KIT


def test_reject_entries_report_their_rules():
    for e in load_index()["entries"]:
        tr = NC.conform_file(KIT / e["path"])
        if e["verdict"] == "reject":
            failed_rules = {r for x in tr.fails for r in x.rules}
            assert failed_rules & set(e["rules"]), (e["id"], failed_rules)
        else:
            assert not tr.fails, e["id"]


def test_detect_wire_forms():
    forms = {e["id"]: NC.detect(KIT / e["path"]) for e in load_index()["entries"]}
    assert forms["K01"] == ("jsonl-stream", ["v0.1", "fep-0001"])
    assert forms["K03"] == ("npz", ["v0.1"])
    assert forms["K16"] == ("jsonl-decision-log", ["fep-0001"])
    assert forms["K19"] == ("jsonl-stream", ["v0.1", "fep-0001", "fep-0003"])
    assert forms["K21"] == ("jsonl-decision-log", ["fep-0003"])
    assert forms["K23"] == ("jsonl-stream", ["v0.1", "fep-0001", "fep-0005"])
    assert forms["K25"] == ("jsonl-decision-log", ["fep-0005"])
    assert forms["K26"] == ("lsl-capture", ["fep-0002"])
    assert forms["K28"] == ("lsl-decisions-capture", ["fep-0002"])
    assert forms["K29"] == ("ws-capture", ["fep-0004"])
    assert forms["K31"] == ("ws-decisions-capture", ["fep-0004"])


def test_cli_check_exit_codes_and_json(tmp_path, capsys):
    good, bad = KIT / "v0.1" / "k01-text-stream.jsonl", KIT / "v0.1" / "k08-unnormalised-frame.jsonl"
    assert NC.main(["check", str(good)]) == 0
    out = tmp_path / "r.json"
    assert NC.main(["check", str(good), str(bad), "--json", str(out)]) == 1
    text = capsys.readouterr().out
    assert "FRM-3" in text and "NTS-NORM" in text and "frame 1" in text
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["schema"] == NC.REPORT_SCHEMA and rep["ok"] is False and rep["spec"] == "NTS 1.0 RC4 (draft)"
    t_good, t_bad = rep["targets"]
    assert t_good["verdict"] == "pass" and t_bad["verdict"] == "fail"
    assert t_bad["rules"]["FRM-3"] == "fail"
    assert NC.main(["check", str(tmp_path / "missing.jsonl")]) == 2
    (tmp_path / "x.txt").write_text("hi", encoding="utf-8")
    assert NC.main(["check", str(tmp_path / "x.txt")]) == 2


def test_cli_check_locations_and_levels(capsys):
    assert NC.main(["check", str(KIT / "fep-0003" / "k20-intent-undeclared.jsonl")]) == 1
    text = capsys.readouterr().out
    assert "INT-E2" in text and "line 2" in text
    # The kit streams reach provenance; a stream without provenance keys warns at core and fails at provenance.
    assert NC.main(["check", str(KIT / "fep-0002" / "k26-lsl-capture.json"), "--level", "provenance"]) == 0
    capsys.readouterr()


def test_cli_check_higher_level_failure_is_a_warning(tmp_path, capsys):
    lines = (KIT / "v0.1" / "k01-text-stream.jsonl").read_text(encoding="utf-8").splitlines()
    hdr = json.loads(lines[0])
    hdr["meta"] = {"device.modality": "emg", "decoder.causal": True, "data.derived": True, "language": "en"}
    f = tmp_path / "s.jsonl"
    f.write_text("\n".join([json.dumps(hdr), *lines[1:]]) + "\n", encoding="utf-8")
    assert NC.main(["check", str(f)]) == 0
    assert "WARN" in capsys.readouterr().out
    assert NC.main(["check", str(f), "--level", "provenance"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_cli_check_stdin(monkeypatch, capsys):
    data = (KIT / "v0.1" / "k02-sparse-frames.jsonl").read_bytes()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    assert NC.main(["check", "-"]) == 0
    assert "stdin.jsonl" in capsys.readouterr().out


def _lines(*events):
    return b"".join((e if isinstance(e, bytes) else json.dumps(e).encode()) + b"\n" for e in events)


@pytest.mark.parametrize("profile", [[], {}, None, False, 1])
def test_invalid_decision_profile_is_a_reported_failure(tmp_path, monkeypatch, capsys, profile):
    # Valid apart from profile, even when newer minor versions allow unknown string values.
    event = {"type": "trust_decision", "spec_version": "1.1", "profile": profile,
             "is_final": True, "action": "ABSTAIN", "score_semantics": "none", "p_top1": None}
    data = _lines(event)
    path = tmp_path / "decisions.jsonl"
    path.write_bytes(data)
    for source in (str(path), "-"):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
        assert NC.main(["check", source, "--json", "-"]) == 1
        report = json.loads(capsys.readouterr().out)
        (target,) = report["targets"]
        assert not report["ok"] and target["verdict"] == "fail"
        assert target["form"] == "jsonl-decision-log" and target["covers"] == []
        assert any(r["check"] == "FEP1-TD-FORMAT" and r["outcome"] == "fail" and r["location"] == "line 1"
                   and "profile must be a string" in r["message"] for r in target["results"])
    direct = NC.conform_file(path)
    assert direct.fails and not direct.covers


@pytest.mark.parametrize("version, accepted", [(None, False), ("0.1", False), ("1.0", False),
                                               ("1.1", True), ("1.10", True)])
def test_unknown_decision_profile_version(tmp_path, monkeypatch, capsys, version, accepted):
    event = {"type": "trust_decision", "profile": "gesture", "is_final": True,
             "action": "ABSTAIN", "score_semantics": "none", "p_top1": None}
    if version is not None:
        event["spec_version"] = version
    path = tmp_path / "decision.jsonl"
    data = _lines(event)
    path.write_bytes(data)
    for source in (str(path), "-"):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
        assert NC.main(["check", source, "--json", "-"]) == (0 if accepted else 1)
        (target,) = json.loads(capsys.readouterr().out)["targets"]
        assert target["ok"] is accepted and target["covers"] == []
        if not accepted:
            assert target["rules"]["PRF-4"] == "fail"
            assert any(r["location"] == "line 1" and r["check"] == "FEP3-TD-FORMAT"
                       and r["outcome"] == "fail" for r in target["results"])
    assert NC.conform_file(path).ok_core is accepted


def test_mixed_profile_versions_use_each_decisions_own_version(tmp_path):
    idx = write_kit(tmp_path)
    entries = {e["id"]: tmp_path / e["path"] for e in idx["entries"]}
    future = {"type": "trust_decision", "profile": "gesture", "spec_version": "1.1",
              "is_final": True, "action": "ABSTAIN", "score_semantics": "none", "p_top1": None}
    current = dict(future, spec_version="1.0")
    path = tmp_path / "mixed.jsonl"
    for key, name in (("K16", "text"), ("K21", "intent"), ("K25", "control")):
        data = entries[key].read_bytes()
        path.write_bytes(data + _lines(future))
        valid = NC.conform_file(path)
        assert valid.ok_core and valid.covers == [name]
        path.write_bytes(data + _lines(future, current))
        invalid = NC.conform_file(path)
        assert not invalid.ok_core and invalid.covers == [name]
        assert [r.location for r in invalid.fails] == ["line 4"]


def test_mixed_decision_profile_coverage(tmp_path, capsys):
    idx = write_kit(tmp_path)
    entries = {e["id"]: tmp_path / e["path"] for e in idx["entries"]}
    intent = entries["K21"].read_bytes()
    text = json.loads(entries["K16"].read_bytes().splitlines()[0])
    text["session"] = "separate"
    path = tmp_path / "mixed.jsonl"
    for event in (text, dict(text, profile="text")):
        path.write_bytes(_lines(event) + intent)
        assert NC.main(["check", str(path), "--json", "-"]) == 0
        (target,) = json.loads(capsys.readouterr().out)["targets"]
        assert target["covers"] == ["text", "intent"]
    path.write_bytes(_lines(dict(text, profile={})) + intent)
    assert NC.main(["check", str(path), "--json", "-"]) == 1
    (target,) = json.loads(capsys.readouterr().out)["targets"]
    assert target["covers"] == ["intent"] and target["profiles"] == ["fep-0001", "fep-0003"]


_HEADER = {"type": "header", "spec_version": "1.0", "vocab": ["_", "a"], "vocab_type": "char",
           "blank_id": 0, "source": "generated", "meta": {}}
_FRAME = {"type": "frame", "t": 0, "log_probs": [0, None]}
_NEXT = dict(_HEADER, vocab=["_", "a", "b"])
_WIDE = dict(_FRAME, log_probs=[None, None, 0])
_END = {"type": "end"}


@pytest.mark.parametrize("stdin", [False, True])
def test_gen7_independent_targets_and_suffix(tmp_path, monkeypatch, capsys, stdin):
    from fidetype import StreamRejected, read_stream

    data = _lines(_HEADER, _FRAME, {"type": "segment_end"}, _NEXT, _WIDE, _END,
                  _HEADER, {"type": "intent"}, b"{", b"\xff", b"[" * 5000, "\u00a0".encode())
    if stdin:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
        monkeypatch.setattr(Path, "write_bytes", lambda *args: pytest.fail("unexpected stdin spool"))
        source, label = "-", "stdin.jsonl"
    else:
        path = tmp_path / "generated.ndjson"
        path.write_bytes(data)
        source = label = str(path)
        with pytest.raises(StreamRejected):
            read_stream(path)
    assert NC.main(["check", source, "--json", "-"]) == 0
    output = capsys.readouterr()
    report = json.loads(output.out)
    first, second = report["targets"]
    assert report["ok"] and all(t["ok"] for t in (first, second))
    assert first["covers"] == ["text"] and second["covers"] == []
    for i, target in enumerate((first, second), 1):
        assert target["target"] == f"{label}#stream-{i}" and target["target"] in output.err
        assert target["profiles"] == ["v0.1", "fep-0001"]
    warnings = [r for t in (first, second) for r in t["results"]
                if r["check"] == "NTS-JSONL-END" and r["outcome"] == "warn"]
    assert len(warnings) == 1 and warnings[0]["message"].startswith("5 line(s)")


@pytest.mark.parametrize("profile", [[], ["--profile", "fep-0001"], ["--profile", "v0.1"]])
def test_gen7_failure_survives_good_last_stream(tmp_path, capsys, profile):
    path = tmp_path / "generated.jsonl"
    path.write_bytes(_lines(_HEADER, dict(_FRAME, log_probs=[0, 0]), _NEXT, _WIDE, _HEADER, _FRAME))
    assert NC.main(["check", str(path), "--json", "-", *profile]) == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["ok"] and not report["producer"]["levels"]["core"]
    assert [t["ok"] for t in report["targets"]] == [False, True, True]
    assert any("NTS-NORM" in (r["check"] + r["message"]) for r in report["targets"][0]["results"])


def test_gen7_evidence_and_line_numbers_survive_split(monkeypatch, capsys):
    hyp = {"type": "hypothesis", "id": "h", "is_final": True, "score_semantics": "none",
           "nbest": [{"text": "a", "score": -1, "char_confidences": [2]}]}
    data = _lines(_HEADER, _FRAME, b"", _NEXT, _WIDE, hyp, _HEADER, _FRAME, _END)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    assert NC.main(["check", "-", "--json", "-"]) == 1
    a, b, c = json.loads(capsys.readouterr().out)["targets"]
    assert a["ok"] and c["ok"] and not b["ok"]
    assert b["covers"] == ["text"] and not a["covers"] and not c["covers"]
    assert any(r["check"] == "FEP1-EVIDENCE" and r["location"] == "line 6 nbest[0]"
               and r["outcome"] == "fail" for r in b["results"])


@pytest.mark.parametrize("bad", [b"{", b"\xff", b"NaN", {"type": "trust_decision"}])
def test_gen7_no_prefix_loss(tmp_path, capsys, bad):
    path = tmp_path / "generated.jsonl"
    path.write_bytes(_lines(_HEADER, _FRAME, bad, _NEXT, _WIDE, _END))
    assert NC.main(["check", str(path), "--json", "-"]) == 1
    first, second = json.loads(capsys.readouterr().out)["targets"]
    assert not first["ok"] and second["ok"]


def test_gen7_generated_kit_jsonl_parity(tmp_path):
    idx = write_kit(tmp_path)
    for item in idx["entries"]:
        path = tmp_path / item["path"]
        if path.suffix == ".jsonl":
            for profiles in (None, [item["profile"]]):
                (actual,) = NC._check_jsonl(path.read_bytes(), str(path), "core", profiles)
                assert actual.to_dict() == NC.conform_file(path, profiles=profiles).to_dict(), item["id"]


def test_gen7_profile_declarations_do_not_cross_headers(tmp_path, capsys):
    idx = write_kit(tmp_path)
    item = next(e for e in idx["entries"] if e["id"] == "K19")
    header, intent, _, end = (json.loads(line) for line in (tmp_path / item["path"]).read_bytes().splitlines())
    path = tmp_path / "mixed.jsonl"
    # Reuse an ID in a fresh stream, then omit the declaration from the last one.
    path.write_bytes(_lines(header, intent, _HEADER, _FRAME, header, intent, _HEADER, _FRAME, intent, end))
    assert NC.main(["check", str(path), "--json", "-"]) == 1
    targets = json.loads(capsys.readouterr().out)["targets"]
    assert [t["ok"] for t in targets] == [True, True, True, False]
    assert [t["covers"] for t in targets] == [["intent"], [], ["intent"], ["intent"]]
    assert any(r["check"] == "FEP3-INTENT" and r["location"] == "line 9" and r["outcome"] == "fail"
               for r in targets[-1]["results"])


def test_cli_check_directory(capsys):
    assert NC.main(["check", str(KIT / "fep-0004")]) == 1  # K30 is a reject entry
    assert "2/3 targets pass" in capsys.readouterr().out


def _producer_validator(path: Path, profile: str) -> None:
    if NC.conform_file(path).fails:
        raise ValueError("rejected")


def test_kit_mode_with_impl_cmd_and_verdicts(tmp_path, capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "kit_impl_mod", type(sys)("kit_impl_mod"))
    sys.modules["kit_impl_mod"].check = _producer_validator
    sys.modules["kit_impl_mod"].accept_all = lambda path: None
    assert NC.main(["kit", "--impl", "kit_impl_mod:check"]) == 0
    assert NC.main(["kit", "--impl", "kit_impl_mod:accept_all"]) == 1
    capsys.readouterr()
    # An external program: exit 0 = accept. Our own CLI is a correct validator.
    cmd = f'"{sys.executable}" -m fidetype.conformance.nts_conform check {{path}}'
    out = tmp_path / "k.json"
    assert NC.main(["kit", "--profile", "fep-0004", "--cmd", cmd, "--json", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["schema"] == NC.KIT_REPORT_SCHEMA and rep["total"] == 3 and rep["ok"]
    # A verdicts file: one wrong verdict and one missing entry.
    v = {e["id"]: e["expect"] for e in load_index()["entries"]}
    v["K08"] = "accept"
    del v["K31"]
    vf = tmp_path / "v.json"
    vf.write_text(json.dumps(v), encoding="utf-8")
    out2 = tmp_path / "k2.json"
    assert NC.main(["kit", "--verdicts", str(vf), "--json", str(out2)]) == 1
    rep2 = json.loads(out2.read_text(encoding="utf-8"))
    assert sorted(r["id"] for r in rep2["entries"] if not r["ok"]) == ["K08", "K31"]


def test_cli_list_and_build(tmp_path, capsys):
    assert NC.main(["list", "--markdown"]) == 0
    text = capsys.readouterr().out
    assert text.count("\n| K") == N_KIT
    assert NC.main(["build", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "kit.json").is_file() and (tmp_path / "rule-map.json").is_file()
    assert NC.main(["rules", "--check"]) == 0


def test_build_kit_has_no_duplicate_files():
    ks = build_kit()
    assert len({k.path for k in ks}) == len(ks) == N_KIT


@pytest.mark.parametrize("prof", ["v0.1", "fep-0001", "fep-0002", "fep-0003", "fep-0004", "fep-0005"])
def test_profile_manifests_use_the_vector_format(prof):
    man = json.loads((KIT / prof / "manifest.json").read_text(encoding="utf-8"))
    assert man["schema"] == "fidetype.conformance.vectors/1" and man["profile"] == prof
    for v in man["vectors"]:
        assert v["expect"] in ("accept", "reject") and (KIT / prof / v["file"]).is_file()


# Rule ids that the spec defines but Appendix C.1 has no row for. Empty since amendment 3 (P1-16 closed gap 20).
KNOWN_UNTRACED: set[str] = set()


def test_every_defined_rule_has_a_traceability_row():
    import re

    from fidetype.conformance.rules import spec_path

    text = spec_path().read_text(encoding="utf-8")
    defined = set(re.findall(r"\*\*\[([A-Z]{2,4}-[A-Z]{0,2}\d+)\]\*\*", text[:text.index("## Appendix C")]))
    missing = defined - set(load_rule_map()["rules"])
    assert missing == KNOWN_UNTRACED, f"rule ids without an Appendix C.1 row: {sorted(missing)}"


# --- P1-16: MET-11 modality match (advisory, three SDKs) -----------------------------------------------------


def test_modality_match_is_a_warning_never_a_reject():
    from fidetype.conformance import check_file

    vdir = KIT.parent / "v0.1"
    want = {"V93": True, "V94": True, "V95": False, "V96": True}
    for vid, warns in want.items():
        f = next(vdir.glob(f"{vid.lower()}-*"))
        rep = check_file(f)
        r = next(x for x in rep.results if x.check_id == "NTS-MODALITY-MATCH")
        assert (r.outcome == "warn") is warns, (vid, r.outcome, r.message)
        assert rep.passes("core"), vid
    # The rule map traces the check to MET-11, and a finding names MET-11 only.
    assert load_rule_map()["checks"]["NTS-MODALITY-MATCH"] == ["MET-11"]
    tr = NC.conform_file(KIT / "v0.1" / "k32-modality-mismatch.jsonl")
    w = [r for r in tr.warns if r.check == "NTS-MODALITY-MATCH"]
    assert len(w) == 1 and w[0].rules == ["MET-11"] and "emg.placement" in w[0].message


@pytest.mark.parametrize("meta, status", [
    ({"device.modality": "emg", "emg.placement": "wrist"}, "pass"),
    ({"device.modality": "opm-meg", "meg.sensor_types": ["magnetometer"]}, "pass"),
    ({"device.modality": "ecog", "implant.areas": ["M1"]}, "pass"),
    ({"device.modality": "intracortical", "emg.placement": "wrist"}, "fail"),
    ({"device.modality": "other", "meg.sensor_types": ["magnetometer"]}, "fail"),
    ({"emg.placement": "wrist"}, "skip"),  # no device.modality: MET-11 cannot be checked
    ({"device.modality": "ultrasound", "emg.placement": "wrist"}, "skip"),  # a value of a newer minor version
    ({"device.modality": "eeg", "acme.gain": 2}, "skip"),  # no modality keys
])
def test_modality_match_rules(tmp_path, meta, status):
    from fidetype.conformance.checks import c_modality_match
    from fidetype.conformance.io import read_raw

    lines = (KIT / "v0.1" / "k01-text-stream.jsonl").read_text(encoding="utf-8").splitlines()
    hdr = json.loads(lines[0])
    hdr["meta"] = meta
    f = tmp_path / "s.jsonl"
    f.write_text("\n".join([json.dumps(hdr), *lines[1:]]) + "\n", encoding="utf-8")
    assert c_modality_match(read_raw(f))[0] == status


# --- P7-02: finer rule mapping -----------------------------------------------------------------------------


def test_broad_checks_name_the_rule_of_the_finding():
    tr = NC.conform_file(KIT / "fep-0002" / "k27-lsl-channel-count.json")
    by = {r.check: r.rules for r in tr.fails}
    assert by["FEP2-CONSUME"] == ["LSL-F2"]  # P7-01 listed all 17 rules of FEP2-CONSUME
    assert by["FEP2-FRAMES"] == ["LSL-F2", "LSL-F3"]
    assert rules_for("FEP1-TD-FORMAT", "line 1: a COMMIT with shown needs at least one text (rule 8)") == ["TD-8"]
    assert rules_for("FEP5-SAFETY", "line 2: motion after a stop without a new engagement (rule 5)") == ["CTL-S5"]
    assert rules_for("FEP5-CONTROL", "line 3: id must be a string") == ["CTL-4"]
    assert rules_for("FEP3-SAFETY", "line 1: irreversible COMMIT without confirmation_of (rule 4)") == ["INT-S4"]
    assert len(rules_for("FEP2-CONSUME", "no pattern matches this")) == 19  # unknown message: the full list (amendment 5: + LSL-C7, LSL-C8)


def test_refine_table_is_valid_and_covers_the_vectors():
    from fidetype.conformance.rules import REFINE

    rm = load_rule_map()
    assert rm["refine"] == {c: [[p, r] for p, r in pats] for c, pats in sorted(REFINE.items())}
    for c, pats in REFINE.items():
        assert c in rm["checks"], c
        for _, rules in pats:
            for r in rules:
                assert "{1}" in r or r in rm["rules"], (c, r)
    # Every broad finding of every golden vector and kit file is narrowed, except the one listed here.
    known_broad = {("I07", "FEP3-DECL")}  # the declaration is not an object: all of INT-D1 ... INT-D4 apply
    broad = set()
    for m in KIT.parent.glob("*/manifest.json"):
        for v in json.loads(m.read_text(encoding="utf-8"))["vectors"]:
            for r in NC.conform_file(m.parent / v["file"], "provenance").results:
                if r.outcome != "pass" and r.check in REFINE and len(r.rules) > 3 and r.rules == rm["checks"][r.check]:
                    broad.add((v["id"], r.check))
    assert broad == known_broad


# --- P7-02: implementation levels --------------------------------------------------------------------------


def test_levels_json_is_up_to_date_and_places_every_rule():
    from fidetype.conformance.levels import level_rules, levels_path, render_levels

    assert levels_path().read_text(encoding="utf-8").replace("\r\n", "\n") == render_levels(), \
        "spec/conformance/levels.json is stale: run nts-conform levels --write"
    r = level_rules()
    assert r["unplaced"] == [] and r["process"] == ["FEP-1"]
    assert "MET-11" in r["core"] and "CNF-3" not in r["core"] and {"CNF-3", "CNF-4"} <= set(r["trust-ready"]["adds"])
    assert "INT-S4" in r["trust-ready"]["adds"] and "LSL-F2" in r["bindings"]["nts-lsl/0.1"]
    assert "HYP-1" in r["full"]["text"] and "INT-E2" in r["full"]["intent"] and "CTL-4" in r["full"]["control"]


def test_kit_stream_levels_match_the_checker():
    from fidetype.conformance.io import load_stream

    for e in load_index()["entries"]:
        if not e.get("stream_level"):
            assert e["verdict"] == "reject" or e["wire_form"] not in ("jsonl-stream", "npz"), e["id"]
            continue
        assert NC.conform_file(KIT / e["path"]).stream_level == e["stream_level"], e["id"]
        if e["profile"] == "v0.1":
            assert load_stream(KIT / e["path"]).level == e["stream_level"], e["id"]
    levels = {e["id"]: e.get("stream_level") for e in load_index()["entries"]}
    assert (levels["K33"], levels["K34"], levels["K35"], levels["K36"]) == ("core", "trust-ready", "core", "core")


def test_reference_consumer_level_is_trust_ready():
    rep = NC.run_kit()
    lv = rep["level"]
    assert lv["level"] == "trust-ready" and lv["levels"] == {"core": True, "full": True, "trust-ready": True}
    assert lv["bindings"] == {"nts-lsl/0.1": True, "nts-ws/0.1": True}
    assert rep["kit_version"] == "0.2.0" and rep["spec"] == "NTS 1.0 RC4 (draft)"


def _verdict_only(path: Path, profile: str) -> None:
    if NC.conform_file(path).fails:
        raise ValueError("rejected")


def _with_level(path: Path, profile: str, level: str = "core") -> None:
    tr = NC.conform_file(path)
    if tr.fails:
        raise ValueError("rejected")
    order = ("core", "trust-ready", "provenance")
    if tr.form in ("jsonl-stream", "npz") and order.index(tr.stream_level) < order.index(level):
        raise ValueError(f"below {level}")


def test_consumer_level_with_and_without_stream_levels(tmp_path, monkeypatch):
    mod = type(sys)("kit_level_mod")
    mod.verdict_only, mod.with_level = _verdict_only, _with_level
    monkeypatch.setitem(sys.modules, "kit_level_mod", mod)
    r1 = NC.run_kit(validator=NC._impl_validator("kit_level_mod:verdict_only"))
    assert r1["level"]["level"] == "full" and r1["ok"]
    assert "does not report stream levels" in " ".join(r1["level"]["why_not_higher"])
    r2 = NC.run_kit(validator=NC._impl_validator("kit_level_mod:with_level"))
    assert r2["level"]["level"] == "trust-ready" and r2["ok"]
    # Claim only the text profile: the intent and control entries do not count.
    v = {e["id"]: e["expect"] for e in load_index()["entries"]}
    v["K20"] = "accept"  # a wrong verdict on an intent entry
    r3 = NC.run_kit(verdicts=v, claim=["text"])
    assert r3["level"]["level"] == "full" and not r3["ok"]
    assert NC.run_kit(verdicts=v)["level"]["level"] == "core"
    v["K08"] = "accept"  # a wrong verdict on a Core entry
    assert NC.run_kit(verdicts=v)["level"]["level"] is None
    # A verdicts file with stream levels.
    vl = {e["id"]: ({"verdict": e["expect"], "level": e["stream_level"]} if e.get("stream_level") else e["expect"])
          for e in load_index()["entries"]}
    f = tmp_path / "v.json"
    f.write_text(json.dumps(vl), encoding="utf-8")
    verdicts, levels = NC._verdicts_file(str(f))
    assert NC.run_kit(verdicts=verdicts, levels=levels)["level"]["level"] == "trust-ready"
    levels["K34"] = "provenance"
    r5 = NC.run_kit(verdicts=verdicts, levels=levels)
    assert r5["level"]["level"] == "full" and "K34" in " ".join(r5["level"]["why_not_higher"])


def test_producer_levels():
    def lv(*paths, claim=None):
        return NC.build_report([NC.conform_file(KIT / p) for p in paths], "core", claim)["producer"]

    assert lv("v0.1/k03-frames.npz")["level"] == "core"  # NPZ carries only the frame core
    assert lv("v0.1/k01-text-stream.jsonl")["level"] == "trust-ready"  # hypothesis + stream level provenance
    a = lv("v0.1/k01-text-stream.jsonl", "v0.1/k34-trust-ready-no-provenance.jsonl")
    assert a["level"] == "full" and "k34" in " ".join(a["why_not_higher"])
    b = lv("v0.1/k01-text-stream.jsonl", claim=["text", "intent"])
    assert b["level"] == "core" and "intent" in " ".join(b["why_not_higher"])
    c = lv("v0.1/k01-text-stream.jsonl", "fep-0003/k19-intent-stream.jsonl", "fep-0005/k25-control-decision-log.jsonl")
    assert c["level"] == "trust-ready" and c["covered"] == ["text", "intent", "control"]
    assert lv("fep-0001/k16-text-decision-log.jsonl")["level"] is None  # no input stream
    assert lv("v0.1/k01-text-stream.jsonl", "v0.1/k08-unnormalised-frame.jsonl")["level"] is None
    assert lv("v0.1/k01-text-stream.jsonl", "fep-0002/k26-lsl-capture.json")["bindings"] == ["nts-lsl/0.1"]


def test_cli_levels_and_require_level(capsys):
    assert NC.main(["levels"]) == 0
    assert "NTS Trust-ready" in capsys.readouterr().out
    assert NC.main(["levels", "--check"]) == 0
    capsys.readouterr()
    k01, k03 = str(KIT / "v0.1" / "k01-text-stream.jsonl"), str(KIT / "v0.1" / "k03-frames.npz")
    assert NC.main(["check", k01, "--require-level", "trust-ready"]) == 0
    assert "[producer level: NTS Trust-ready" in capsys.readouterr().out
    assert NC.main(["check", k03, "--require-level", "full"]) == 1
    assert NC.main(["check", k03, "--require-level", "core"]) == 0
    assert "stream level provenance" in capsys.readouterr().out
    assert NC.main(["kit", "--require-level", "trust-ready"]) == 0
    assert "[consumer level: NTS Trust-ready" in capsys.readouterr().out


# --- P7-02: self-certification list --------------------------------------------------------------------------


def test_certified_list_matches_its_evidence(capsys):
    from fidetype.conformance.certified import check_certified, load_certified

    assert check_certified() == []
    doc = load_certified()
    ids = {e["id"]: e for e in doc["entries"]}
    for sdk in ("fidetype-python", "fidetype-typescript", "fidetype-rust"):
        assert ids[sdk]["class"] == "consumer" and ids[sdk]["level"] == "trust-ready", sdk
    assert all(e["repository"] == "https://github.com/zhangzibo/fidetype" for e in doc["entries"])  # ours only
    assert NC.main(["certified", "--check"]) == 0
    capsys.readouterr()


def test_certified_check_finds_a_wrong_claim(tmp_path):
    import shutil

    from fidetype.conformance.certified import certified_path, check_certified, load_certified

    shutil.copytree(certified_path().parent / "certified", tmp_path / "certified")
    doc = load_certified()
    e = next(x for x in doc["entries"] if x["class"] == "producer" and x["level"] == "core")
    e["level"], e["level_title"] = "trust-ready", "NTS Trust-ready"
    doc["entries"][1]["kit_version"] = "9.9.9"
    p = tmp_path / "certified.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    probs = check_certified(p)
    assert any("does not reach NTS Trust-ready" in x for x in probs)
    assert any("kit_version" in x for x in probs)
