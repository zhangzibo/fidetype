#!/usr/bin/env python3
"""NTS spec reference: generator of the reference tables and the prose / proto / semconv agreement check.

    python tools/spec/specdocs.py                    # fill every generated region of spec/reference/*.md
    python tools/spec/specdocs.py --check            # all checks + regions up to date; exit 1 on an error
    python tools/spec/specdocs.py --check --require-semconv   # CI: fail if PyYAML is missing

Sources of truth:
- proto files    spec/proto/neuraltextstream/v1/*.proto  (messages, fields, enumerations)
- registry       spec/semconv/manifest.yaml + attributes/*.yaml  (semantic-convention keys; needs PyYAML)
- prose          the current release candidate spec/nts-1.0-rcN.md (normative text and field tables)
                 and the human-written text of spec/reference/*.md

The reference pages hold human prose and generated regions. A region is

    <!-- BEGIN GENERATED message:Header (tools/spec/specdocs.py; do not edit) -->
    ...
    <!-- END GENERATED message:Header -->

The generator rewrites only the text between the two markers. Region ids: message:<Name>, enum:<Name>,
semconv:<container>[/<namespace>], summary:messages, summary:enums, summary:semconv.

The check fails when:
 1. docs     a message, field or enumeration of the proto files has no doc comment (the comment is the
             description column of the reference tables);
 2. prose    a proto field (JSON name) or an enumeration value is not in the spec section that defines
             it; a message field table has missing, unknown or duplicate rows, or disagrees on type,
             "required" or "null" with the proto file;
             an enumeration row of spec 12.3 or an event-type row of 12.1 lists other values;
 3. semconv  a key of a reserved namespace in the prose is not in the registry; a registry key is not in
             the spec text; the spec key tables disagree with the registry (tools/semconv/semconv.py);
 4. regions  a message, enumeration or registry group has no region (or two); a region has no prose
             before it in its section; a region is stale; a reference page holds an internal project code.

Standard library only, except PyYAML for the semantic-convention part (skipped without it unless
--require-semconv). It reuses the proto parser of tools/proto and the registry loader of tools/semconv.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "proto"))
from protoparse import Enum, EnumValue, Field, Message, ProtoSet, parse_dir  # noqa: E402,F401

PROTO_DIR = ROOT / "spec" / "proto" / "neuraltextstream" / "v1"
REF_DIR = ROOT / "spec" / "reference"
PAGES = {
    "index": REF_DIR / "README.md",
    "data-model": REF_DIR / "data-model.md",
    "enumerations": REF_DIR / "enumerations.md",
    "semantic-conventions": REF_DIR / "semantic-conventions.md",
}
#: Pages whose prose is scanned for semantic-convention keys (besides the spec and the reference pages).
PROSE_DOCS = [ROOT / "docs" / "semconv.md", ROOT / "docs" / "provenance-and-privacy.md", ROOT / "spec" / "README.md"]
TOOL = "tools/spec/specdocs.py"

# --- where the spec defines each message and enumeration ------------------------------------
# Message -> (spec sections that define its fields, row prefix in the field table, page section heading).
# The first section is the one the reference links to. A field must be named (in backticks) in one of
# the sections (with subsections); a table row of these sections gives its type.


@dataclass(frozen=True)
class Where:
    sections: tuple[str, ...]
    prefix: str = ""


MESSAGES: dict[str, Where] = {
    "Event": Where(("12.1",)),
    "UnknownEvent": Where(("11.4", "4.1", "12.1")),
    "Header": Where(("3.1",)),
    "Frame": Where(("4.2",)),
    "SegmentEnd": Where(("4.3",)),
    "End": Where(("4.4",)),
    "SignalQuality": Where(("4.5",)),
    "Decision": Where(("4.6",)),
    "Gap": Where(("8.2.6",)),
    "Timing": Where(("5.2",)),
    "Binding": Where(("8.2", "8.3", "5.4")),
    "Hypothesis": Where(("4.7",)),
    "NBestItem": Where(("4.7.2", "4.7")),
    "Span": Where(("4.7",)),
    "DecodeDeclaration": Where(("4.7.3",)),
    "IntentDeclaration": Where(("7.3.2",)),
    "IntentSpec": Where(("7.3.2",), "intents[]."),
    "Intent": Where(("7.3.3",)),
    "IntentCandidate": Where(("7.3.3",)),
    "IntentFeedback": Where(("7.3.4",)),
    "ControlDeclaration": Where(("7.4.2",)),
    "Control": Where(("7.4.3",)),
    "ControlEnable": Where(("7.4.4",)),
    "Pointer": Where(("4.8",)),
    "TrustDecision": Where(("6.1", "7.3.5", "7.4.5")),
}

#: Proto fields that have no JSON key of their own (documented by the mapping, not by a spec table).
PROTO_ONLY = {("UnknownEvent", "body"): "the other keys of the JSON object"}

# Binding maps the flat JSON extension keys only. Its Struct fields have open contents.
BINDING_SCOPES = {
    "ws_t_sent": ("5.4", "Optional"), "ws_t_recv": ("5.4", "Optional"),
    "lsl_t": ("8.2.5", "On marker output"), "t_source": ("8.2.5", "On JSON frame output from the events stream"),
    "lsl_clamped": ("8.2.5", "Optional"), "lsl_dropped_before": ("8.2.5", "Optional"),
    "lsl": ("8.2.7", "Optional"), "ws": ("8.3.4", "Optional"),
    "ws_seq": ("8.3.4", "After the ingest header and on decision-channel output"),
}
# Struct does not constrain member types. These inventories describe documented
# producer output in the named context, never the set of accepted input keys.
RECORD_MEMBERS = {
    "8.2.7": {
        "object": ("stream", "events_stream", "adapter", "utterance"),
        "string": ("lsl.stream.name", "lsl.stream.type", "lsl.stream.source_id", "lsl.stream.uid", "lsl.stream.channel_format",
                   "clock", "values", "binding", "event_clock", "adapter.name", "adapter.version"),
        "integer": ("lsl.stream.channel_count",),
        "number": ("lsl.stream.nominal_srate", "t_trigger", "e2e_latency_s"),
        "list of objects": ("streams",),
        "number or null": ("time_correction_s", "spread_s"),
        "integer ≥ 0": ("updates", "failures", "reconnects", "utterance.frames", "utterance.gaps",
                        "utterance.clamped", "utterance.dropped_out_of_order"),
    },
    "8.3.4": {"string": ("binding", "stream_id"), "boolean": ("resume",)},
    "8.3.8": {
        "string": ("stream_id", "binding"), "integer ≥ 1": ("trigger_seq",),
        "number": ("server_latency_s", "e2e_latency_s", "t_emit"), "object": ("utterance",),
        "integer ≥ 0": ("utterance.frames", "utterance.gaps"),
    },
}
TABLE_WITH_TYPE_ROW = {"Header", "Frame", "SegmentEnd", "End", "TrustDecision"}

# Control messages belong to the WebSocket binding, outside the Event oneof.
# The second element scopes presence to the sender and the applicable role.
WS_CONTROL_ROWS = {
    ("string", "Every control message"): ("type",),
    ("string", "Every welcome"): ("ws_welcome.binding", "ws_welcome.role"),
    ("integer ≥ 0", "Ingest or decisions"): ("ws_welcome.seq",),
    ("string", "Ingest"): ("ws_welcome.stream_id",),
    ("boolean", "Ingest"): ("ws_welcome.resumed",),
    ("integer", "Ingest"): ("ws_welcome.ack_every", "ws_welcome.window"),
    ("string", "Decisions service"): ("ws_welcome.spec", "ws_welcome.config_id"),
    ("integer ≥ 1", "Decisions"): ("ws_welcome.first_available",),
    ("integer ≥ 0", "Decisions replay request"): ("ws_welcome.replayed",),
    ("integer ≥ 0", "Requested history lost"): ("ws_welcome.missed",),
    ("string", "Acknowledgement"): ("ws_ack.stream_id",),
    ("integer ≥ 0", "Acknowledgement"): ("ws_ack.seq",),
    ("string", "Error"): ("ws_error.code", "ws_error.detail"),
    ("list of objects", "Batch"): ("ws_batch.events",),
    ("string", "Authentication message"): ("ws_auth.token",),
    ("string", "Optional"): ("ws_subscribe.binding", "ws_subscribe.stream_id"),
    ("integer ≥ 1", "Optional"): ("ws_subscribe.from_seq",),
    ("list of strings", "Optional"): ("ws_subscribe.types",),
}


def _scope(message: str, field: Field) -> tuple[str, str]:
    if message == "Binding":
        return BINDING_SCOPES[field.name][0], "producer field"
    if message == "Span":
        return "4.7", "span field"
    if message == "NBestItem" and field.name in {"text", "score", "spans"}:
        return "4.7", "item field"
    if message == "IntentCandidate":
        return "7.3.3", "candidate field"
    if message == "TrustDecision" and field.options.get("json_profile"):
        return {"text": "6.1", "intent": "7.3.5", "control": "7.4.5"}[field.options["json_profile"]], "field"
    return MESSAGES[message].sections[0], "field"

# Enumeration -> (spec section, label of its row in spec 12.3 (12.2 for Profile), part of a "a / b / c" row).
ENUMS: dict[str, tuple[str, str, int]] = {
    "VocabType": ("3.2", "`vocab_type`", 0),
    "ClockDomain": ("5.3", "`clock_domain`", 0),
    "SegmentUnit": ("4.3", "`segment_end.unit`", 0),
    "SignalQualityUnit": ("4.5", "`signal_quality.unit`", 0),
    "ScoreSemantics": ("4.6", "`score_semantics`", 0),
    "PointerMode": ("4.8", "`pointer.mode`", 0),
    "Action": ("6.1", "`trust_decision.action`", 0),
    "Profile": ("7.1", "`trust_decision.profile` (12.2)", 0),
    "RiskClass": ("7.3.2", "Intent risk classes (`risk`, `risk_class`)", 0),
    "IntentRole": ("7.3.2", "Intent roles (`role`)", 0),
    "FeedbackOutcome": ("7.3.4", "Intent feedback outcomes", 0),
    "ConfirmedVia": ("7.3.5", "Intent `confirmed_via`", 0),
    "ControlQuantity": ("7.4.2", "Control `quantity` / `frame` / `uncertainty`", 0),
    "ControlFrame": ("7.4.2", "Control `quantity` / `frame` / `uncertainty`", 1),
    "Uncertainty": ("7.4.2", "Control `quantity` / `frame` / `uncertainty`", 2),
    "ControlUnits": ("7.4.2", "Control units", 0),
    "ControlSource": ("7.4.3", "`control.source`", 0),
    "EnableSource": ("7.4.4", "`control_enable.source`", 0),
    "ControlState": ("7.4.5", "Control `state`", 0),
}

#: Internal project codes that a public reference page must not show (same rules as tools/hygiene/wording.js).
INTERNAL = [
    (re.compile(r"\bP\d{1,2}-\d+[a-z]?\b", re.I), "roadmap task code"),
    (re.compile(r"\bgaps? (?:\d+|G-\d+)", re.I), "gap number"),
    (re.compile(r"\bG-\d+\b", re.I), "gap id"),
    (re.compile(r"\btcfg-[0-9a-f]{6,}", re.I), "calibration-run id"),
    (re.compile(r"\buser decisions?\b", re.I), '"user decision" text'),
]
PLACEHOLDER = "Describe this item in one or two sentences."

INT_TYPES = {"int32", "int64", "sint32", "sint64", "sfixed32", "sfixed64"}
UINT_TYPES = {"uint32", "uint64", "fixed32", "fixed64"}
NUM_TYPES = {"double", "float"}
STRUCT = "google.protobuf.Struct"


# --- spec text helpers ----------------------------------------------------------------------


def _rel(path: Path) -> str:
    """A path for messages: relative to the repository if it is inside it."""
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def current_spec() -> Path:
    """The newest NTS 1.0 release candidate (spec/nts-1.0-rcN.md, highest N), as the site build picks it."""
    rcs = [(int(m.group(1)), p) for p in (ROOT / "spec").glob("nts-1.0-rc*.md")
           if (m := re.fullmatch(r"nts-1\.0-rc(\d+)\.md", p.name))]
    if not rcs:
        raise FileNotFoundError("missing spec/nts-1.0-rcN.md")
    return max(rcs)[1]


def slug(heading: str) -> str:
    """GitHub heading anchor (same rules as tools/hygiene/links.js and tools/semconv/semconv.py)."""
    s = heading.strip().lower()
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[`*~]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s", "-", s)


_HEADING = re.compile(r"^(#{2,6})\s+(\d+(?:\.\d+)*)\.?\s+(.*?)\s*$")


class Spec:
    """The spec text, split into numbered sections (each with its subsections)."""

    def __init__(self, text: str, path: Path | None = None):
        self.text = text
        self.path = path
        self.lines = text.splitlines()
        self.heads: dict[str, tuple[int, int, str]] = {}  # number -> (line index, level, heading text)
        for i, line in enumerate(self.lines):
            m = _HEADING.match(line)
            if m and m.group(2) not in self.heads:
                self.heads[m.group(2)] = (i, len(m.group(1)), line.lstrip("#").strip())

    def section(self, number: str, *, subsections: bool = True) -> list[str]:
        """Lines of a section, optionally including its subsections."""
        if number not in self.heads:
            return []
        i, level, _ = self.heads[number]
        out = []
        for nxt in self.lines[i + 1:]:
            m = re.match(r"^(#{1,6})\s", nxt)
            if m and (not subsections or len(m.group(1)) <= level):
                break
            out.append(nxt)
        return out

    def anchor(self, number: str) -> str:
        return slug(self.heads[number][2]) if number in self.heads else ""

    def tables(self, number: str, *, subsections: bool = True) -> list[list[dict[str, str]]]:
        """Markdown tables of a section (with subsections), each row as {column header (lower case): cell}."""
        out, cur = [], []
        for line in self.section(number, subsections=subsections) + [""]:
            if line.startswith("|"):
                cur.append(_cells(line))
                continue
            if len(cur) >= 2:
                head = [h.lower().strip("* ") for h in cur[0]]
                out.append([dict(zip(head, r)) for r in cur[2:]])
            cur = []
        return out


def _cells(row: str) -> list[str]:
    cells, cur, tick = [], "", False
    for ch in row.strip().strip("|"):
        if ch == "`":
            tick = not tick
        if ch == "|" and not tick and not cur.endswith("\\"):
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def backtick_names(lines: list[str]) -> set[str]:
    """Every identifier that appears inside a backtick span (`a`, `{"char_start", ...}`, `intents[].id`)."""
    names: set[str] = set()
    for span in re.findall(r"`([^`\n]+)`", "\n".join(lines)):
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_\[\]./-]*", span):
            names.add(tok)
            names.update(re.split(r"[./]|\[\]\.?", tok))
    names.discard("")
    return names


def _split_top(text: str) -> list[str]:
    """Split at commas that are not inside brackets or backticks; an "or ..." part joins the part before."""
    out, depth, cur, tick = [], 0, "", False
    for ch in text:
        if ch == "`":
            tick = not tick
        elif ch in "[(" and not tick:
            depth += 1
        elif ch in "])" and not tick:
            depth -= 1
        if ch == "," and depth == 0 and not tick:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    merged: list[str] = []
    for p in out:
        if merged and re.match(r"^or\b", p):
            merged[-1] += ", " + p
        else:
            merged.append(p)
    return merged


# --- proto helpers --------------------------------------------------------------------------


def load_proto() -> ProtoSet:
    return parse_dir(PROTO_DIR)


def json_fields(m: Message) -> list[Field]:
    """Fields that are JSON keys of the object (inline groups and ext excluded)."""
    return [f for f in m.fields if not f.options.get("json_inline")]


def proto_kind(f: Field, ps: ProtoSet) -> str:
    if f.label == "repeated":
        return "list"
    if f.type in NUM_TYPES:
        return "number"
    if f.type in INT_TYPES or f.type in UINT_TYPES:
        return "integer"
    if f.type == "string":
        return "string"
    if f.type == "bool":
        return "boolean"
    if f.type in ps.enums:
        return "enum"
    return "object"


def enum_values(e: Enum) -> list[str]:
    return [v.options["json_value"] for v in e.values if "json_value" in v.options]


@dataclass(frozen=True)
class TableType:
    kind: str
    nullable: bool
    item_kind: str | None = None
    length: int | None = None


def _table_type(cell: str) -> TableType | None:
    """Parse an entire RC4 table type. A bare 'or null' suffix differs from the enum value `null`."""
    raw = cell.strip()
    expr = re.sub(r",? or null$", "", raw)
    nullable = raw != expr
    if expr in ("string", "non-empty string"):
        return TableType("string", nullable)
    if expr in ("object", "JSON object"):
        return TableType("object", nullable)
    if expr == "boolean":
        return TableType("boolean", nullable)
    scalar = re.fullmatch(r"(integer|number)(?: [≥≤>] \d+| \d+–\d+| in \[\d+, \d+\])?", expr)
    if scalar:
        return TableType(scalar[1], nullable)
    if expr == "[min, max]":
        return TableType("list", nullable, "number", 2)
    if expr in ("list", "list, at least one"):
        return TableType("list", nullable)
    items = re.fullmatch(r"list of (?:(?:V|k|`dims`) )?(number|string|boolean|integer|object)s"
                         r"(?: in \[\d+, \d+\])?", expr)
    if items:
        return TableType("list", nullable, items[1])
    value = r"`[\w-]+`(?: \(default\))?"
    if re.fullmatch(r"enum(?: \(\d+\.\d+\))?", expr) or re.fullmatch(rf"{value}(?:(?:, | or ){value})*", expr):
        return TableType("enum", nullable)
    return None


def required_of(cell: str) -> bool | None:
    c = cell.replace("**", "").strip()
    if c == "Yes" or c.startswith("Yes ("):
        return True
    if c == "No":
        return False
    return None  # conditional ("Dense form", "If power or strength", "Yes for 1.0 producers")


# --- registry (PyYAML) ----------------------------------------------------------------------


def load_semconv_module():
    """tools/semconv/semconv.py as a module, or None without PyYAML."""
    try:
        import yaml  # noqa: F401
    except ImportError:
        return None
    name = "semconv_tool_for_specdocs"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "semconv" / "semconv.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def semconv_groups(reg) -> list[tuple[str, str, str, list[dict[str, Any]]]]:
    """(region id, container, title, attributes) per registry group, in manifest order."""
    out = []
    for ns in reg.manifest.get("namespaces", []):
        if ns.get("status") == "planned":
            continue
        attrs = [a for a in reg.attributes if a["_container"] == "header.meta" and a["_namespace"] == ns["name"]]
        out.append((f"semconv:header.meta/{ns['name']}", "header.meta", ns["name"], attrs))
    for cf in reg.manifest.get("container_files", []):
        attrs = reg.in_container(cf["container"])
        out.append((f"semconv:{cf['container']}", cf["container"], cf["container"], attrs))
    return out


# --- rendering ------------------------------------------------------------------------------


def _md(text: Any) -> str:
    """One table cell: one line, escaped pipes, and backslash-escaped < > (so "1.<minor>" is not read as HTML)."""
    s = " ".join(str(text).split()).replace("|", "\\|")
    return s.replace("<", "\\<").replace(">", "\\>")


def _num(v: Any) -> str:
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def _lower(s: str) -> str:
    return s[:1].lower() + s[1:]


def type_text(f: Field, ps: ProtoSet) -> str:
    o = f.options
    if f.type in NUM_TYPES:
        base = "number"
    elif f.type in UINT_TYPES:
        base = "integer ≥ 0"
    elif f.type in INT_TYPES:
        base = "integer"
    elif f.type == "string":
        base = "non-empty string" if o.get("min_length") else "string"
    elif f.type == "bool":
        base = "boolean"
    elif f.type in ps.enums:
        base = f"enum [{f.type}](enumerations.md#{f.type.lower()})"
    elif f.type == STRUCT:
        base = "object"
    else:
        base = f"[{f.type}](#{f.type.lower()})"
    lo, hi = o.get("minimum", o.get("exclusive_minimum")), o.get("maximum", o.get("exclusive_maximum"))
    if lo is not None and hi is not None:
        base += f" in {'[' if 'minimum' in o else '('}{_num(lo)}, {_num(hi)}{']' if 'maximum' in o else ')'}"
    elif lo is not None:
        base += f" {'≥' if 'minimum' in o else '>'} {_num(lo)}"
    elif hi is not None:
        base += f" {'≤' if 'maximum' in o else '<'} {_num(hi)}"
    if f.type in UINT_TYPES and lo is not None:
        base = base.replace("integer ≥ 0 ", "integer ")
    if f.label == "repeated":
        n = ""
        if "min_items" in o and "max_items" in o:
            n = f" ({_num(o['min_items'])}" + (f"–{_num(o['max_items'])}" if o["min_items"] != o["max_items"] else "") + " items)"
        elif "min_items" in o:
            n = f" (at least {_num(o['min_items'])})"
        uniq = ", unique" if o.get("unique_items") else ""
        item = base + (" or null" if o.get("json_nullable") else "")
        base = f"list of: {item}{n}{uniq}"
        if o.get("json_null_list"):
            base += "; or null"
    elif o.get("json_nullable"):
        base += " or null"
    return base


def render_message(m: Message, ps: ProtoSet, spec: Spec) -> str:
    where = MESSAGES.get(m.name)
    sec = where.sections[0] if where else ""
    link = f"[{sec}](../{spec.path.name}#{spec.anchor(sec)})" if sec and spec.path else sec
    out = []
    jt = m.options.get("json_type")
    facts = [f"Proto: `neuraltextstream.v1.{m.name}` in `{m.file}`"]
    if jt:
        facts.append(f'JSON `"type"`: `"{jt}"`')
    if sec:
        facts.append(f"Spec: {link}")
    out.append(" · ".join(facts))
    out.append("")
    if m.name == "Event":
        out.append("| JSON `type` | Message | Oneof number |")
        out.append("|---|---|---|")
        for f in m.fields:
            t = ps.messages[f.type].options.get("json_type") if f.type in ps.messages else None
            shown = f"`{t}`" if t else "any other string"
            out.append(f"| {shown} | [{f.type}](#{f.type.lower()}) | {f.number} |")
        return "\n".join(out)
    out.append("| Field | Type | Required | Proto | Description |")
    out.append("|---|---|---|---|---|")
    for f in m.fields:
        if f.options.get("json_inline"):
            if f.type == STRUCT:
                out.append(f"| *other keys* | any JSON value | No | `{f.number}` `ext` | Custom keys and keys of a later "
                           "minor version. A consumer keeps and ignores them (GEN-4, EXT-2). |")
            else:
                out.append(f"| *[{f.type}](#{f.type.lower()}) fields* | — | No | `{f.number}` `{f.name}` | "
                           f"The fields of [{f.type}](#{f.type.lower()}) are keys of this object. |")
            continue
        req = "Yes" if f.options.get("json_required") else "No"
        if f.options.get("json_profile"):
            req += f" (profile `{f.options['json_profile']}` only)"
        label = (f.label + " ") if f.label else ""
        desc = f.comment or ""
        if f.options.get("null_binary", "unset") != "unset":
            desc += f" Binary form of JSON null: {'−inf' if f.options['null_binary'] == 'neg_inf' else 'NaN'}."
        if (m.name, f.name) in PROTO_ONLY:
            desc += " Binary form only."
        out.append(f"| `{f.name}` | {type_text(f, ps)} | {req} | `{f.number}` `{label}{_md(f.type.split('.')[-1])}` "
                   f"| {_md(desc)} |")
    return "\n".join(out)


def render_enum(e: Enum, spec: Spec) -> str:
    sec, row, _ = ENUMS.get(e.name, ("", "", 0))
    link = f"[{sec}](../{spec.path.name}#{spec.anchor(sec)})" if sec and spec.path else sec
    reg = "12.2" if e.name == "Profile" else "12.3"
    reg_link = f"[{reg}](../{spec.path.name}#{spec.anchor(reg)})" if spec.path else reg
    out = [f"Proto: `neuraltextstream.v1.{e.name}` in `{e.file}` · Spec: {link} · Registry: {reg_link}", ""]
    fallback = enum_fallback(spec, e.name)
    described = any(v.comment for v in e.values)
    out.append("| JSON value | Proto name | Number |" + (" Description |" if described else ""))
    out.append("|---|---|---|" + ("---|" if described else ""))
    for v in e.values:
        json = f"`{v.options['json_value']}`" if "json_value" in v.options else "— (never valid)"
        out.append(f"| {json} | `{v.name}` | {v.number} |" + (f" {_md(v.comment)} |" if described else ""))
    if fallback:
        out.append("")
        out.append(f"Unknown value in data of a newer minor version (safe fallback, {reg}): {_md(fallback).rstrip('.')}.")
    return "\n".join(out)


def enum_fallback(spec: Spec, name: str) -> str:
    if name not in ENUMS:
        return ""
    _, label, _ = ENUMS[name]
    for table in spec.tables("12.3"):
        for r in table:
            if r.get("registry") == label:
                return r.get("safe fallback of an unknown value", "")
    return ""


def render_semconv(sc, reg, attrs: list[dict[str, Any]], container: str) -> str:
    out = ["| Key | Type | Unit | Requirement | Stability | Description |", "|---|---|---|---|---|---|"]
    for a in attrs:
        key = a["key"]
        out.append(f"| `{key}` | {sc._type_text(a)} | {a.get('unit') or '—'} | {sc._req_text(a)} | {sc._stab_text(a)} "
                   f"| {_md(a['brief'])} |")
    out.append("")
    out.append(f"Container: `{container}`. Full entries (validators, rules, checks): "
               f"[registry.md](../semconv/registry.md).")
    return "\n".join(out)


def render_summary(kind: str, ps: ProtoSet, spec: Spec, sc=None, reg=None) -> str:
    if kind == "messages":
        out = ["| Message | JSON `type` | Proto file | Spec |", "|---|---|---|---|"]
        for name in MESSAGES:
            if name not in ps.messages:
                continue
            m = ps.messages[name]
            jt = m.options.get("json_type")
            sec = MESSAGES[name].sections[0]
            out.append(f"| [{name}](data-model.md#{name.lower()}) | {f'`{jt}`' if jt else '—'} | `{m.file}` "
                       f"| [{sec}](../{spec.path.name}#{spec.anchor(sec)}) |")
        return "\n".join(out)
    if kind == "enums":
        out = ["| Enumeration | Values | Spec |", "|---|---|---|"]
        for name, (sec, _, _) in ENUMS.items():
            if name not in ps.enums:
                continue
            vals = ", ".join(f"`{v}`" for v in enum_values(ps.enums[name]))
            out.append(f"| [{name}](enumerations.md#{name.lower()}) | {vals} | [{sec}](../{spec.path.name}#{spec.anchor(sec)}) |")
        return "\n".join(out)
    if kind == "semconv":
        if reg is None:
            return None
        out = ["| Group | Container | Keys |", "|---|---|---|"]
        for rid, container, title, attrs in semconv_groups(reg):
            anchor = slug(_group_heading(container, title))
            out.append(f"| [{title}](semantic-conventions.md#{anchor}) | `{container}` | {len(attrs)} |")
        return "\n".join(out)
    raise ValueError(kind)


def _group_heading(container: str, title: str) -> str:
    """The heading a semconv group gets on the page (used for links from the index)."""
    if container == "header.meta":
        return f"`{title}`" + (" (flat key)" if title == "language" else "")
    return f"`{container}`"


# --- regions --------------------------------------------------------------------------------

_BEGIN = re.compile(r"^<!-- BEGIN GENERATED (\S+) \(.*\) -->$")
_END = re.compile(r"^<!-- END GENERATED (\S+) -->$")


def begin_marker(rid: str) -> str:
    return f"<!-- BEGIN GENERATED {rid} ({TOOL}; do not edit) -->"


def end_marker(rid: str) -> str:
    return f"<!-- END GENERATED {rid} -->"


@dataclass
class Region:
    rid: str
    start: int  # line index of the BEGIN marker
    end: int  # line index of the END marker
    body: str


def parse_regions(text: str, where: str = "") -> tuple[list[Region], list[str]]:
    regions, errs = [], []
    lines = text.splitlines()
    open_: tuple[str, int] | None = None
    fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        if fence:
            continue  # a marker inside a code block is an example, not a region
        b, e = _BEGIN.match(line), _END.match(line)
        if b:
            if open_:
                errs.append(f"{where}:{i + 1}: BEGIN {b.group(1)} inside the open region {open_[0]}")
            open_ = (b.group(1), i)
        elif e:
            if not open_ or open_[0] != e.group(1):
                errs.append(f"{where}:{i + 1}: END {e.group(1)} without its BEGIN")
                open_ = None
                continue
            regions.append(Region(open_[0], open_[1], i, "\n".join(lines[open_[1] + 1:i])))
            open_ = None
    if open_:
        errs.append(f"{where}:{open_[1] + 1}: region {open_[0]} has no END marker")
    return regions, errs


def expected_regions(ps: ProtoSet, spec: Spec, sc=None, reg=None) -> dict[str, tuple[str, str | None]]:
    """region id -> (page key, body). Body None: cannot render here (no PyYAML)."""
    exp: dict[str, tuple[str, str | None]] = {}
    exp["summary:messages"] = ("index", render_summary("messages", ps, spec))
    exp["summary:enums"] = ("index", render_summary("enums", ps, spec))
    exp["summary:semconv"] = ("index", render_summary("semconv", ps, spec, sc, reg))
    for name, m in ps.messages.items():
        exp[f"message:{name}"] = ("data-model", render_message(m, ps, spec))
    for name, e in ps.enums.items():
        exp[f"enum:{name}"] = ("enumerations", render_enum(e, spec))
    if reg is not None:
        for rid, container, _, attrs in semconv_groups(reg):
            exp[rid] = ("semantic-conventions", render_semconv(sc, reg, attrs, container))
    return exp


def fill(text: str, bodies: dict[str, str | None]) -> str:
    """Replace the body of every known region; keep everything else."""
    lines = text.splitlines()
    regions, _ = parse_regions(text)
    for r in sorted(regions, key=lambda r: r.start, reverse=True):
        body = bodies.get(r.rid)
        if body is None:
            continue
        lines[r.start:r.end + 1] = [begin_marker(r.rid), *body.splitlines(), end_marker(r.rid)]
    return "\n".join(lines) + "\n"


def append_missing(text: str, missing: list[str]) -> str:
    """Add a stub section (heading, placeholder prose, region) for each region id that a page lacks."""
    if not missing:
        return text
    add = ["", "## New items (move each one to its place)", ""]
    for rid in missing:
        name = rid.split(":", 1)[1].split("/")[-1]
        add += [f"### {name}", "", PLACEHOLDER, "", begin_marker(rid), end_marker(rid), ""]
    return text.rstrip("\n") + "\n" + "\n".join(add)


def generate(write: bool, ps: ProtoSet | None = None, spec: Spec | None = None, sc=None, reg=None,
             pages: dict[str, Path] | None = None) -> list[str]:
    """Fill the regions. Return the pages that changed (write=False: that would change)."""
    ps = ps or load_proto()
    spec = spec or Spec(current_spec().read_text(encoding="utf-8"), current_spec())
    pages = pages or PAGES
    exp = expected_regions(ps, spec, sc, reg)
    changed = []
    for key, path in pages.items():
        cur = path.read_text(encoding="utf-8") if path.exists() else f"# {key}\n"
        regions, _ = parse_regions(cur)
        have = {r.rid for r in regions}
        bodies = {rid: body for rid, (page, body) in exp.items() if page == key}
        missing = [rid for rid in bodies if rid not in have and bodies[rid] is not None]
        new = fill(append_missing(cur, missing) if write else cur, bodies)
        if write and missing:
            new = fill(new, bodies)
        if new != cur:
            changed.append(_rel(path))
            if write:
                path.write_text(new, encoding="utf-8", newline="\n")
    return changed


# --- checks ---------------------------------------------------------------------------------


def check_docs(ps: ProtoSet) -> list[str]:
    """1. Every message, enumeration and field has a doc comment."""
    errs = []
    for m in ps.messages.values():
        if not m.comment:
            errs.append(f"docs: message {m.name} ({m.file}) has no doc comment")
        if m.name == "Event":
            continue  # its oneof cases are documented by their messages
        for f in json_fields(m):
            if not f.comment:
                errs.append(f"docs: field {m.name}.{f.name} ({m.file}) has no doc comment")
    for e in ps.enums.values():
        if not e.comment:
            errs.append(f"docs: enumeration {e.name} ({e.file}) has no doc comment")
    return errs


def _field_rows(spec: Spec, section: str, errs: list[str], column: str = "field") -> dict[str, dict[str, str]]:
    """Index a section's direct rows under one column, expanding grouped names."""
    rows: dict[str, dict[str, str]] = {}
    for table in spec.tables(section, subsections=False):
        for row in table:
            if column not in row:
                continue
            names = [cell.strip().strip("`") for cell in row[column].split(",")]
            types = _split_top(row.get("type", ""))
            for i, name in enumerate(names):
                if name in rows:
                    errs.append(f"prose: duplicate field {name!r} in spec table {section}")
                rows[name] = dict(row)
                if "type" in row and len(types) == len(names):
                    rows[name]["type"] = types[i]
    return rows


