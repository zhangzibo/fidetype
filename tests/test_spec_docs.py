"""Tests of the spec reference generator and agreement check (tools/spec/specdocs.py).

Each check must pass on the real repository and must fail on a seeded fault. The semantic-convention
part needs PyYAML (those tests skip without it); the CI job "semconv" runs them with PyYAML.
"""

from __future__ import annotations

import copy
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("specdocs_tool", ROOT / "tools" / "spec" / "specdocs.py")
sd = importlib.util.module_from_spec(_spec)
sys.modules["specdocs_tool"] = sd
_spec.loader.exec_module(sd)


@pytest.fixture(scope="module")
def base_ps():
    return sd.load_proto()


@pytest.fixture
def ps(base_ps):
    return copy.deepcopy(base_ps)


@pytest.fixture(scope="module")
def spec_text():
    return sd.current_spec().read_text(encoding="utf-8")


def make_spec(text: str) -> "sd.Spec":
    return sd.Spec(text, sd.current_spec())


@pytest.fixture
def pages(tmp_path):
    out = {}
    for key, path in sd.PAGES.items():
        dst = tmp_path / path.name
        shutil.copy(path, dst)
        out[key] = dst
    return out


@pytest.fixture(scope="module")
def semconv():
    pytest.importorskip("yaml")
    sc = sd.load_semconv_module()
    return sc, sc.load()


def has(errs, *needles):
    return any(all(n in e for n in needles) for e in errs)


# --- the real repository ---------------------------------------------------------------------


def test_real_repository_passes():
    errs, _ = sd.run_checks()
    assert errs == []


def test_regions_up_to_date_and_idempotent(base_ps, spec_text):
    sc = sd.load_semconv_module()
    reg = sc.load() if sc else None
    assert sd.generate(False, ps=base_ps, spec=make_spec(spec_text), sc=sc, reg=reg) == []


def test_every_message_and_enum_is_mapped(base_ps):
    assert set(base_ps.messages) == set(sd.MESSAGES)
    assert set(base_ps.enums) == set(sd.ENUMS)


# --- 1. docs ----------------------------------------------------------------------------------


def test_field_without_comment_fails(ps):
    next(f for f in ps.messages["Header"].fields if f.name == "source").comment = ""
    assert has(sd.check_docs(ps), "Header.source", "no doc comment")


def test_message_and_enum_without_comment_fail(ps):
    ps.messages["Frame"].comment = ""
    ps.enums["VocabType"].comment = ""
    errs = sd.check_docs(ps)
    assert has(errs, "message Frame") and has(errs, "enumeration VocabType")


def test_inline_fields_need_no_comment(base_ps):
    assert not has(sd.check_docs(base_ps), ".ext ") and not has(sd.check_docs(base_ps), ".timing ")


# --- 2. prose ---------------------------------------------------------------------------------


def test_field_missing_from_spec_fails(ps, spec_text):
    ps.messages["Header"].fields.append(sd.Field("new_key", 15, "string", "optional", {}, "A new key."))
    assert has(sd.check_prose(ps, make_spec(spec_text)), "Header.new_key", "not named")


