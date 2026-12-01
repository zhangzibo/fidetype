"""``python -m fidetype.devices``: device profiles on the command line.

    python -m fidetype.devices list [--json] [--path brainflow|lsl|plugin|none]
    python -m fidetype.devices show muse-2
    python -m fidetype.devices check [ID ...]        # profiles vs the installed BrainFlow ([brainflow])
    python -m fidetype.devices scan [--wait 2]       # visible LSL streams and the profiles that fit ([lsl])
    python -m fidetype.devices live muse-2 [--dry-run] [--stream-name N] -- [fidetype live options]
    python -m fidetype.devices table [--write FILE | --check FILE]   # the docs table

Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from fidetype.devices.profiles import ACCESS, PATHS, PROFILES, DeviceProfile, get_profile

BEGIN = "<!-- BEGIN device table: made by `python -m fidetype.devices table --write`. Do not edit by hand. -->"
END = "<!-- END device table -->"

ACCESS_TEXT = {
    "open": "No",
    "vendor-library": "No (BrainFlow loads a closed vendor library)",
    "account-setup": "Once: a free account to switch on the local output",
    "account-or-licence": "**Yes**",
    "not-reachable": "-",
}
PATH_TEXT = {"brainflow": "BrainFlow", "lsl": "LSL", "plugin": "vendor SDK (plugin, later)", "none": "none"}


def _how(p: DeviceProfile) -> str:
    if p.path == "brainflow":
        s = f"board `{p.brainflow_board}`"
        if p.brainflow_kind != "eeg":
            s += f", {p.brainflow_kind.upper()} rows"
        return s + (f"; connect with {p.connect_with}" if p.connect_with else "")
    if p.path == "lsl":
        bits = [p.bridge]
        if p.lsl_type:
            bits.append(f"stream type `{p.lsl_type}`")
        return ", ".join(bits)
    return p.bridge


def _signal(p: DeviceProfile) -> str:
    n = p.channel_count
    ch = f"{n} ch" if n else "-"
    rate = f"{p.sample_rate:g} Hz" if p.sample_rate else "-"
    return f"{p.modality.upper()}, {ch}, {rate}"


def _links(p: DeviceProfile) -> str:
    return ", ".join(f"[{i + 1}]({u})" for i, u in enumerate(p.refs)) or "-"


def table_markdown() -> str:
    """The "which device works how" tables (Markdown) between the BEGIN and END markers."""
    head = ("| Device | Path | How | Signal | Account or paid licence? | Bridge licence, cost | Profile | Notes | Refs |\n"
            "|---|---|---|---|---|---|---|---|---|")

    def row(p: DeviceProfile) -> str:
        cells = [p.device, PATH_TEXT[p.path], _how(p), _signal(p), ACCESS_TEXT[p.access],
                 f"{p.bridge_licence}, {p.bridge_cost}", f"`{p.id}`", p.notes, _links(p)]
        return "| " + " | ".join(c.replace("|", "/") for c in cells) + " |"

    groups = [
        ("Works with no vendor account and no paid licence",
         [p for p in PROFILES if p.reachable and p.no_account and not p.synthetic]),
        ("Works after a one-time set-up with a free vendor account",
         [p for p in PROFILES if p.reachable and p.access == "account-setup"]),
        ("Works only with a paid licence or a vendor account",
         [p for p in PROFILES if p.reachable and p.access == "account-or-licence"]),
        ("Vendor SDK only: optional plugin, later (no code in Fidetype)", [p for p in PROFILES if p.path == "plugin"]),
        ("No known open path", [p for p in PROFILES if p.path == "none"]),
        ("Test with no device", [p for p in PROFILES if p.synthetic]),
    ]
    out = [BEGIN, ""]
    for title, rows in groups:
        if not rows:
            continue
        out += [f"### {title}", "", head] + [row(p) for p in rows] + [""]
    def n(f) -> int:  # noqa: ANN001
        return sum(1 for p in PROFILES if f(p))

    out += [f"{len(PROFILES)} profiles: {n(lambda p: p.reachable and p.no_account and not p.synthetic)} work with no "
            f"account, {n(lambda p: p.reachable and p.access == 'account-setup')} need a one-time free account, "
            f"{n(lambda p: p.reachable and p.access == 'account-or-licence')} need a paid licence or an account, "
            f"{n(lambda p: p.path == 'plugin')} wait for a vendor plugin, {n(lambda p: p.path == 'none')} have no "
            f"known path, {n(lambda p: p.synthetic)} are for tests.", "", END]
    return "\n".join(out)


def splice(text: str, table: str) -> str:
    """Replace the part between the markers of ``text`` with ``table``."""
    i, j = text.find(BEGIN), text.find(END)
    if i < 0 or j < i:
        raise ValueError("the page has no device-table markers")
    return text[:i] + table + text[j + len(END):]


def _cmd_list(a: argparse.Namespace) -> int:
    ps = [p for p in PROFILES if (a.path is None or p.path == a.path) and (a.access is None or p.access == a.access)]
    if a.json:
        print(json.dumps([p.as_dict() for p in ps], indent=2))
        return 0
    for p in ps:
        print(f"{p.id:<24} {p.path:<10} {p.access:<19} {_signal(p):<22} {p.device}")
    return 0


def _cmd_show(a: argparse.Namespace) -> int:
    print(json.dumps(get_profile(a.id).as_dict(), indent=2))
    return 0


def _cmd_check(a: argparse.Namespace) -> int:
    from fidetype.devices.connect import check_board

    ids = a.ids or [p.id for p in PROFILES if p.path == "brainflow"]
    bad = 0
    for i in ids:
        try:
            c = check_board(i)
        except (ValueError, ImportError) as e:
            print(f"{i:<24} SKIP {e}")
            continue
        state = "ok" if c.ok else "DIFF " + "; ".join(c.problems)
        print(f"{i:<24} board {c.board_id:>3} {c.board_name:<14} {c.channels:>3} ch {c.sample_rate:>6g} Hz  {state}")
        bad += not c.ok
    return 1 if bad else 0


def _cmd_scan(a: argparse.Namespace) -> int:
    from fidetype.adapters.lsl import list_streams
    from fidetype.devices.connect import match_stream

    streams = list_streams(a.wait)
    if not streams:
        print("no LSL streams visible")
        return 1
    for si in streams:
        ms = match_stream(si)
        fit = ", ".join(m.profile.id + (f" ({'; '.join(m.warnings)})" if m.warnings else "") for m in ms) or "-"
        print(f"{si.name!r} type {si.type!r}, {si.channel_count} ch, {si.nominal_srate:g} Hz: {fit}")
    return 0


def _cmd_live(a: argparse.Namespace, rest: list[str]) -> int:
    from fidetype.devices.connect import DeviceNotReachable, find_stream, live_args

    p = get_profile(a.id)
    try:
        args = live_args(p, a.stream_name)
        if p.path == "lsl" and not a.dry_run:
            m = find_stream(p, name=a.stream_name, wait_s=a.wait)
            for w in m.warnings:
                print(f"warning: {w}", file=sys.stderr)
            if m.stream.source_id:
                args += ["--source-id", m.stream.source_id]
            elif not a.stream_name:
                args += ["--stream-name", m.stream.name]
    except (DeviceNotReachable, LookupError, ValueError, ImportError) as e:
        print(f"fidetype devices: {e}", file=sys.stderr)
        return 2
    if any(x == "--preset" or x.startswith("--preset=") for x in rest) and not any(
            x == "--device-profile" or x.startswith("--device-profile=") for x in rest):
        args += ["--device-profile", p.id]  # for fidetype live --preset auto
    args += rest
    if a.dry_run:
        print("fidetype live " + " ".join(args))
        return 0
    from fidetype.live.__main__ import main as live_main

    return live_main(args)


def _cmd_table(a: argparse.Namespace) -> int:
    t = table_markdown()
    if a.write or a.check:
        path = Path(a.write or a.check)
        text = path.read_text(encoding="utf-8")
        new = splice(text, t)
        if a.check:
            if new != text:
                print(f"{path}: the device table is out of date; run python -m fidetype.devices table --write {path}",
                      file=sys.stderr)
                return 1
            return 0
        path.write_text(new, encoding="utf-8", newline="\n")
        return 0
    print(t)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    rest: list[str] = []
    if "--" in argv:
        k = argv.index("--")
        argv, rest = argv[:k], argv[k + 1:]
    ap = argparse.ArgumentParser(prog="fidetype devices", description="Consumer EEG / EMG device profiles "
                                 "(BrainFlow and LSL paths). Docs: docs/consumer-devices.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list", help="list the profiles")
    s.add_argument("--json", action="store_true")
    s.add_argument("--path", choices=PATHS)
    s.add_argument("--access", choices=ACCESS)
    s = sub.add_parser("show", help="one profile as JSON")
    s.add_argument("id")
    s = sub.add_parser("check", help="compare BrainFlow profiles with the installed BrainFlow ([brainflow])")
    s.add_argument("ids", nargs="*")
    s = sub.add_parser("scan", help="visible LSL streams and the profiles that fit them ([lsl])")
    s.add_argument("--wait", type=float, default=2.0)
    s = sub.add_parser("live", help="run fidetype live on a device profile (options after -- go to fidetype live)")
    s.add_argument("id")
    s.add_argument("--stream-name", help="LSL profiles: the exact stream name, when several streams fit")
    s.add_argument("--wait", type=float, default=2.0, help="LSL profiles: seconds to look for streams")
    s.add_argument("--dry-run", action="store_true", help="print the fidetype live command; do not run it")
    s = sub.add_parser("table", help="print the docs table (Markdown)")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--write", metavar="FILE", help="replace the table between the markers of FILE")
    g.add_argument("--check", metavar="FILE", help="exit 1 if the table in FILE is out of date")
    a = ap.parse_args(argv)
    if a.cmd == "live":
        return _cmd_live(a, rest)
    if rest:
        ap.error("options after -- are only for 'live'")
    try:
        return {"list": _cmd_list, "show": _cmd_show, "check": _cmd_check, "scan": _cmd_scan,
                "table": _cmd_table}[a.cmd](a)
    except KeyError as e:
        print(f"fidetype devices: {e.args[0]}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