def _check_field_tables(ps: ProtoSet, spec: Spec) -> list[str]:
    errs = []
    # Scope by direct heading and column: e.g. a candidate's score is not an event field.
    groups = {}
    for name in sorted((MESSAGES.keys() & ps.messages.keys()) - {"Event", "UnknownEvent"}):
        msg = ps.messages[name]
        if name in TABLE_WITH_TYPE_ROW:
            groups.setdefault((MESSAGES[name].sections[0], "field"), {})["type"] = (
                name, None, f'`"{msg.options["json_type"]}"`')
        fields = json_fields(msg)
        if name == "Header" and "Binding" in ps.messages and any(
                f.type == "Binding" and f.options.get("json_inline") for f in msg.fields):
            fields += [f for f in json_fields(ps.messages["Binding"]) if f.name == "ws"]
        for f in fields:
            try:
                scope = _scope(name, f)
            except KeyError:
                errs.append(f"prose: no table scope for {name}.{f.name}")
                continue
            key = MESSAGES[name].prefix + f.name
            groups.setdefault(scope, {})[key] = (name, f, None)
    groups[("4.1", "field")] = {"type": ("Event", None, "string")}
    for (sec, column), expected in groups.items():
        rows = _field_rows(spec, sec, errs, column)
        for key, (name, f, literal) in expected.items():
            row = rows.get(key)
            if row is None:
                errs.append(f"prose: {name}.{f.name if f else key}: missing field row {key!r} in spec table {sec}")
                continue
            if literal:
                if row.get("type") != literal or required_of(row.get("required", "")) is not True:
                    errs.append(f"prose: {name}.type: spec table {sec} must require {literal}")
                continue
            if not row.get("type"):
                errs.append(f"prose: {name}.{f.name}: missing type in spec table {sec}")
            if name == "Pointer" and row.get("type") == "as 4.6":
                decision = _field_rows(spec, "4.6", errs).get(key, {})
                row = {**row, "type": decision.get("type", "")}
            if name in ("Gap", "Binding"):
                header, presence = (("required on an lsl-g3 gap record", "Yes") if name == "Gap"
                                    else ("producer presence", BINDING_SCOPES[f.name][1]))
                if row.get(header) != presence:
                    errs.append(f"prose: {name}.{f.name}: expected {header} {presence!r} in {sec}")
                if name == "Binding" and f.type in UINT_TYPES:
                    bounded_type = f"integer ≥ {f.options.get('minimum', 0)}"
                    if row.get("type") != bounded_type:
                        errs.append(f"prose: Binding.{f.name}: expected {bounded_type!r} in {sec}")
            elif not row.get("required"):
                errs.append(f"prose: {name}.{f.name}: missing required cell in spec table {sec}")
            errs.extend(_compare_row(name, f, row, ps))
        for key in sorted(rows.keys() - expected.keys()):
            errs.append(f"prose: field {key!r} in spec table {sec} has no matching proto field")
    for sec, types in RECORD_MEMBERS.items():
        rows = _field_rows(spec, sec, errs, "record member")
        for kind, members in types.items():
            for member in members:
                row = rows.pop(member, {})
                if row.get("type") != kind or not row.get("producer context"):
                    errs.append(f"prose: record member {member!r} in {sec} needs type {kind!r} and producer context")
        for key in sorted(rows):
            errs.append(f"prose: unexpected producer record member {key!r} in {sec}")
    rows = _field_rows(spec, "8.3.3", errs, "control member")
    for (kind, presence), members in WS_CONTROL_ROWS.items():
        for member in members:
            row = rows.pop(member, {})
            if row.get("type") != kind or row.get("producer presence") != presence:
                errs.append(f"prose: {member} in 8.3.3 needs type {kind!r} and producer presence {presence!r}")
    for key in sorted(rows):
        errs.append(f"prose: unexpected control member {key!r} in 8.3.3")
    return errs