@pytest.mark.parametrize("section,column,message", [
    ("4.7", "item field", "NBestItem"),
    ("4.7.2", "field", "NBestItem"),
    ("4.7", "span field", "Span"),
    ("5.2", "field", "Timing"),
    ("7.3.3", "candidate field", "IntentCandidate"),
    ("7.3.4", "field", "IntentFeedback"),
    ("7.3.5", "field", "TrustDecision"),
    ("7.4.3", "field", "Control"),
    ("7.4.4", "field", "ControlEnable"),
    ("7.4.5", "field", "TrustDecision"),
    ("8.2.6", "field", "Gap"),
])
def test_typed_section_rows(base_ps, spec_text, section, column, message):
    fields = sd.json_fields(base_ps.messages[message])
    if message == "NBestItem":
        fields = [f for f in fields if (f.name in {"text", "score", "spans"}) == (section == "4.7")]
    if message == "TrustDecision":
        profile = "intent" if section == "7.3.5" else "control"
        fields = [f for f in fields if f.options.get("json_profile") == profile]
    tables = make_spec(spec_text).tables(section, subsections=False)
    rows = [row for table in tables for row in table if column in row]
    assert sorted(row[column] for row in rows) == sorted(f"`{f.name}`" for f in fields)
    by_key = {row[column]: row for row in rows}

    # The proto's json_required option is unconditional. These cells describe
    # narrower obligations on the JSON producer in the applicable RC4 section.
    conditions = {
        ("IntentCandidate", "score"): "For `calibrated_prob`, `uncalibrated_prob`, `power` or `strength`",
        ("IntentFeedback", "intent"): "For `selected`",
        ("Control", "std"): "For decoder input with `uncertainty = std`",
        ("TrustDecision", "intent"): "For COMMIT",
        ("TrustDecision", "risk_class"): "For COMMIT (non-null)",
        ("TrustDecision", "offered"): "For OFFER",
        ("TrustDecision", "confirmation_of"): "For an irreversible COMMIT",
        ("TrustDecision", "undo_of"): "For an undo COMMIT",
        ("TrustDecision", "level"): "If `radius` is present",
    }
    required_on_profile = {"unit", "tick", "state", "velocity", "gain", "units", "v_max", "ttl_s", "engagement"}
    for f in fields:
        row = by_key[f"`{f.name}`"]
        if (message, f.name) == ("Control", "values"):
            # json_nullable on a repeated axis value permits a null element.
            # json_null_list on Control.absent permits the whole list to be null.
            assert f.label == "repeated" and f.type == "double" and f.options["json_nullable"]
            assert row["type"] == "list of `dims` numbers"
            assert "absent axis MAY have a null value" in row["description"]
        else:
            assert sd._compare_row(message, f, {"type": row["type"]}, base_ps) == []
        if message == "Gap":
            assert row["required on an lsl-g3 gap record"] == "Yes"
        else:
            required = f.options.get("json_required") or (message == "TrustDecision" and f.name in required_on_profile)
            assert row["required"] == conditions.get((message, f.name), "Yes" if required else "No")


def test_json_event_and_end_discriminators(base_ps, spec_text):
    spec = make_spec(spec_text)
    end = base_ps.messages["End"]
    assert sd.json_fields(end) == []
    for section, expected in [("4.1", "string"), ("4.4", f'`"{end.options["json_type"]}"`')]:
        rows, = spec.tables(section, subsections=False)
        assert [(row["field"], row["type"], row["required"]) for row in rows] == [("`type`", expected, "Yes")]


def test_type_disagreement_fails(base_ps, spec_text):
    bad = spec_text.replace("| `source` | non-empty string | No |", "| `source` | integer | No |", 1)
    assert bad != spec_text
    assert has(sd.check_prose(base_ps, make_spec(bad)), "Header.source", "spec type")


@pytest.mark.parametrize(("old", "new", "diagnostic"), [
    ("| Span field |", "| Item field |", "Span.char_start: missing field row"),
    ("| For `calibrated_prob`, `uncalibrated_prob`, `power` or `strength` |",
     "| Unless the semantics is `none` |", "IntentCandidate.score: expected conditional"),
    ("| For COMMIT (non-null) |", "| For COMMIT |", "TrustDecision.risk_class: expected conditional"),
    ("| For COMMIT | Intent id", "| Yes | Intent id", "TrustDecision.intent: expected conditional"),
    ("An absent axis MAY have a null value", "Every axis has a numeric value", "Control.values: expected nullable"),
    ("Required on an LSL-G3 gap record", "Required", "Gap.stream: expected required on an lsl-g3 gap record"),
    ("| `ws_t_sent` | number | Optional", "| `ws_t_sent` | string | Optional", "Binding.ws_t_sent: spec type"),
    ("| `lsl_t` | number | On marker output", "| `lsl_t` | number | Optional", "Binding.lsl_t: expected producer"),
    ("| `ws_seq` | integer ≥ 1 | After", "| `ws_seq` | integer ≥ 0 | After", "Binding.ws_seq: expected"),
    ("| `adapter.name`, `adapter.version` | string", "| `adapter.name` | string", "record member 'adapter.version'"),
    ("| `resume` | boolean | Optional header", "| `resume` | integer | Optional header", "record member 'resume'"),
    ("| `trigger_seq` | integer ≥ 1", "| `trigger_seq` | number", "record member 'trigger_seq'"),
    ("| `ws_subscribe.from_seq` | integer ≥ 1 | Optional", "| `ws_subscribe.from_seq` | integer ≥ 1 | Yes",
     "ws_subscribe.from_seq in 8.3.3"),
    ("| `ws_batch.events` | list of objects", "| `ws_batch.events` | object", "ws_batch.events in 8.3.3"),
])
def test_section_scoped_producer_and_event_tables(base_ps, spec_text, old, new, diagnostic):
    assert spec_text.count(old) == 1
    assert has(sd.check_prose(base_ps, make_spec(spec_text.replace(old, new))), diagnostic)


