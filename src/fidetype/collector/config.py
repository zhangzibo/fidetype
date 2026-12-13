"""Configuration of the collector (FEP-0006 section 6): load, check, explain errors.

The file format is TOML (read with the standard-library ``tomllib``) or
JSON. YAML is not supported (FEP-0006 decision, v0.1): a YAML reader needs
a new dependency (PyYAML), and TOML and JSON hold the same structure one to
one. A ``.yaml`` / ``.yml`` file gives a clear :class:`ConfigError`.

Every error is a :class:`ConfigError` whose message starts with the path
of the bad value, for example ``pipelines.main.processors[1]: unknown
processor 'trsut' (known: check, privacy, trust)``.

Relative file paths in the configuration resolve against the folder of
the configuration file, not against the working folder.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path, PureWindowsPath
from typing import Any

#: P5-18 (FEP-0010 LIC-3): the licence options that every exporter takes, and the events they act on.
LICENCE_KEYS = {"refuse_research_only", "unknown_licence"}
UNKNOWN_LICENCE = ("refuse", "pass")
DECISION_EVENT_TYPES = {"trust_decision", "intent_decision", "control_decision"}

#: Keys of an ``lsl`` receiver (FEP-0006 section 2; the settings of ``fidetype.adapters.lsl.LSLMapping``).
LSL_RECEIVER_KEYS = {"stream_name", "stream_type", "source_id", "events", "stream_id", "stop_at_end", "on_gap",
                     "gap_factor", "clock", "out_of_order", "values", "vocab", "vocab_type", "blank",
                     "boundary_markers", "plain_markers", "merge_window_s", "resolve_timeout_s", "open_timeout_s",
                     "reconnect_mode", "reconnect_timeout_s"}
#: Component kinds -> allowed ``type`` values -> allowed keys (``type`` excluded) -> required keys.
SCHEMA: dict[str, dict[str, tuple[set[str], set[str]]]] = {
    "receivers": {
        "device": ({"adapter", "options", "stream_id"}, {"adapter", "options"}),
        "grpc": ({"endpoint", "stream_id"}, {"endpoint"}),
        "file": ({"paths", "follow", "eof", "batch", "idle_timeout_s", "poll_interval_s", "stream_id"}, {"paths"}),
        "websocket": ({"listen", "token_env", "origins", "certfile", "keyfile", "reorder_window",
                       "reorder_timeout_s", "resume_timeout_s", "queue_max"}, set()),
        "lsl": (LSL_RECEIVER_KEYS, set()),
    },
    "processors": {
        "validate": ({"on_invalid", "level"}, set()),
        "trust": ({"config", "decoder", "max_attempts", "route", "min_signal_quality", "declaration_check",
                   "ledger"}, {"config"}),
        "redact": ({"mode", "key_env", "key_id", "hypothesis_text"}, set()),
        # P5-04 privacy filter: header meta keys (keep / drop / hash) and decoded text, per a policy file.
        "privacy": ({"policy", "key_env", "key_id", "subject_index"}, set()),
        "thin": ({"keep_provisional"}, set()),
        "rate_limit": ({"interval_ms"}, {"interval_ms"}),
        "provenance": ({"path"}, {"path"}),
        "lm_rescore": ({"model", "controls", "controls_sha256"}, {"model", "controls", "controls_sha256"}),
        # P3-02 segmenter: add segment_end events (pause, blank run, length).
        "segment": ({"pause_s", "blank_frames", "max_frames", "unit"}, set()),
        # The drop-in trust guard (P14-03) with an optional per-user profile (P5-01) and online control (P5-02).
        "guard": ({"guard", "profile", "online", "online_options", "passthrough", "save_profile", "audit_keep",
                   "check_frame_times", "corrections", "recalibrate_every"},
                  set()),
    },
    "exporters": {
        "jsonl": ({"path", "types", "append"} | LICENCE_KEYS, {"path"}),
        "arrow": ({"path", "batch_rows"} | LICENCE_KEYS, {"path"}),
        "otlp": ({"endpoint", "interval_s"} | LICENCE_KEYS, {"endpoint"}),
        "parquet": ({"path", "batch_rows"} | LICENCE_KEYS, {"path"}),
        "stdout": ({"types"} | LICENCE_KEYS, set()),
        # ``receiver``: share the /decisions channel of a websocket receiver's server.
        # No ``receiver``: start a standalone /decisions server (for file replay demos).
        "websocket": ({"receiver", "listen", "token_env", "origins", "certfile", "keyfile", "linger_s"} | LICENCE_KEYS,
                      set()),
        "lsl": ({"stream_name", "source_id", "config_id", "no_text"} | LICENCE_KEYS, set()),
        # P3-03 OS text input; v0 has the "stub" backend only (types into memory and a JSON Lines log).
        # P5-18: every exporter takes refuse_research_only / unknown_licence (FEP-0010 LIC-3).
        "os_text": ({"backend", "path", "separator"} | LICENCE_KEYS, set()),
    },
}
TOP_KEYS = {"service", "receivers", "processors", "exporters", "pipelines"}
SERVICE_KEYS = {"log", "metrics_file", "health", "duration_s", "max_streams", "latency", "latency_budget_ms"}
HEALTH_KEYS = {"listen", "token_env", "allow_unauthenticated"}
#: Default address of the health and metrics endpoint: localhost only.
DEFAULT_HEALTH_LISTEN = "127.0.0.1:13133"
#: Keys of a websocket exporter that only a standalone /decisions server uses.
WS_STANDALONE_KEYS = {"listen", "token_env", "origins", "certfile", "keyfile", "linger_s"}
PIPELINE_KEYS = {"receivers", "processors", "exporters"}
#: Keys of ``processors.<trust>.ledger.anchor`` (P5-16: signed anchors written by the collector).
ANCHOR_KEYS = {"dir", "key_env", "key_file", "every_n", "every_s", "on_stop", "keep"}
#: Keys that would put a secret into the file. Secrets come from environment variables.
SECRET_KEYS = {"token", "key", "password", "secret"}
DECISION_TYPES = {"trust_decision"}
INPUT_TYPES = {"header", "frame", "segment_end", "end", "signal_quality", "hypothesis", "decision", "pointer",
               "intent", "intent_feedback", "control", "control_enable"}


class ConfigError(ValueError):
    """The collector configuration is not valid. The message names the bad value."""


@dataclass
class ComponentConfig:
    kind: str  # receivers | processors | exporters
    name: str
    type: str
    options: dict[str, Any]
    producer_frame_times: bool = False  # LSL receiver feeding a guard with check_frame_times


@dataclass
class PipelineConfig:
    name: str
    receivers: list[str]
    processors: list[str]
    exporters: list[str]


@dataclass
class CollectorConfig:
    service: dict[str, Any]
    receivers: dict[str, ComponentConfig]
    processors: dict[str, ComponentConfig]
    exporters: dict[str, ComponentConfig]
    pipelines: dict[str, PipelineConfig]
    base_dir: Path = field(default_factory=Path.cwd)

    def path(self, p: str) -> Path:
        """Resolve a path of the configuration against the folder of the configuration file."""
        q = Path(p)
        return q if q.is_absolute() else self.base_dir / q

    def describe(self) -> str:
        """A short text plan of the pipelines (``fidetype collector --check``)."""
        lines = []
        for p in self.pipelines.values():
            def fmt(kind: str, names: list[str]) -> str:
                comps = getattr(self, kind)
                return ", ".join(f"{n} ({comps[n].type})" for n in names) or "-"
            lines.append(f"pipeline {p.name}: receivers [{fmt('receivers', p.receivers)}] -> processors "
                         f"[{fmt('processors', p.processors)}] -> exporters [{fmt('exporters', p.exporters)}]")
        return "\n".join(lines)


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not valid JSON")


def read_file(path: str | PathLike[str]) -> dict[str, Any]:
    """Read a TOML (``.toml``) or JSON (``.json``) file into a dict."""
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"{p}: configuration file not found")
    suffix = p.suffix.lower()
    try:
        if suffix == ".toml":
            with p.open("rb") as f:
                return tomllib.load(f)
        if suffix == ".json":
            d = json.loads(p.read_text(encoding="utf-8"), parse_constant=_reject_constant)
            if not isinstance(d, dict):
                raise ConfigError(f"{p}: the top level must be an object")
            return d
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{p}: not valid TOML: {e}") from None
    except ValueError as e:
        if isinstance(e, ConfigError):
            raise
        raise ConfigError(f"{p}: not valid JSON: {e}") from None
    if suffix in (".yaml", ".yml"):
        raise ConfigError(f"{p}: YAML is not supported (it would need a new dependency, PyYAML); "
                          "write the same structure as TOML (.toml) or JSON (.json)")
    raise ConfigError(f"{p}: unknown configuration format {suffix!r}; use .toml or .json")


def is_loopback(host: str) -> bool:
    """True for ``localhost`` and loopback IP addresses (127.0.0.0/8, ::1)."""
    import ipaddress

    h = host.strip("[]").lower()
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def load(path: str | PathLike[str]) -> CollectorConfig:
    """Load and check a configuration file."""
    p = Path(path)
    return parse(read_file(p), base_dir=p.resolve().parent)


def _check_keys(where: str, d: Any, allowed: set[str], required: set[str] = frozenset()) -> dict[str, Any]:
    if not isinstance(d, dict):
        raise ConfigError(f"{where}: must be a table (object), not {type(d).__name__}")
    for k in d:
        if k.lower() in SECRET_KEYS:
            raise ConfigError(f"{where}.{k}: secrets must not be in the configuration file; "
                              "name an environment variable with token_env / key_env")
    unknown = sorted(set(d) - allowed)
    if unknown:
        raise ConfigError(f"{where}: unknown key {unknown[0]!r} (allowed: {', '.join(sorted(allowed))})")
    missing = sorted(set(required) - set(d))
    if missing:
        raise ConfigError(f"{where}: missing required key {missing[0]!r}")
    return d


def _names(where: str, v: Any) -> list[str]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ConfigError(f"{where}: must be a list of component names")
    if len(set(v)) != len(v):
        raise ConfigError(f"{where}: a name appears twice")
    return list(v)


def _opt_type(where: str, d: dict[str, Any], key: str, types: tuple[type, ...], what: str) -> None:
    if key in d:
        v = d[key]
        if isinstance(v, bool) and bool not in types:
            raise ConfigError(f"{where}.{key}: must be {what}, not a boolean")
        if not isinstance(v, types):
            raise ConfigError(f"{where}.{key}: must be {what}, not {type(v).__name__}")


def _opt_enum(where: str, d: dict[str, Any], key: str, values: tuple[str, ...]) -> None:
    if key in d and d[key] not in values:
        raise ConfigError(f"{where}.{key}: must be one of {', '.join(map(repr, values))}, not {d[key]!r}")


def _listen(where: str, v: Any) -> None:
    if not isinstance(v, str) or ":" not in v:
        raise ConfigError(f"{where}: must be 'host:port', for example '127.0.0.1:8765'")
    host, _, port = v.rpartition(":")
    if not host or not port.isdigit() or not 0 <= int(port) <= 65535:
        raise ConfigError(f"{where}: must be 'host:port' with a port in 0..65535, not {v!r}")


def _check_licence_options(where: str, typ: str, opts: dict[str, Any]) -> None:
    """P5-18 (FEP-0010 LIC-3, FEP-0006 4 rule 6): ``refuse_research_only`` and ``unknown_licence`` of an exporter."""
    _opt_type(where, opts, "refuse_research_only", (bool,), "true or false")
    _opt_enum(where, opts, "unknown_licence", UNKNOWN_LICENCE)
    if "unknown_licence" in opts and not opts.get("refuse_research_only"):
        raise ConfigError(f"{where}.unknown_licence: needs refuse_research_only = true")
    # P5-22: on a jsonl / stdout exporter of input events the option acts per stream (by its header), so it is
    # valid on every ``types`` list (P5-18 refused it there).


def otlp_address(endpoint: str) -> tuple[str, int]:
    """Accept only a local OTLP/HTTP metrics receiver, with no credentials or DNS lookup."""
    import re

    match = re.fullmatch(r"http://(127\.0\.0\.1|localhost|\[::1\]):([0-9]{1,5})/v1/metrics", endpoint)
    if not match or not 1 <= int(match[2]) <= 65535:
        raise ConfigError("OTLP endpoint must be http://<loopback>:<port>/v1/metrics")
    return ("::1" if match[1] == "[::1]" else "127.0.0.1", int(match[2]))


def _check_component(kind: str, name: str, d: dict[str, Any]) -> ComponentConfig:
    where = f"{kind}.{name}"
    if not isinstance(d, dict):
        raise ConfigError(f"{where}: must be a table (object)")
    typ = d.get("type")
    known = SCHEMA[kind]
    if typ is None:
        raise ConfigError(f"{where}: missing required key 'type' (one of {', '.join(sorted(known))})")
    if typ not in known:
        raise ConfigError(f"{where}.type: unknown {kind[:-1]} type {typ!r} (known: {', '.join(sorted(known))})")
    allowed, required = known[typ]
    if kind == "receivers":
        allowed = allowed | {"fan_out"}
    opts = {k: v for k, v in d.items() if k != "type"}
    _check_keys(where, opts, allowed, required)
    if kind == "receivers":
        _opt_type(where, opts, "fan_out", (bool,), "true or false")
    num = (int, float)
    if kind == "exporters":
        _check_licence_options(where, typ, opts)
    if kind == "receivers" and typ == "file":
        paths = opts["paths"]
        if isinstance(paths, str):
            paths = opts["paths"] = [paths]
        if not isinstance(paths, list) or not paths or not all(isinstance(x, str) and x for x in paths):
            raise ConfigError(f"{where}.paths: must be a non-empty list of file paths")
        _opt_type(where, opts, "follow", (bool,), "true or false")
        _opt_enum(where, opts, "eof", ("close", "cut"))
        _opt_type(where, opts, "batch", (int,), "an integer")
        _opt_type(where, opts, "idle_timeout_s", num, "a number")
        _opt_type(where, opts, "poll_interval_s", num, "a number")
        _opt_type(where, opts, "stream_id", (str,), "a string")
        if opts.get("batch", 1) < 1:
            raise ConfigError(f"{where}.batch: must be >= 1")
        if opts.get("idle_timeout_s", 1.0) <= 0 or opts.get("poll_interval_s", 1.0) <= 0:
            raise ConfigError(f"{where}: idle_timeout_s and poll_interval_s must be > 0")
        if "stream_id" in opts and len(paths) > 1:
            raise ConfigError(f"{where}.stream_id: only valid with one path (each file is its own stream)")
    elif kind == "receivers" and typ == "device":
        from fidetype.collector.device_receiver import validate_device

        try:
            validate_device(opts["adapter"], opts["options"])
        except ConfigError as exc:
            raise ConfigError(f"{where}: {exc}") from None
        _opt_type(where, opts, "stream_id", (str,), "a string")
        if "stream_id" in opts and not opts["stream_id"].strip():
            raise ConfigError(f"{where}.stream_id: must be a nonempty string")
    elif kind == "receivers" and typ == "grpc":
        from fidetype.collector.grpc_receiver import validate_endpoint

        try:
            validate_endpoint(opts["endpoint"])
        except ConfigError as exc:
            raise ConfigError(f"{where}.endpoint: {exc}") from None
        _opt_type(where, opts, "stream_id", (str,), "a string")
    elif kind == "receivers" and typ == "websocket":
        if "listen" in opts:
            _listen(f"{where}.listen", opts["listen"])
        _opt_type(where, opts, "token_env", (str,), "the name of an environment variable")
        _opt_type(where, opts, "certfile", (str,), "a file path")
        _opt_type(where, opts, "keyfile", (str,), "a file path")
        if "origins" in opts and not (isinstance(opts["origins"], list)
                                      and all(isinstance(o, str) for o in opts["origins"])):
            raise ConfigError(f"{where}.origins: must be a list of strings")
        for k in ("reorder_window", "queue_max"):
            _opt_type(where, opts, k, (int,), "an integer")
        for k in ("reorder_timeout_s", "resume_timeout_s"):
            _opt_type(where, opts, k, num, "a number")
        if "keyfile" in opts and "certfile" not in opts:
            raise ConfigError(f"{where}.keyfile: needs certfile")
    elif kind == "receivers" and typ == "lsl":
        if not any(k in opts for k in ("stream_name", "stream_type", "source_id")):
            raise ConfigError(f"{where}: give at least one of stream_name, stream_type, source_id")
        for k in ("stream_name", "stream_type", "source_id", "events", "stream_id", "vocab_type"):
            _opt_type(where, opts, k, (str,), "a string")
            if k in opts and ("'" in opts[k] or not opts[k]):
                raise ConfigError(f"{where}.{k}: must be a non-empty string without a single quote")
        _opt_type(where, opts, "stop_at_end", (bool,), "true or false")
        _opt_enum(where, opts, "on_gap", ("abort", "mark", "segment"))
        _opt_enum(where, opts, "clock", ("receiver", "sender"))
        _opt_enum(where, opts, "out_of_order", ("clamp", "drop", "error"))
        _opt_enum(where, opts, "values", ("auto", "log_probs", "probs", "logits"))
        _opt_enum(where, opts, "plain_markers", ("ignore", "hypothesis"))
        _opt_enum(where, opts, "reconnect_mode", ("thread", "inline"))
        _opt_type(where, opts, "blank", (int, str), "a token index or a token")
        for k in ("vocab", "boundary_markers"):
            if k in opts and not (isinstance(opts[k], list) and opts[k] and all(isinstance(x, str) for x in opts[k])):
                raise ConfigError(f"{where}.{k}: must be a non-empty list of strings")
        for k in ("gap_factor", "merge_window_s", "resolve_timeout_s", "open_timeout_s", "reconnect_timeout_s"):
            _opt_type(where, opts, k, num, "a number")
        for k in ("resolve_timeout_s", "open_timeout_s", "reconnect_timeout_s"):
            if k in opts and not opts[k] > 0:
                raise ConfigError(f"{where}.{k}: must be > 0")
        if opts.get("gap_factor", 2.5) <= 1:
            raise ConfigError(f"{where}.gap_factor: must be > 1")
        if opts.get("merge_window_s", 0.0) < 0:
            raise ConfigError(f"{where}.merge_window_s: must be >= 0")
    elif kind == "processors" and typ == "validate":
        _opt_enum(where, opts, "on_invalid", ("cut", "log"))
        _opt_enum(where, opts, "level", ("core", "trust-ready", "provenance"))
    elif kind == "processors" and typ == "trust":
        _opt_type(where, opts, "config", (str,), "a file path")
        _opt_enum(where, opts, "decoder", ("none", "greedy", "demo"))
        _opt_type(where, opts, "max_attempts", (int,), "an integer")
        _opt_enum(where, opts, "route", ("auto", "frames", "hypothesis"))
        _opt_type(where, opts, "min_signal_quality", num, "a number")
        _opt_enum(where, opts, "declaration_check", ("off", "warn", "abstain", "offer-only"))
        if opts.get("max_attempts", 1) < 1:
            raise ConfigError(f"{where}.max_attempts: must be >= 1")
        if "ledger" in opts:
            led = _check_keys(f"{where}.ledger", opts["ledger"], {"path", "text_mode", "id_mode", "key_env", "key_id",
                                                                  "lineage", "anchor"}, {"path"})
            _opt_type(f"{where}.ledger", led, "lineage", (str,), "a lineage spec file (JSON or TOML)")
            _opt_type(f"{where}.ledger", led, "path", (str,), "a file path")
            _opt_enum(f"{where}.ledger", led, "text_mode", ("store", "hash", "omit"))
            _opt_enum(f"{where}.ledger", led, "id_mode", ("store", "hash", "omit"))
            _opt_type(f"{where}.ledger", led, "key_env", (str,), "the name of an environment variable")
            if "anchor" in led:  # P5-16: signed anchors written by the collector itself
                aw = f"{where}.ledger.anchor"
                an = _check_keys(aw, led["anchor"], ANCHOR_KEYS, {"dir"})
                _opt_type(aw, an, "dir", (str,), "a directory path (separate from the ledger file)")
                _opt_type(aw, an, "key_env", (str,), "the name of an environment variable (it holds the PEM key)")
                _opt_type(aw, an, "key_file", (str,), "a PEM file path (owner-only access)")
                _opt_type(aw, an, "every_n", (int,), "an integer")
                _opt_type(aw, an, "every_s", num, "a number")
                _opt_type(aw, an, "on_stop", (bool,), "true or false")
                _opt_type(aw, an, "keep", (int,), "an integer")
                if ("key_env" in an) == ("key_file" in an):
                    raise ConfigError(f"{aw}: give exactly one of key_env (an environment variable that holds the "
                                      "Ed25519 private key) and key_file (a PEM file); the key itself never goes "
                                      "into the configuration")
                if an.get("every_n", 1) < 1:
                    raise ConfigError(f"{aw}.every_n: must be >= 1")
                if "every_s" in an and not an["every_s"] > 0:
                    raise ConfigError(f"{aw}.every_s: must be > 0")
                if an.get("keep", 1) < 1:
                    raise ConfigError(f"{aw}.keep: must be >= 1")
                if not an.get("on_stop", True) and "every_n" not in an and "every_s" not in an:
                    raise ConfigError(f"{aw}: with on_stop = false give every_n or every_s (else no anchor is written)")
                if Path(an["dir"]) == Path(led["path"]):
                    raise ConfigError(f"{aw}.dir: must not be the ledger file")
    elif kind == "processors" and typ == "redact":
        _opt_enum(where, opts, "mode", ("drop", "hmac"))
        _opt_type(where, opts, "key_env", (str,), "the name of an environment variable")
        _opt_type(where, opts, "key_id", (str,), "a string")
        _opt_type(where, opts, "hypothesis_text", (bool,), "true or false")
        if opts.get("mode", "drop") == "hmac" and "key_env" not in opts:
            raise ConfigError(f"{where}: mode 'hmac' needs key_env (the environment variable that holds the key)")
    elif kind == "processors" and typ == "privacy":
        _opt_type(where, opts, "policy", (str,), "a privacy policy file (TOML or JSON)")
        _opt_type(where, opts, "key_env", (str,), "the name of an environment variable")
        _opt_type(where, opts, "key_id", (str,), "a string")
        # P5-15: the subject index links each stream (session) to an HMAC code of its subject.id.
        _opt_type(where, opts, "subject_index", (str,), "a file path")
        if "subject_index" in opts and "key_env" not in opts:
            raise ConfigError(f"{where}.subject_index: needs key_env (the index holds HMAC codes of subject.id, "
                              "never the raw id)")
    elif kind == "processors" and typ == "thin":
        _opt_enum(where, opts, "keep_provisional", ("changes", "none", "all"))
    elif kind == "processors" and typ == "lm_rescore":
        digest = opts["controls_sha256"]
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ConfigError(f"{where}.controls_sha256: expected a lowercase SHA-256 digest")
        for key in ("model", "controls"):
            _opt_type(where, opts, key, (str,), "a local file path")
            if not opts[key].strip() or PureWindowsPath(opts[key]).drive.startswith("\\\\") or "://" in opts[key]:
                raise ConfigError(f"{where}.{key}: expected a local file path")
    elif kind == "processors" and typ == "provenance":
        _opt_type(where, opts, "path", (str,), "a ledger file path")
        if not opts["path"].strip():
            raise ConfigError(f"{where}.path: expected a ledger file path")
        if Path(opts["path"]).suffix.lower() == ".gz":
            raise ConfigError(f"{where}.path: use an uncompressed ledger file")
    elif kind == "processors" and typ == "rate_limit":
        _opt_type(where, opts, "interval_ms", (int,), "a positive integer in milliseconds")
        if opts["interval_ms"] < 1:
            raise ConfigError(f"{where}.interval_ms: must be >= 1")
    elif kind == "processors" and typ == "segment":
        _opt_type(where, opts, "pause_s", num, "a number")
        for k in ("blank_frames", "max_frames"):
            _opt_type(where, opts, k, (int,), "an integer")
            if k in opts and opts[k] < 1:
                raise ConfigError(f"{where}.{k}: must be >= 1")
        if "pause_s" in opts and not opts["pause_s"] > 0:
            raise ConfigError(f"{where}.pause_s: must be > 0")
        _opt_enum(where, opts, "unit", ("utterance", "word", "trial"))
        if not any(k in opts for k in ("pause_s", "blank_frames", "max_frames")):
            raise ConfigError(f"{where}: give at least one of pause_s, blank_frames, max_frames")
    elif kind == "processors" and typ == "guard":
        if ("guard" in opts) == ("profile" in opts):
            raise ConfigError(f"{where}: give exactly one of 'guard' (a saved guard file) and 'profile' "
                              "(a per-user profile file)")
        _opt_type(where, opts, "guard", (str,), "a file path")
        _opt_type(where, opts, "profile", (str,), "a file path")
        _opt_enum(where, opts, "online", ("aci", "aci_window", "window", "bandit"))
        if "online_options" in opts and not isinstance(opts["online_options"], dict):
            raise ConfigError(f"{where}.online_options: must be a table of keyword arguments")
        if "online_options" in opts and "online" not in opts:
            raise ConfigError(f"{where}.online_options: needs online")
        for k in ("passthrough", "save_profile", "check_frame_times", "corrections"):
            _opt_type(where, opts, k, (bool,), "true or false")
        if opts.get("corrections") and ("profile" not in opts or "online" in opts):
            raise ConfigError(f"{where}.corrections: needs a profile without an online controller")
        _opt_type(where, opts, "recalibrate_every", (int,), "a positive label count")
        if "recalibrate_every" in opts and (not opts.get("corrections") or opts["recalibrate_every"] < 1):
            raise ConfigError(f"{where}.recalibrate_every: needs corrections and a positive label count")
        if "save_profile" in opts and "profile" not in opts:
            raise ConfigError(f"{where}.save_profile: needs profile")
        _opt_type(where, opts, "audit_keep", (int,), "an integer")
        if opts.get("audit_keep", 1) < 1:
            raise ConfigError(f"{where}.audit_keep: must be >= 1")
    elif kind == "exporters" and typ == "otlp":
        _opt_type(where, opts, "endpoint", (str,), "a loopback metrics endpoint")
        otlp_address(opts["endpoint"])
        _opt_type(where, opts, "interval_s", num, "a number of seconds")
        if not 0.1 <= opts.get("interval_s", 10) <= 3600:
            raise ConfigError(f"{where}.interval_s: expected 0.1 to 3600 seconds")
    elif kind == "exporters" and typ in ("arrow", "parquet"):
        _opt_type(where, opts, "path", (str,), "a file path")
        path = opts["path"]
        remote = "://" in path or path.replace("\\", "/").startswith("//")
        windows = PureWindowsPath(path)
        if not path.strip() or any(c in path for c in "{}") or remote or (windows.drive and not windows.root):
            raise ConfigError(f"{where}.path: use a nonempty local file path without placeholders")
        batch = opts.get("batch_rows", 1024)
        if type(batch) is not int or not 1 <= batch <= 65536:
            raise ConfigError(f"{where}.batch_rows: expected an integer from 1 to 65536")
    elif kind == "exporters" and typ == "os_text":
        _opt_enum(where, opts, "backend", ("stub",))
        _opt_type(where, opts, "path", (str,), "a file path")
        _opt_type(where, opts, "separator", (str,), "a string")
    elif kind == "exporters" and typ in ("jsonl", "stdout"):
        if typ == "jsonl":
            _opt_type(where, opts, "path", (str,), "a file path")
            _opt_type(where, opts, "append", (bool,), "true or false")
            tpl = opts.get("path", "").replace("{session}", "")
            if "{" in tpl or "}" in tpl:
                raise ConfigError(f"{where}.path: the only placeholder is {{session}} (one file per session)")
        types = opts.get("types", ["trust_decision"])
        if isinstance(types, str):
            types = [types]
        if not isinstance(types, list) or not types or not all(isinstance(t, str) for t in types):
            raise ConfigError(f"{where}.types: must be a non-empty list of event types")
        if "*" in types and len(types) > 1:
            raise ConfigError(f"{where}.types: '*' must be alone")
        if typ == "jsonl":
            dec, inp = set(types) & DECISION_TYPES, set(types) - DECISION_TYPES
            if dec and (inp or "*" in types):
                raise ConfigError(f"{where}.types: a JSON Lines file holds decisions or input events, not both "
                                  "(spec TD-11: a decision log has no header and no input events)")
            if "*" in types:
                raise ConfigError(f"{where}.types: '*' would mix decisions and input events in one file (TD-11); "
                                  "list the types, for example ['trust_decision'] or ['header', 'frame', ...]")
        opts["types"] = types
    elif kind == "exporters" and typ == "lsl":
        for k in ("stream_name", "source_id", "config_id"):
            _opt_type(where, opts, k, (str,), "a string")
            if k in opts and not opts[k]:
                raise ConfigError(f"{where}.{k}: must not be empty")
        _opt_type(where, opts, "no_text", (bool,), "true or false")
    elif kind == "exporters" and typ == "websocket":
        _opt_type(where, opts, "receiver", (str,), "the name of a websocket receiver")
        if "receiver" in opts:
            extra = sorted(set(opts) & WS_STANDALONE_KEYS)
            if extra:
                raise ConfigError(f"{where}.{extra[0]}: only valid for a standalone /decisions server (no "
                                  "'receiver'); with 'receiver' the settings of the receiver's server apply")
        else:
            if "listen" in opts:
                _listen(f"{where}.listen", opts["listen"])
            _opt_type(where, opts, "token_env", (str,), "the name of an environment variable")
            _opt_type(where, opts, "certfile", (str,), "a file path")
            _opt_type(where, opts, "keyfile", (str,), "a file path")
            _opt_type(where, opts, "linger_s", num, "a number")
            if "origins" in opts and not (isinstance(opts["origins"], list)
                                          and all(isinstance(o, str) for o in opts["origins"])):
                raise ConfigError(f"{where}.origins: must be a list of strings")
            if "keyfile" in opts and "certfile" not in opts:
                raise ConfigError(f"{where}.keyfile: needs certfile")
            if opts.get("linger_s", 0) < 0:
                raise ConfigError(f"{where}.linger_s: must be >= 0")
    return ComponentConfig(kind, name, typ, opts)


def _privacy_policy(where: str, opts: dict[str, Any], base_dir: str | PathLike[str] | None) -> Any:
    """Load the policy of a ``privacy`` processor (the built-in default without ``policy``)."""
    from fidetype.trust.privacy import PrivacyPolicy

    if "policy" not in opts:
        return PrivacyPolicy()
    q = Path(opts["policy"]).expanduser()
    q = q if q.is_absolute() else Path(base_dir if base_dir is not None else Path.cwd()) / q
    try:
        return PrivacyPolicy.load(q)
    except FileNotFoundError:
        raise ConfigError(f"{where}.policy: privacy policy not found: {q}") from None
    except (ValueError, OSError) as e:
        raise ConfigError(f"{where}.policy: {e}") from None


def stream_sources(receivers: list[ComponentConfig]) -> list[str]:
    """Why the receivers can give more than one stream (an empty list: at most one stream).

    A ``file`` receiver gives one stream per path. A ``websocket`` receiver takes any number of client
    streams. An ``lsl`` receiver gives a new stream after each reconnect and after each end event.
    """
    why: list[str] = []
    if len(receivers) > 1:
        why.append(f"{len(receivers)} receivers")
    for r in receivers:
        if r.type == "file" and len(r.options.get("paths", [])) > 1:
            why.append(f"receiver {r.name!r} reads {len(r.options['paths'])} files")
        elif r.type in ("websocket", "lsl"):
            why.append(f"receiver {r.name!r} is a {r.type} receiver (more than one stream per run)")
    return why


def _check_mixed_streams(comps: dict[str, dict[str, ComponentConfig]], pipelines: dict[str, PipelineConfig]) -> None:
    """P5-17: refuse a ``jsonl`` exporter of input events without ``{session}`` that can get several streams.

    Such a file would hold the streams one after the other (several headers, no stream id): it is not one NTS
    stream, ``nts-conform`` cannot check it, and an erasure (P5-15) can only delete it whole.
    """
    for name, ex in comps["exporters"].items():
        if ex.type != "jsonl" or "{session}" in ex.options.get("path", ""):
            continue
        if not set(ex.options.get("types", [])) - DECISION_TYPES:
            continue  # a decision log: each line names its session (TD-11)
        recs = [comps["receivers"][r] for p in pipelines.values() if name in p.exporters for r in p.receivers]
        why = stream_sources(recs)
        if why:
            raise ConfigError(f"exporters.{name}.path: a file of input events would mix streams ({'; '.join(why)}); "
                              "put {session} in the path (one file per stream, for example "
                              "'out/streams/{session}.jsonl')")


def _fanout_files_overlap(left: Path, right: Path) -> bool:
    """Compare destination paths, including existing links and possible session file names."""
    import glob
    import os

    def pattern(path):
        # Resolve the static parent only. A literal "{session}" symlink isn't the output file.
        parts = path.parts
        for i, part in enumerate(parts):
            if "{session}" in part:
                return Path(*parts[:i]).resolve().joinpath(*parts[i:])
        return path.resolve()

    def compatible(a, b):
        if "{session}" not in a and "{session}" not in b:
            return a == b
        a0, _, a1 = a.partition("{session}")
        b0, _, b1 = b.partition("{session}")
        a1 = a1.split("{session}")[-1] if "{session}" in a else a
        b1 = b1.split("{session}")[-1] if "{session}" in b else b
        return (a0.startswith(b0) or b0.startswith(a0)) and (a1.endswith(b1) or b1.endswith(a1))

    def may_match(a, b):
        ap = Path(os.path.normcase(os.path.normpath(a))).parts
        bp = Path(os.path.normcase(os.path.normpath(b))).parts
        return len(ap) == len(bp) and all(compatible(x, y) for x, y in zip(ap, bp))

    def concrete_paths(path):
        import re

        for i, part in enumerate(path.parts):
            if "{session}" not in part:
                continue
            # A matching directory can already be a link even when its output file does not exist.
            prefix = Path(*path.parts[:i + 1])
            pieces = re.escape(os.path.normcase(part)).split(re.escape("{session}"))
            token = r"(?P<token>[a-zA-Z0-9_-][a-zA-Z0-9._-]{0,63})"
            matcher = re.compile(pieces[0] + token + "(?P=token)".join(pieces[1:]))
            paths = set()
            for candidate in glob.iglob(glob.escape(str(prefix)).replace("{session}", "*")):
                name = Path(candidate).name
                m = matcher.fullmatch(os.path.normcase(name))
                if m:
                    start, end = m.span("token")
                    paths.add(Path(str(path).replace("{session}", name[start:end])).resolve())
            return paths
        return {path}

    def identities(paths):
        stats = (p.stat() for p in paths if p.is_file())
        return {(s.st_dev, s.st_ino) for s in stats}

    a, b = pattern(left), pattern(right)
    if may_match(a, b):
        return True
    aa, bb = concrete_paths(a), concrete_paths(b)
    return (bool(aa & bb) or any(may_match(p, b) for p in aa) or any(may_match(a, p) for p in bb)
            or bool(identities(aa) & identities(bb)))


def _check_fanout_outputs(cfg: CollectorConfig) -> None:
    from itertools import combinations

    for r in cfg.receivers.values():
        if not r.options.get("fan_out"):
            continue
        branches = [p for p in cfg.pipelines.values() if r.name in p.receivers]
        for left, right in combinations(branches, 2):
            for name in left.exporters:
                a = cfg.exporters[name]
                for other in right.exporters:
                    b = cfg.exporters[other]
                    if name == other:
                        if a.type in ("jsonl", "stdout") and set(a.options["types"]) - DECISION_EVENT_TYPES:
                            raise ConfigError(f"exporters.{name}: use separate input-event exporters for branches "
                                              f"of {r.name!r}")
                        continue
                    shared_stdout = a.type == b.type == "stdout"
                    shared_hub = (a.type == b.type == "websocket" and "receiver" in a.options
                                  and a.options["receiver"] == b.options.get("receiver"))
                    shared_file = ("path" in a.options and "path" in b.options and
                                   _fanout_files_overlap(cfg.path(a.options["path"]), cfg.path(b.options["path"])))
                    if shared_stdout or shared_hub or shared_file:
                        raise ConfigError(f"exporters.{name} and {other}: fan-out branches need separate destinations "
                                          "or one explicitly shared decision exporter")


def _device_assets(cfg: CollectorConfig, receiver: ComponentConfig, inspect_recording: bool):
    """Yield paths as opened by the adapter. Weights are relative to the card, even for a linked card."""
    opts = receiver.options["options"]
    for key in ("path", "checkpoint"):
        if key in opts:
            yield cfg.path(opts[key])
    if "model" in opts:
        from fidetype.live.model import resolve_asset

        spec = opts["model"]
        card = resolve_asset(spec if spec.startswith("builtin:") else cfg.path(spec), ".model.json")
        yield card
        if card.is_file():
            try:
                weights = json.loads(card.read_text(encoding="utf-8"))["weights"]
                if not isinstance(weights, str) or not weights:
                    raise ValueError
            except (ValueError, KeyError, TypeError) as exc:
                raise ConfigError(f"receivers.{receiver.name}.options.model: invalid weights reference") from exc
            yield card.parent / weights
    if not inspect_recording or "path" not in opts or not cfg.path(opts["path"]).is_file():
        return
    if receiver.options["adapter"] == "mne-raw":
        # A split FIF names the next part in its header. Resolve the reader's actual
        # chain before constructing any ledger or opening a sink, without loading samples.
        try:
            from mne.io import read_raw_fif

            with read_raw_fif(cfg.path(opts["path"]), preload=False, verbose=False) as raw:
                members = list(map(Path, raw.filenames))
        except (ImportError, ValueError, RuntimeError) as exc:
            raise ConfigError(f"receivers.{receiver.name}: cannot verify FIF recording members") from exc
        yield from members
    elif receiver.options["adapter"] == "emg2qwerty":
        # HDF5 can redirect relative external storage and virtual datasets at runtime.
        # Absolute raw-storage members, like the primary file, can be checked directly.
        try:
            import h5py
            from fidetype.adapters.emg2qwerty import GROUP, TIMESERIES

            with h5py.File(cfg.path(opts["path"]), "r") as file:
                if isinstance(file.get(GROUP, getlink=True), h5py.HardLink):
                    group = file[GROUP]
                    if isinstance(group.get(TIMESERIES, getlink=True), h5py.HardLink):
                        dataset = group[TIMESERIES]
                        members = [Path(name) for name, _, _ in dataset.external or ()]
                        if not dataset.is_virtual and all(path.is_absolute() for path in members):
                            yield from members
                            return
        except (ImportError, AttributeError, KeyError, ValueError) as exc:
            raise ConfigError(f"receivers.{receiver.name}: cannot verify HDF5 recording members") from exc
        raise ConfigError(f"receivers.{receiver.name}: externally backed HDF5 input needs fresh output files")


def _device_writers(cfg: CollectorConfig):
    """Destination and whether the writer expands {session} in that path."""
    from fidetype.trust.erasure import session_path

    for ex in cfg.exporters.values():
        if "path" not in ex.options:
            continue
        path = cfg.path(ex.options["path"])
        if ex.type != "jsonl" or "{session}" not in str(path):
            yield path, False
            continue
        for pipeline in cfg.pipelines.values():
            if ex.name not in pipeline.exporters:
                continue
            for name in pipeline.receivers:
                receiver = cfg.receivers[name]
                if receiver.type == "device":
                    sid = receiver.options.get("stream_id", f"{name}-0")
                    if len(pipeline.receivers) > 1:
                        sid = f"{name}/{sid}"
                    yield Path(session_path(str(path), sid)), False
                else:
                    yield path, True
    if cfg.service.get("metrics_file"):
        yield cfg.path(cfg.service["metrics_file"]), False
    for proc in cfg.processors.values():
        opts = proc.options
        if proc.type == "provenance":
            yield cfg.path(opts["path"]), False
        if opts.get("save_profile") and "profile" in opts:
            yield cfg.path(opts["profile"]), False
        if "subject_index" in opts:
            yield cfg.path(opts["subject_index"]), False
        if "ledger" in opts:
            yield cfg.path(opts["ledger"]["path"]), False
            if "anchor" in opts["ledger"]:
                directory = cfg.path(opts["ledger"]["anchor"]["dir"])
                # Includes retention targets and the temporary file used by atomic replacement.
                for pattern in ("anchor-*.json", "anchor-*.json.tmp"):
                    for path in directory.glob(pattern):
                        yield path, False


def check_device_destinations(cfg: CollectorConfig) -> None:
    import glob

    devices = [r for r in cfg.receivers.values() if r.type == "device"]
    if not devices:
        return
    writers = list(_device_writers(cfg))
    if not writers:
        return
    # Backing files can only be overwritten through an existing destination.
    # Still compare declared asset paths even when a source has not been created.
    def existing_file(path, per_session):
        if per_session:
            expansion = glob.escape(str(path)).replace("{session}", "*")
            return any(Path(p).is_file() for p in glob.iglob(expansion))
        return path.is_file()

    existing = any(existing_file(path, per_session) for path, per_session in writers)
    for receiver in devices:
        for asset in _device_assets(cfg, receiver, existing):
            source = asset.resolve()
            for path, per_session in writers:
                if per_session and "{session}" in str(path):
                    overlap = _fanout_files_overlap(path, source)
                else:
                    overlap = path.resolve() == source or (
                        source.is_file() and path.is_file() and path.samefile(source))
                if overlap:
                    raise ConfigError(f"receivers.{receiver.name}: collector output aliases a device source file")


def _check_ranker_destinations(cfg: CollectorConfig, ranker: ComponentConfig) -> None:
    """Check concrete writers and possible per-session JSONL outputs before any component starts."""
    import glob
    import re
    from os.path import normcase

    resources = [cfg.path(ranker.options[key]).resolve() for key in ("model", "controls")]
    writers = [(cfg.path(e.options["path"]), e.type == "jsonl") for e in cfg.exporters.values()
               if "path" in e.options]
    if cfg.service.get("metrics_file"):
        writers.append((cfg.path(cfg.service["metrics_file"]), False))
    for p in cfg.processors.values():
        if p.type == "provenance":
            writers.append((cfg.path(p.options["path"]), False))
        if p.options.get("subject_index"):
            writers.append((cfg.path(p.options["subject_index"]), False))

    def aliases(path: Path) -> bool:
        resolved = path.resolve()
        return any(resolved == asset or (resolved.is_file() and asset.is_file() and resolved.samefile(asset))
                   for asset in resources)

    for path, per_session in writers:
        if per_session and "{session}" in str(path):
            from fidetype.trust.erasure import session_path

            # Exporters substitute the session before following symlinks. A literal
            # file named "{session}.log" has no bearing on the generated file name.
            template = str(path.absolute())
            parts = [re.escape(part) for part in normcase(template).split("{session}")]
            token = r"(?P<session>[a-zA-Z0-9_-][a-zA-Z0-9._-]{0,63})"
            pattern = re.compile(parts[0] + token + "(?P=session)".join(parts[1:]))
            receiver = next(iter(cfg.receivers.values()))
            stream_id = receiver.options.get("stream_id") or f"{receiver.name}-0"
            matches = aliases(Path(session_path(template, stream_id)))
            matches = matches or any(pattern.fullmatch(normcase(str(asset))) for asset in resources)
            # A differently named existing output can still be a symlink or hard link to either input.
            expansion = glob.escape(template).replace("{session}", "*")
            matches = matches or any(aliases(Path(p)) for p in glob.iglob(expansion) if pattern.fullmatch(normcase(p)))
        else:
            matches = aliases(path)
        if matches:
            raise ConfigError(f"processors.{ranker.name}: an output aliases the local model or controls file")


def parse(d: dict[str, Any], base_dir: str | PathLike[str] | None = None) -> CollectorConfig:
    """Check a configuration dict (already read from TOML or JSON)."""
    _check_keys("<config>", d, TOP_KEYS, {"pipelines"})
    service = _check_keys("service", d.get("service", {}), SERVICE_KEYS)
    _opt_enum("service", service, "log", ("info", "quiet"))
    _opt_type("service", service, "metrics_file", (str,), "a file path")
    _opt_type("service", service, "duration_s", (int, float), "a number")
    _opt_type("service", service, "max_streams", (int,), "an integer")
    _opt_type("service", service, "latency", (bool,), "true or false")
    _opt_type("service", service, "latency_budget_ms", (int, float), "a number")
    if "latency_budget_ms" in service and not service["latency_budget_ms"] > 0:
        raise ConfigError("service.latency_budget_ms: must be > 0")
    if "health" in service:
        h = _check_keys("service.health", service["health"], HEALTH_KEYS)
        h.setdefault("listen", DEFAULT_HEALTH_LISTEN)
        _listen("service.health.listen", h["listen"])
        _opt_type("service.health", h, "token_env", (str,), "the name of an environment variable")
        _opt_type("service.health", h, "allow_unauthenticated", (bool,), "true or false")
        host = h["listen"].rpartition(":")[0]
        if not is_loopback(host) and "token_env" not in h and h.get("allow_unauthenticated") is not True:
            raise ConfigError("service.health.listen: binds beyond localhost without a token; set token_env "
                              "(the environment variable that holds a bearer token for /metrics), or set "
                              "allow_unauthenticated = true to accept an open /metrics (/healthz is always open)")
    comps: dict[str, dict[str, ComponentConfig]] = {}
    for kind in ("receivers", "processors", "exporters"):
        sec = d.get(kind, {})
        if not isinstance(sec, dict):
            raise ConfigError(f"{kind}: must be a table of named components")
        comps[kind] = {name: _check_component(kind, name, c) for name, c in sec.items()}
    pls = d["pipelines"]
    if not isinstance(pls, dict) or not pls:
        raise ConfigError("pipelines: must be a table with at least one pipeline")
    used: dict[str, dict[str, str]] = {"receivers": {}, "processors": {}}
    pipelines: dict[str, PipelineConfig] = {}
    for pname, p in pls.items():
        where = f"pipelines.{pname}"
        _check_keys(where, p, PIPELINE_KEYS, {"receivers", "exporters"})
        lists = {k: _names(f"{where}.{k}", p.get(k, [])) for k in PIPELINE_KEYS}
        if not lists["receivers"]:
            raise ConfigError(f"{where}.receivers: needs at least one receiver")
        if not lists["exporters"]:
            raise ConfigError(f"{where}.exporters: needs at least one exporter")
        for k, names in lists.items():
            for i, n in enumerate(names):
                if n not in comps[k]:
                    known = ", ".join(sorted(comps[k])) or "none defined"
                    raise ConfigError(f"{where}.{k}[{i}]: unknown {k[:-1]} {n!r} (known: {known})")
                if k in used:
                    if n in used[k] and not (k == "receivers" and comps[k][n].options.get("fan_out")):
                        raise ConfigError(f"{where}.{k}[{i}]: {k[:-1]} {n!r} is already used by pipeline "
                                          f"{used[k][n]!r}; a {k[:-1]} keeps state, so define a second one")
                    used[k][n] = pname
        types = [comps["processors"][n].type for n in lists["processors"]]
        # "guard" is a trust step too (the drop-in guard): the same order rules as "trust".
        steps = ["trust" if t == "guard" else t for t in types]
        if "redact" in steps and "trust" in steps and steps.index("redact") < steps.index("trust"):
            raise ConfigError(f"{where}.processors: 'redact' comes before the trust step; the trust layer needs "
                              "the text, so put redact after trust / guard")
        for i, n in enumerate(lists["processors"]):
            c = comps["processors"][n]
            if c.type == "guard" and c.options.get("corrections"):
                receivers = lists["receivers"]
                if any(b.startswith(a + "/") for a in receivers for b in receivers):
                    raise ConfigError(f"{where}: receiver names give ambiguous qualified correction sessions")
            if c.type == "lm_rescore":
                if i == 0 or types[i - 1] != "guard":
                    raise ConfigError(f"{where}.processors: lm_rescore must directly follow guard")
                guard = comps["processors"][lists["processors"][i - 1]].options
                if "profile" in guard or "online" in guard:
                    raise ConfigError(f"{where}.processors: lm_rescore needs a fixed guard")
                for later in lists["processors"][i + 1:]:
                    step = comps["processors"][later]
                    if step.type == "redact" or (step.type == "privacy" and
                            _privacy_policy(f"processors.{later}", step.options, base_dir).text != "keep"):
                        raise ConfigError(f"{where}.processors: lm_rescore needs displayable offer text")
                receiver = comps["receivers"][lists["receivers"][0]]
                if (len(pls) != 1 or len(lists["receivers"]) != 1 or receiver.type != "lsl"
                        or not receiver.options.get("source_id") or not receiver.options.get("stop_at_end", True)):
                    raise ConfigError(f"{where}: lm_rescore needs a single live LSL session with source_id and stop_at_end")
                if receiver.options.get("events", "auto") not in ("auto", "none"):
                    raise ConfigError(f"{where}: lm_rescore needs an events inlet bound by source ID or none")
            if c.type == "provenance" and "trust" in steps and i < steps.index("trust"):
                raise ConfigError(f"{where}.processors: put 'provenance' after the trust step")
            if c.type == "guard" and c.options.get("check_frame_times"):
                for receiver in lists["receivers"]:
                    rec = comps["receivers"][receiver]
                    if rec.type == "lsl":
                        rec.producer_frame_times = True
                        for key, value in (("clock", "sender"), ("out_of_order", "error")):
                            if rec.options.setdefault(key, value) != value:
                                raise ConfigError(f"receivers.{receiver}.{key}: check_frame_times "
                                                  f"requires {value!r}")
            if c.type != "privacy":
                continue
            pol = _privacy_policy(f"processors.{n}", c.options, base_dir)
            if pol.needs_key and "key_env" not in c.options:
                raise ConfigError(f"processors.{n}: the policy hashes values; set key_env (the environment variable "
                                  "that holds the key)")
            if pol.text != "keep" and "trust" in steps and i < steps.index("trust"):
                raise ConfigError(f"{where}.processors: privacy step {n!r} removes or hashes decoded text before the "
                                  "trust step; the trust layer needs the text, so put it after trust / guard (or use "
                                  "a policy with text = \"keep\")")
        if "trust" in steps and "validate" in steps and steps.index("validate") > steps.index("trust"):
            raise ConfigError(f"{where}.processors: put 'validate' before the trust step (it checks the input "
                              "events)")
        if "trust" in steps and "segment" in steps and steps.index("segment") > steps.index("trust"):
            raise ConfigError(f"{where}.processors: put 'segment' before the trust step (it adds the boundaries "
                              "that the trust step decides on)")
        if steps.count("trust") > 1:
            raise ConfigError(f"{where}.processors: at most one trust step (trust or guard) per pipeline")
        for i, n in enumerate(lists["exporters"]):
            ex = comps["exporters"][n]
            if ex.type == "websocket" and "receiver" in ex.options:
                r = ex.options["receiver"]
                if r not in lists["receivers"] or comps["receivers"][r].type != "websocket":
                    raise ConfigError(f"exporters.{n}.receiver: {r!r} must be a websocket receiver of pipeline "
                                      f"{pname!r} (it serves /decisions on the receiver's server); leave out "
                                      "'receiver' for a standalone /decisions server")
        pipelines[pname] = PipelineConfig(pname, lists["receivers"], lists["processors"], lists["exporters"])
    _check_mixed_streams(comps, pipelines)
    otlp_sinks = {}
    for name, exporter in comps["exporters"].items():
        if exporter.type == "otlp":
            address = otlp_address(exporter.options["endpoint"])
            if address in otlp_sinks:
                raise ConfigError(f"exporters.{name}.endpoint: shares the OTLP destination of "
                                  f"exporters.{otlp_sinks[address]}; reference one exporter across pipelines")
            otlp_sinks[address] = name
    for kind in ("receivers", "processors"):
        unused = sorted(set(comps[kind]) - set(used[kind]))
        if unused:
            raise ConfigError(f"{kind}.{unused[0]}: defined but not used by any pipeline")
    cfg = CollectorConfig(service, comps["receivers"], comps["processors"], comps["exporters"], pipelines,
                          Path(base_dir) if base_dir is not None else Path.cwd())
    check_device_destinations(cfg)
    _check_fanout_outputs(cfg)
    for p in cfg.processors.values():
        if p.type == "lm_rescore":
            _check_ranker_destinations(cfg, p)
    if any(p.type == "provenance" for p in cfg.processors.values()):
        import re
        from os.path import normcase

        files = [e.options["path"] for e in cfg.exporters.values() if "path" in e.options]
        files.extend(f for r in cfg.receivers.values() for f in r.options.get("paths", []))
        if service.get("metrics_file"):
            files.append(service["metrics_file"])
        for p in cfg.processors.values():
            if "ledger" in p.options:
                files.append(p.options["ledger"]["path"])
            files.extend(p.options[k] for k in ("subject_index", "profile", "policy", "config", "guard")
                         if k in p.options)
        occupied = {cfg.path(f).resolve() for f in files}
        templates = [re.escape(normcase(str(f))).replace(re.escape("{session}"), "[a-zA-Z0-9._-]+")
                     for f in occupied if "{session}" in str(f)]
        for p in cfg.processors.values():
            if p.type == "provenance":
                path = cfg.path(p.options["path"]).resolve()
                if (path in occupied or (path.is_file() and path.stat().st_nlink > 1)
                        or any(re.fullmatch(t, normcase(str(path))) for t in templates)):
                    raise ConfigError(f"processors.{p.name}.path: use a separate provenance ledger file")
                occupied.add(path)
    if service.get("metrics_file"):
        for ex in cfg.exporters.values():
            if ex.type in ("arrow", "parquet") and (
                cfg.path(ex.options["path"]).resolve() == cfg.path(service["metrics_file"]).resolve()
            ):
                raise ConfigError(f"exporters.{ex.name}.path: shares the service.metrics_file destination")
    return cfg