def check_prose(ps: ProtoSet, spec: Spec) -> list[str]:
    """2. Fields and enumeration values are in the spec text; table types agree with the proto files."""
    errs = _check_field_tables(ps, spec)
    for name in ps.messages:
        if name not in MESSAGES:
            errs.append(f"prose: message {name} has no spec section in {TOOL} (MESSAGES)")
    for name in MESSAGES:
        if name not in ps.messages:
            errs.append(f"prose: MESSAGES names {name}, which is not in the proto files")
    for name in ps.enums:
        if name not in ENUMS:
            errs.append(f"prose: enumeration {name} has no spec section in {TOOL} (ENUMS)")
    for name, where in MESSAGES.items():
        m = ps.messages.get(name)
        if m is None:
            continue
        for sec in where.sections:
            if sec not in spec.heads:
                errs.append(f"prose: {name}: spec section {sec} does not exist")
        text = [line for sec in where.sections for line in spec.section(sec)]
        known = backtick_names(text)
        if name == "Event":
            for f in m.fields:
                jt = ps.messages[f.type].options.get("json_type") if f.type in ps.messages else None
                if jt and jt not in known:
                    errs.append(f"prose: event type {jt!r} ({f.type}) is not in spec 12.1")
            continue
        for f in json_fields(m):
            if (name, f.name) in PROTO_ONLY:
                continue
            if f.name not in known and (where.prefix + f.name) not in known:
                errs.append(f"prose: field {name}.{f.name} is not named in spec section(s) {', '.join(where.sections)}")
                continue
    # enumeration values
    reg_rows = {r["registry"]: r.get("values", "") for table in spec.tables("12.3") for r in table if r.get("registry")}
    for name, (sec, label, part) in ENUMS.items():
        e = ps.enums.get(name)
        if e is None:
            errs.append(f"prose: ENUMS names {name}, which is not in the proto files")
            continue
        vals = enum_values(e)
        known = backtick_names(spec.section(sec))
        for v in vals:
            if v not in known:
                errs.append(f"prose: value {v!r} of {name} is not named in spec section {sec}")
        if name == "Profile":  # registry 12.2: one value per row
            listed = [v for table in spec.tables("12.2") for r in table for v in re.findall(r"`([^`]+)`", r.get("value", ""))[:1]]
        elif label not in reg_rows:
            errs.append(f"prose: spec 12.3 has no row {label!r} (enumeration {name})")
            continue
        else:
            cell = reg_rows[label]
            parts = cell.split(" / ") if " / " in cell else [cell]
            listed = re.findall(r"`([^`]+)`", parts[part] if part < len(parts) else "")
        if sorted(listed) != sorted(vals):
            errs.append(f"prose: enumeration {name}: proto values {vals} != spec registry values {listed}")
    return errs