def test_standalone_check_rejects_feedback_type_change(tmp_path, spec_text):
    # Run the published command against a disposable checkout of its inputs.
    tool = Path("tools/spec/specdocs.py")
    doc = sd.current_spec().relative_to(ROOT)
    files = [tool, doc, Path("tools/proto/protoparse.py"), Path("tools/semconv/semconv.py")]
    files.extend(p.relative_to(ROOT) for p in sd.PROSE_DOCS)
    for path in files:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, tmp_path / path)
    for directory in ("spec/proto", "spec/reference", "spec/semconv"):
        shutil.copytree(ROOT / directory, tmp_path / directory)
    cmd = [sys.executable, "-IB", str(tool), "--check"]
    clean = subprocess.run(cmd, cwd=tmp_path, capture_output=True)
    assert clean.returncode == 0, clean.stderr
    old = "| `ref_unit` | integer ≥ 0 | Yes |"
    assert spec_text.count(old) == 1
    (tmp_path / doc).write_text(spec_text.replace(old, "| `ref_unit` | boolean | Yes |"), encoding="utf-8")
    changed = subprocess.run(cmd, cwd=tmp_path, capture_output=True)
    assert changed.returncode == 1
    assert b"IntentFeedback.ref_unit: spec type 'boolean'" in changed.stderr
    ack = next(line for line in spec_text.splitlines() if line.startswith("| `ws_ack.seq` |"))
    (tmp_path / doc).write_text(spec_text.replace(ack + "\n", ""), encoding="utf-8")
    missing = subprocess.run(cmd, cwd=tmp_path, capture_output=True)
    assert missing.returncode == 1
    assert b"ws_ack.seq in 8.3.3 needs type" in missing.stderr


@pytest.mark.parametrize(("old", "new", "field"), [
    ("non-empty string | No |", "non-empty string or integer | No |", "Header.source"),
    ("[min, max] | If", "[string, string] | If", "Decision.score_range"),
    ("list of k integers, list of k numbers", "list of k integers or strings, list of k numbers",
     "Frame.top_ids"),
    ("| `score` | number or null |", "| `score` | number or null or boolean |", "Pointer.score"),
    ("`relative` or `absolute` |", "`relative` or `absolute` or integer |", "Pointer.mode"),
])
def test_check_rejects_partial_type_matches(spec_text, tmp_path, monkeypatch, capsys, old, new, field):
    assert old in spec_text
    path = tmp_path / sd.current_spec().name
    path.write_text(spec_text.replace(old, new, 1), encoding="utf-8")
    monkeypatch.setattr(sd, "current_spec", lambda: path)
    assert sd.main(["--check"]) == 1
    assert has(capsys.readouterr().err.splitlines(), field, "spec type")


@pytest.mark.parametrize(("attribute", "value"), [("type", "string"), ("max_items", 3)])
def test_range_pair_checks_proto_element_type_and_length(ps, spec_text, attribute, value):
    f = next(f for f in ps.messages["Decision"].fields if f.name == "score_range")
    if attribute == "type":
        f.type = value
    else:
        f.options[attribute] = value
    assert has(sd.check_prose(ps, make_spec(spec_text)), "Decision.score_range", "spec type")