def _compare_row(msg: str, f: Field, row: dict[str, str], ps: ProtoSet) -> list[str]:
    errs = []
    where = f"prose: {msg}.{f.name}"
    pk = proto_kind(f, ps)
    if "type" in row:
        cell = row["type"]
        parsed = _table_type(cell)
        if parsed is None:
            errs.append(f"{where}: unknown spec type {cell!r}")
        else:
            sk = parsed.kind
            ok = sk == pk or (pk == "enum" and sk == "string")
            if ok and parsed.item_kind:
                ok = parsed.item_kind == proto_kind(replace(f, label=""), ps)
            if ok and parsed.length is not None:
                ok = f.options.get("min_items") == f.options.get("max_items") == parsed.length
            if not ok:
                errs.append(f"{where}: spec type {cell!r} ({sk}) != proto {f.label + ' ' if f.label else ''}{f.type} ({pk})")
            if pk == "enum" and sk == "enum":
                listed = re.findall(r"`([^`]+)`", cell)
                if listed:
                    vals = enum_values(ps.enums[f.type])
                    if sorted(listed) != sorted(vals):
                        errs.append(f"{where}: spec values {listed} != proto {f.type} values {vals}")
        if (msg, f.name) == ("Control", "values"):
            if not (f.label == "repeated" and f.options.get("json_nullable") and
                    cell == "list of `dims` numbers" and
                    "absent axis MAY have a null value" in row.get("description", "")):
                errs.append(f"{where}: expected nullable axis elements in the control values list")
            proto_null = bool(f.options.get("json_null_list"))
        else:
            proto_null = bool(f.options.get("json_nullable") or f.options.get("json_null_list"))
        if parsed and parsed.nullable != proto_null:
            errs.append(f"{where}: spec type {cell!r} {'allows' if parsed.nullable else 'does not allow'} null, "
                        f"the proto field {'does not' if parsed.nullable else 'does'}")
    if "required" in row:
        req = required_of(row["required"])
        # Conditional requirements are not unconditional json_required fields.
        conditional = {
                ("Frame", "log_probs"): "Dense form",
                ("Frame", "top_ids"): "Sparse form",
                ("Frame", "top_log_probs"): "Sparse form",
                ("Frame", "rest_log_prob"): "Sparse form",
                ("Decision", "score_range"): "If `power` or `strength`",
                ("TrustDecision", "spec_version"): "Yes for 1.0 producers",
                ("IntentCandidate", "score"): "For `calibrated_prob`, `uncalibrated_prob`, `power` or `strength`",
                ("IntentFeedback", "intent"): "For `selected`",
                ("Control", "std"): "For decoder input with `uncertainty = std`",
                ("TrustDecision", "intent"): "For COMMIT",
                ("TrustDecision", "risk_class"): "For COMMIT (non-null)",
                ("TrustDecision", "offered"): "For OFFER",
                ("TrustDecision", "confirmation_of"): "For an irreversible COMMIT",
                ("TrustDecision", "undo_of"): "For an undo COMMIT",
                ("TrustDecision", "level"): "If `radius` is present",
        }.get((msg, f.name))
        if conditional is not None:
            if row["required"].strip("*") != conditional or f.options.get("json_required"):
                errs.append(f"{where}: expected conditional requirement {conditional!r}")
            return errs
        if req is None:
            errs.append(f"{where}: unknown required value {row['required']!r}")
        profile_required = msg == "TrustDecision" and f.name in {
            "unit", "tick", "state", "velocity", "gain", "units", "v_max", "ttl_s", "engagement"}
        if req is not None and req != bool(f.options.get("json_required") or profile_required):
            errs.append(f"{where}: spec says required={row['required']!r}, proto json_required="
                        f"{bool(f.options.get('json_required'))}")
    return errs


#: A prose page may name a key that is on purpose not in the registry (a counter-example) with this comment.
_IGNORE_KEY = re.compile(r"<!--\s*specdocs: not a registry key: ([^>]*?)\s*-->")
_KEY_IN_TICKS = re.compile(r"`([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+)")


def strip_regions(text: str) -> str:
    """Text outside the generated regions (the human prose)."""
    out, inside = [], False
    for line in text.splitlines():
        if _BEGIN.match(line):
            inside = True
        elif _END.match(line):
            inside = False
        elif not inside:
            out.append(line)
    return "\n".join(out)


def prose_keys(text: str, namespaces: set[str], containers: dict[str, str]) -> set[tuple[str, str]]:
    """(container, key) of every registry-shaped key in backticks: a reserved namespace or a container path."""
    found = set()
    ignored = {k.strip() for m in _IGNORE_KEY.finditer(text) for k in m.group(1).split(",")}
    for m in _KEY_IN_TICKS.finditer(text):
        tok = m.group(1)
        if tok in ignored:
            continue
        first = tok.split(".")[0]
        if first in namespaces:
            found.add(("header.meta", tok))
            continue
        for prefix, container in containers.items():
            if tok.startswith(prefix + "."):
                found.add((container, tok[len(prefix) + 1:]))
                break
    return found