def test_check_rejects_row_in_wrong_message_even_when_prose_names_it(spec_text, tmp_path, monkeypatch, capsys):
    row = next(line for line in spec_text.splitlines() if line.startswith("| `source` | non-empty string"))
    other = "| `decoder_version` |"
    bad = spec_text.replace(row, "The header may carry `source`.").replace(other, row + "\n" + other, 1)
    path = tmp_path / sd.current_spec().name
    path.write_text(bad, encoding="utf-8")
    monkeypatch.setattr(sd, "current_spec", lambda: path)
    assert sd.main(["--check"]) == 1
    errors = capsys.readouterr().err
    assert "Header.source: missing field row" in errors
    assert "field 'source' in spec table 4.7.3 has no matching proto field" in errors


@pytest.mark.parametrize(("old", "new", "diagnostic"), [
    ("| `intents[].label`", "| `other[].label`", "IntentSpec.label: missing field row"),
    ("| `vocab` | list of V strings", "| `vocab` | list of V integers", "Header.vocab: spec type"),
    ("| `ws` | object | No |", "| `ws` | object | Yes |", "Header.ws: spec says required"),
    ('| `type` | `"frame"`', '| `type` | `"header"`', "Frame.type: spec table"),
    ("| `decoder_version` | string | No |", "| `decoder_version` | string | Maybe |",
     "DecodeDeclaration.decoder_version: unknown required"),
])
def test_table_field_agreement(base_ps, spec_text, old, new, diagnostic):
    assert old in spec_text
    assert has(sd.check_prose(base_ps, make_spec(spec_text.replace(old, new, 1))), diagnostic)


def test_child_section_cannot_supply_missing_parent_row(base_ps, spec_text):
    row = next(line for line in make_spec(spec_text).section("4.7", subsections=False)
               if line.startswith("| `decode_declaration` |"))
    parent, child = spec_text.split("### 4.7 `hypothesis`", 1)
    child = child.replace(row, "", 1).replace("| `decoder_version`", row + "\n| `decoder_version`", 1)
    errs = sd.check_prose(base_ps, make_spec(parent + "### 4.7 `hypothesis`" + child))
    assert has(errs, "Hypothesis.decode_declaration", "missing field row")
    assert has(errs, "'decode_declaration' in spec table 4.7.3", "no matching proto field")


def test_duplicate_grouped_field_and_referenced_type(ps, spec_text):
    row = "| `vocab_id`, `vocab_version` | string, or null | No |"
    assert row in spec_text
    bad = spec_text.replace(row, row + "\n| `vocab_version` | number | No |", 1)
    next(f for f in ps.messages["Pointer"].fields if f.name == "score").type = "string"
    errs = sd.check_prose(ps, make_spec(bad))
    assert has(errs, "duplicate field 'vocab_version' in spec table 3.1")
    assert has(errs, "Pointer.score:", "spec type")


def test_required_disagreement_fails(base_ps, spec_text):
    bad = spec_text.replace("| `is_final` | boolean | Yes | `false`: a provisional preview |",
                            "| `is_final` | boolean | No | `false`: a provisional preview |", 1)
    assert bad != spec_text
    assert has(sd.check_prose(base_ps, make_spec(bad)), "TrustDecision.is_final", "required")


def test_null_disagreement_fails(base_ps, spec_text):
    bad = spec_text.replace("| `config_id` | string or null | No |", "| `config_id` | string | No |", 1)
    assert bad != spec_text
    assert has(sd.check_prose(base_ps, make_spec(bad)), "TrustDecision.config_id", "null")


def test_inline_enum_values_disagreement_fails(base_ps, spec_text):
    bad = spec_text.replace("| `profile` | `text` (default), `intent`, `control` |", "| `profile` | `text` (default), `intent` |", 1)
    assert bad != spec_text
    assert has(sd.check_prose(base_ps, make_spec(bad)), "TrustDecision.profile", "values")


def test_registry_row_disagreement_fails(base_ps, spec_text):
    bad = spec_text.replace("| `pointer.mode` | `relative`, `absolute` |", "| `pointer.mode` | `relative`, `absolute`, `polar` |", 1)
    assert bad != spec_text
    assert has(sd.check_prose(base_ps, make_spec(bad)), "PointerMode", "registry values")