def check_semconv(sc, reg, spec: Spec, extra_docs: list[Path] | None = None) -> list[str]:
    """3. Prose keys are in the registry; registry keys are in the spec; spec key tables agree (semconv.py)."""
    errs = [f"semconv: {e}" for e in sc.check_spec(reg, spec.text)]
    namespaces = {n["name"] for n in reg.manifest["namespaces"] if n.get("status") == "reserved" and not n.get("flat")}
    containers = {"trust_decision.input": "trust_decision.input", "trust_decision.declaration": "trust_decision.declaration",
                  "input": "trust_decision.input", "declaration": "trust_decision.declaration"}
    keys = {(a["_container"], a["key"]) for a in reg.attributes}
    docs = [(spec.path or Path("spec"), spec.text)]
    for p in (extra_docs if extra_docs is not None else PROSE_DOCS + list(PAGES.values())):
        if p.exists():
            docs.append((p, strip_regions(p.read_text(encoding="utf-8"))))
    for path, text in docs:
        rel = _rel(path)
        for container, key in sorted(prose_keys(text, namespaces, containers)):
            if (container, key) not in keys:
                errs.append(f"semconv: {rel} names `{key}` ({container}), which is not in the registry")
    spec_names = backtick_names(spec.lines)
    spec_full = set(re.findall(r"`([^`\n]+)`", spec.text))
    for container, key in sorted(keys):
        if container == "header.meta":
            if key not in spec_full and not any(s.startswith(key + " ") or s.startswith(key + "=") for s in spec_full):
                errs.append(f"semconv: registry key `{key}` is not named in {spec.path.name if spec.path else 'the spec'}")
        elif key not in spec_names:
            errs.append(f"semconv: registry key `{key}` ({container}) is not named in the spec")
    return errs


def check_regions(ps: ProtoSet, spec: Spec, sc=None, reg=None, pages: dict[str, Path] | None = None) -> list[str]:
    """4. One region per item, prose before each region, regions fresh, no internal codes on the pages."""
    errs = []
    pages = pages or PAGES
    exp = expected_regions(ps, spec, sc, reg)
    seen: dict[str, str] = {}
    for key, path in pages.items():
        rel = _rel(path)
        if not path.exists():
            errs.append(f"regions: {rel} does not exist (run python {TOOL})")
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        regions, perrs = parse_regions(text, rel)
        errs += [f"regions: {e}" for e in perrs]
        for r in regions:
            if r.rid in seen:
                errs.append(f"regions: {r.rid} is in {seen[r.rid]} and again in {rel}")
                continue
            seen[r.rid] = rel
            if r.rid not in exp:
                if reg is None and r.rid.startswith("semconv:"):
                    continue  # registry not loaded (no PyYAML): cannot tell
                errs.append(f"regions: {rel}: unknown region {r.rid} (no such message, enumeration or registry group)")
                continue
            page, body = exp[r.rid]
            if page != key:
                errs.append(f"regions: {r.rid} belongs on {pages[page].name}, not {rel}")
            if body is not None and r.body != body:
                errs.append(f"regions: {rel}: region {r.rid} is stale (run python {TOOL})")
            if r.rid.startswith("summary:"):
                continue
            # prose: a non-empty, non-placeholder text line between the region and the nearer of the section
            # heading and the END marker of an earlier region (the body of an earlier region is not prose)
            j, prose = r.start - 1, False
            while j >= 0 and not re.match(r"^#{1,6}\s", lines[j]) and not _END.match(lines[j].strip()):
                t = lines[j].strip()
                if t and not _END.match(t) and not _BEGIN.match(t) and t != PLACEHOLDER:
                    prose = True
                if t == PLACEHOLDER:
                    errs.append(f"regions: {rel}:{j + 1}: placeholder prose for {r.rid}; write the description")
                j -= 1
            if not prose and PLACEHOLDER not in lines[max(0, j):r.start]:
                errs.append(f"regions: {rel}:{r.start + 1}: region {r.rid} has no prose before it in its section")
        for i, line in enumerate(lines):
            plain = re.sub(r"\]\([^)]*\)", "]()", line)
            for pat, why in INTERNAL:
                for m in pat.finditer(plain):
                    errs.append(f"regions: {rel}:{i + 1}: {why} {m.group(0)!r} on a public reference page")
    for rid, (page, body) in exp.items():
        if rid not in seen and body is not None:
            errs.append(f"regions: no region {rid} on {pages[page].name} (run python {TOOL} to add a stub)")
    return errs