def test_proto_enum_value_missing_from_spec_fails(ps, spec_text):
    ps.enums["PointerMode"].values.append(sd.EnumValue("POINTER_MODE_POLAR", 3, {"json_value": "polar"}, ""))
    errs = sd.check_prose(ps, make_spec(spec_text))
    assert has(errs, "'polar'", "PointerMode")


def test_unmapped_message_fails(ps, spec_text):
    ps.messages["Extra"] = sd.Message("Extra", "core.proto", "An extra message.")
    assert has(sd.check_prose(ps, make_spec(spec_text)), "Extra", "MESSAGES")


def test_backticked_null_value_is_not_a_null_type(base_ps, spec_text):
    # `null` is an intent role value in table 7.3.2, not "or null"
    assert not has(sd.check_prose(base_ps, make_spec(spec_text)), "IntentSpec.role")


# --- 4. regions -------------------------------------------------------------------------------


def _check(ps, spec_text, pages):
    sc = sd.load_semconv_module()
    return sd.check_regions(ps, make_spec(spec_text), sc, sc.load() if sc else None, pages)


def test_regions_pass_on_copies(base_ps, spec_text, pages):
    assert _check(base_ps, spec_text, pages) == []


def test_stale_region_fails(base_ps, spec_text, pages):
    p = pages["data-model"]
    t = p.read_text(encoding="utf-8")
    p.write_text(t.replace("| `t` | number | Yes | `1` `double` | Frame time", "| `t` | string | Yes | `1` `double` | Frame time", 1),
                 encoding="utf-8")
    assert has(_check(base_ps, spec_text, pages), "message:Frame", "stale")


def test_missing_region_fails_and_generator_adds_stub(base_ps, spec_text, pages):
    p = pages["enumerations"]
    t = p.read_text(encoding="utf-8")
    start = t.index(sd.begin_marker("enum:PointerMode"))
    end = t.index(sd.end_marker("enum:PointerMode")) + len(sd.end_marker("enum:PointerMode"))
    p.write_text(t[:start] + t[end:], encoding="utf-8")
    assert has(_check(base_ps, spec_text, pages), "no region enum:PointerMode")
    sc = sd.load_semconv_module()
    sd.generate(True, ps=base_ps, spec=make_spec(spec_text), sc=sc, reg=sc.load() if sc else None, pages=pages)
    errs = _check(base_ps, spec_text, pages)
    assert not has(errs, "no region enum:PointerMode")
    assert has(errs, "placeholder", "enum:PointerMode")


def test_region_without_prose_fails(base_ps, spec_text, pages):
    p = pages["data-model"]
    t = p.read_text(encoding="utf-8")
    prose = "One control update (a tick): one value per axis, with optional uncertainty.\n"
    assert prose in t
    p.write_text(t.replace(prose, ""), encoding="utf-8")
    assert has(_check(base_ps, spec_text, pages), "message:Control", "no prose")


def test_region_right_after_another_region_has_no_prose(base_ps, spec_text, pages):
    """The body of an earlier region is not prose (before the fix the check walked back over it and passed)."""
    p = pages["data-model"]
    t = p.read_text(encoding="utf-8")
    cut = ("\n### UnknownEvent\n\nAn event whose type this version does not define: a namespaced custom type, or a type "
           "of a later minor version. It exists only in the binary form. In JSON it is the object itself.\n")
    assert cut in t
    p.write_text(t.replace(cut, ""), encoding="utf-8")
    errs = _check(base_ps, spec_text, pages)
    assert has(errs, "message:UnknownEvent", "no prose")
    assert not has(errs, "message:Event", "no prose")


def test_internal_code_in_lower_case_fails(base_ps, spec_text, pages):
    p = pages["enumerations"]
    p.write_text(p.read_text(encoding="utf-8") + "\nSee p5-35, g-12 and TCFG-ABCDEF12.\n", encoding="utf-8")
    errs = _check(base_ps, spec_text, pages)
    assert has(errs, "roadmap task code", "p5-35") and has(errs, "gap id", "g-12")
    assert has(errs, "calibration-run id", "TCFG-ABCDEF12")