def run_checks(require_semconv: bool = False) -> tuple[list[str], list[str]]:
    """All checks. Returns (errors, notes)."""
    ps = load_proto()
    sp = current_spec()
    spec = Spec(sp.read_text(encoding="utf-8"), sp)
    notes = []
    sc = load_semconv_module()
    reg = sc.load() if sc else None
    errs = check_docs(ps) + check_prose(ps, spec)
    if sc is None:
        msg = "semconv: PyYAML is not installed; the registry checks and the registry regions were skipped"
        (errs if require_semconv else notes).append(msg)
    else:
        errs += check_semconv(sc, reg, spec)
    errs += check_regions(ps, spec, sc, reg)
    return errs, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="run all checks and compare the regions; write nothing")
    ap.add_argument("--require-semconv", action="store_true", help="fail (not skip) when PyYAML is missing")
    args = ap.parse_args(argv)
    if args.check:
        errs, notes = run_checks(args.require_semconv)
        for n in notes:
            print(f"note: {n}")
        if errs:
            for e in errs:
                print(f"ERROR {e}", file=sys.stderr)
            print(f"specdocs: {len(errs)} error(s)", file=sys.stderr)
            return 1
        ps = load_proto()
        print(f"specdocs: OK ({len(ps.messages)} messages, {len(ps.enums)} enumerations; proto, "
              f"{current_spec().name}, {'registry, ' if not notes else ''}reference pages agree)")
        return 0
    sc = load_semconv_module()
    if sc is None:
        print("note: PyYAML is not installed; the registry regions are left as they are")
    changed = generate(True, sc=sc, reg=sc.load() if sc else None)
    print("specdocs: " + (f"wrote {', '.join(changed)}" if changed else "all regions up to date"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