def test_duplicate_and_unknown_regions_fail(base_ps, spec_text, pages):
    p = pages["index"]
    extra = ["", sd.begin_marker("message:Frame"), sd.end_marker("message:Frame"),
             sd.begin_marker("message:Nope"), sd.end_marker("message:Nope"), ""]
    p.write_text(p.read_text(encoding="utf-8") + "\n".join(extra), encoding="utf-8")
    errs = _check(base_ps, spec_text, pages)
    assert has(errs, "message:Frame", "again") and has(errs, "unknown region message:Nope")


def test_internal_code_on_page_fails(base_ps, spec_text, pages):
    p = pages["enumerations"]
    p.write_text(p.read_text(encoding="utf-8") + "\nSee roadmap P1-06 and gap 12.\n", encoding="utf-8")
    errs = _check(base_ps, spec_text, pages)
    assert has(errs, "roadmap task code") and has(errs, "gap number")


def test_markers_in_code_blocks_are_examples():
    text = "```markdown\n" + sd.begin_marker("message:Header") + "\nx\n" + sd.end_marker("message:Header") + "\n```\n"
    regions, errs = sd.parse_regions(text)
    assert regions == [] and errs == []


def test_unbalanced_markers_fail():
    _, errs = sd.parse_regions(sd.begin_marker("message:Header") + "\n")
    assert has(errs, "no END marker")


def test_fill_keeps_prose():
    text = "# T\n\nProse.\n\n" + sd.begin_marker("enum:X") + "\nold\n" + sd.end_marker("enum:X") + "\n\nMore prose.\n"
    out = sd.fill(text, {"enum:X": "new"})
    assert "Prose." in out and "More prose." in out and "\nnew\n" in out and "old" not in out


# --- 3. semconv (PyYAML) ----------------------------------------------------------------------


def test_semconv_real_repository(semconv, spec_text):
    sc, reg = semconv
    assert sd.check_semconv(sc, reg, make_spec(spec_text)) == []


def test_prose_key_not_in_registry_fails(semconv, spec_text, tmp_path):
    sc, reg = semconv
    doc = tmp_path / "page.md"
    doc.write_text("Set `decoder.colour` and `input.not_a_key`.\n", encoding="utf-8")
    errs = sd.check_semconv(sc, reg, make_spec(spec_text), extra_docs=[doc])
    assert has(errs, "decoder.colour", "not in the registry")
    assert has(errs, "not_a_key", "trust_decision.input")


def test_ignore_marker_allows_counter_example(semconv, spec_text, tmp_path):
    sc, reg = semconv
    doc = tmp_path / "page.md"
    doc.write_text("Not `device.board_id`.\n<!-- specdocs: not a registry key: device.board_id -->\n", encoding="utf-8")
    assert sd.check_semconv(sc, reg, make_spec(spec_text), extra_docs=[doc]) == []


def test_registry_key_missing_from_spec_fails(semconv, spec_text):
    sc, reg = semconv
    reg = copy.deepcopy(reg)
    reg.attributes.append({**reg.attributes[0], "key": "device.colour"})
    assert has(sd.check_semconv(sc, reg, make_spec(spec_text), extra_docs=[]), "device.colour")


def test_reference_readme_agrees_with_the_proto_status():
    """The proto files are an informative draft (spec/proto/README.md); the reference index must not call them normative."""
    ref = (ROOT / "spec" / "reference" / "README.md").read_text(encoding="utf-8")
    proto = (ROOT / "spec" / "proto" / "README.md").read_text(encoding="utf-8")
    status = next(line for line in proto.splitlines() if line.startswith("| **Status**"))
    assert "Informative for [NTS 1.0 RC" in status
    assert "The written specification for the applicable version determines conformance" in status
    row = next(line for line in ref.splitlines() if line.startswith("| Machine-readable sources"))
    assert "Proto and registry: yes" not in row and "informative draft" in row
    assert "1.0 Stable" in ref and "The proto files are the source of the field names" not in ref
