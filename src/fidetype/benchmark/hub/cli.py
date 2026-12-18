"""Hub command line (roadmap P13-06): ``python -m fidetype.benchmark.hub`` or ``fidetype hub``.

Sub-commands:

``list [--all] [--json]``
    One line per dataset version of the registry (``--all``: also candidate and withdrawn entries).
``show DATASET [--version V] [--json]``
    One registry entry: source, licence, forms, checksums, verify commands, adapters, tracks.
``instructions DATASET [--version V]``
    How to download and verify the dataset. It prints the **official source only**. The hub never downloads,
    mirrors or re-hosts data (design rule 1).
``verify DATASET --data PATH [--version V] [--form F] [--sizes-only] [--complete | --partial] [--json]``
    Size and SHA-256 of your local files against the registry. PATH is one file or the folder that holds
    them (a form with a per-file manifest: the dataset root). ``--sizes-only`` skips the hashes.
    ``--complete`` also fails when a registered file is missing. It is the default when PATH is a folder and a
    checked form has a per-file manifest; ``--partial`` turns it off (for example for a copy of some sessions).
    Files in the folders of a manifest that the manifest does not list are reported as ``extra`` (not a
    failure). Exit code 0 = every found file matches (and, if complete, none is missing); 1 = a mismatch, or a
    missing file in complete mode; 2 = no registered file found.
``check [--registry FILE | --entry FILE]``
    Check the committed registry (default), another registry file, or one dataset entry (a JSON object, for
    example from a pull request). Exit code 1 on a problem.
``recipe CARD [--json]``
    Print the rerun recipe of a score card (``rerun: no`` when it has none).
``rerun CARD --submission DIR --truth FILE [--out FILE]``
    Rerun a ``rescore``-level recipe and compare the new card with CARD (the ``rerun`` block is left out of
    the comparison). Exit code 0 = identical; 1 = different.
``rerun CARD --level replay --data PKL [--out FILE]``
    Replay the registered T15 published always-commit card and compare every archive byte.

With no sub-command the command checks the committed registry (the P13-01 behaviour).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from fidetype.benchmark import hub

_GLOB = set("*?[")


def _entry(a: argparse.Namespace) -> dict[str, Any]:
    try:
        return hub.get_dataset(a.dataset, a.version)
    except KeyError as e:
        ids = sorted({d["id"] for d in hub.load_registry()["datasets"]})
        raise SystemExit(f"{e.args[0]}; known: {', '.join(ids)}") from None


def _flags(d: Mapping[str, Any]) -> str:
    return " RESEARCH ONLY" if d["licence"].get("research_only") else ""


def cmd_list(a: argparse.Namespace) -> int:
    ds = [d for d in hub.load_registry()["datasets"] if a.all or d["status"] in ("registered", "deprecated")]
    if a.json:
        print(json.dumps([{k: d[k] for k in ("id", "version", "revision", "status", "hub_role", "modality",
                                             "language")} | {"licence": d["licence"]["spdx"],
                                                             "research_only": d["licence"]["research_only"],
                                                             "tracks": [t["track"] for t in d["tracks"]]}
                          for d in ds], indent=1))
        return 0
    print(f"{'dataset':18s} {'version':26s} {'rev':>3s}  {'status':10s} {'role':8s} {'modality':13s} "
          f"{'licence':13s} tracks")
    for d in ds:
        tracks = ", ".join(f"{t['track']} ({t['split_version']})" for t in d["tracks"])
        print(f"{d['id']:18s} {d['version']:26s} {d['revision']:>3d}  {d['status']:10s} {d.get('hub_role') or '-':8s} "
              f"{d['modality']:13s} {d['licence']['spdx']:13s} {tracks}{_flags(d)}")
    return 0


def _files(d: Mapping[str, Any]) -> list[str]:
    out = []
    for f in d["forms"]:
        for fl in f.get("files", []):
            size = f"{fl['bytes']:,} bytes" if fl.get("bytes") else "size not recorded"
            sha = f"sha256 {fl['sha256']}" if fl.get("sha256") else f"no sha256: {fl.get('note')}"
            out.append(f"  [{f['form']}] {fl['name']}  ({size}; {sha})")
        if f.get("manifest"):
            m = hub.load_manifest(f["manifest"])
            n_sha = sum(1 for x in m["files"] if x.get("sha256"))
            out.append(f"  [{f['form']}] per-file manifest {f['manifest']}: {len(m['files'])} files, "
                       f"{m.get('total_bytes', 0):,} bytes; sha256 for {n_sha} of {len(m['files'])}")
        elif not f.get("files"):
            out.append(f"  [{f['form']}] {f['description']} (no files to check)")
    return out


def cmd_show(a: argparse.Namespace) -> int:
    d = _entry(a)
    if a.json:
        print(json.dumps(d, indent=1, ensure_ascii=False))
        return 0
    lic = d["licence"]
    L = [f"{d['id']} {d['version']} (revision {d['revision']}, {d['status']}){_flags(d)}",
         f"  {d['title']}",
         f"  modality {d['modality']}, language {d['language']}, participants {d.get('participants')}, "
         f"role {d.get('hub_role') or '-'}, steward {d['steward']}",
         f"  source: {d['url']}",
         f"  citation: {d['citation']['text']}",
         f"  licence: {lic['spdx']} (research_only {lic['research_only']}, share_alike {lic['share_alike']})",
         f"  attribution: {lic['attribution']}",
         "forms and files:", *_files(d),
         "verify:"]
    for k in ("files", "units"):
        if d["verify"].get(k):
            L.append(f"  {k}: {d['verify'][k]}")
    if d.get("prepare"):
        L.append(f"prepare: {d['prepare']}")
    L.append("adapters:")
    L += [f"  [{x['form']}] {x['module']}: {x['call']} -> {x['emits']} (transports: {', '.join(x['transports'])})"
          for x in d.get("adapters", [])]
    L.append("tracks: " + ", ".join(f"{t['track']} ({t['split_version']})" for t in d["tracks"]))
    for s in d.get("same_units") or []:
        L.append(f"same units in forms {', '.join(s['forms'])}: {s.get('note')}")
    print("\n".join(L))
    return 0


def cmd_instructions(a: argparse.Namespace) -> int:
    d = _entry(a)
    dl, vf = d["download"], d["verify"]
    L = [f"# {d['id']} {d['version']}: download and verify",
         "# Fidetype never downloads, mirrors or re-hosts this data. Get every file from the official source.",
         f"source:      {d['url']}",
         f"citation:    {d['citation']['text']}",
         f"licence:     {d['licence']['spdx']} ({d['licence']['source_text']})"
         + ("  -- RESEARCH ONLY: results and weights are non-commercial" if d["licence"]["research_only"] else ""),
         f"attribution: {d['licence']['attribution']}",
         f"login:       {'required' if dl.get('login_required') else 'not required'}",
         "",
         "1. Download (official source only):",
         f"   {dl['instructions']}",
         "2. Check the files:",
         f"   python -m fidetype.benchmark.hub verify {d['id']} --data <path>"]
    if vf.get("files"):
        L.append(f"   (same check by hand: {vf['files']})")
    L += [*_files(d)]
    n = 3
    if vf.get("units"):
        L += [f"{n}. Check the split units:", f"   {vf['units']}"]
        n += 1
    if d.get("prepare"):
        L += [f"{n}. Build the local cache (never commit it):", f"   {d['prepare']}"]
    L.append(f"Privacy: {d['personal_data'].get('note')}")
    print("\n".join(L))
    return 0


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def _check_one(row: dict[str, Any], p: Path, fl: Mapping[str, Any], sizes_only: bool) -> dict[str, Any]:
    if not p.is_file():
        return row | {"status": "missing", "path": str(p)}
    size = p.stat().st_size
    row["bytes"] = size
    if fl.get("bytes") is not None and size != fl["bytes"]:
        return row | {"status": "size-mismatch", "expected_bytes": fl["bytes"]}
    if sizes_only:
        return row | {"status": "size-ok"}
    if not fl.get("sha256"):
        return row | {"status": "no-checksum", "note": fl.get("note")}
    got = sha256_file(p)
    return row | {"status": "ok" if got == fl["sha256"] else "sha256-mismatch", "sha256": got}


def extra_files(d: Mapping[str, Any], data: str | Path, form: str | None = None) -> list[dict[str, Any]]:
    """Local files that a per-file manifest does not list, in the folders where the manifest has files (not
    recursive, so other forms and other folders of the dataset root are not reported). ``data`` must be the
    dataset root folder; one row per extra file, status ``extra``."""
    data = Path(data)
    if not data.is_dir():
        return []
    rows = []
    for f in d["forms"]:
        if (form and f["form"] != form) or not f.get("manifest"):
            continue
        names = {fl["name"] for fl in hub.load_manifest(f["manifest"])["files"]}
        dirs = sorted({n.rsplit("/", 1)[0] if "/" in n else "" for n in names})
        for sub in dirs:
            folder = data / sub if sub else data
            if not folder.is_dir():
                continue
            for p in sorted(folder.iterdir()):
                rel = f"{sub}/{p.name}" if sub else p.name
                if p.is_file() and rel not in names:
                    rows.append({"form": f["form"], "name": rel, "status": "extra"})
    return rows


def verify_files(d: Mapping[str, Any], data: str | Path, form: str | None = None,
                 sizes_only: bool = False) -> list[dict[str, Any]]:
    """Check local files against the registry entry ``d``. One row per registered file.

    A form with a per-file manifest (key ``manifest``) gives one row per manifest file; ``data`` is then the
    dataset root (the names are relative to it), or one file of the form.

    Status: ``ok``, ``size-mismatch``, ``sha256-mismatch``, ``missing``, ``no-checksum`` (found, but the registry
    has no SHA-256), ``size-ok`` (``sizes_only``: the size matches, no hash computed), ``not-checkable`` (a
    pattern of many files and no per-file manifest)."""
    data = Path(data)
    rows = []
    for f in d["forms"]:
        if form and f["form"] != form:
            continue
        if f.get("manifest"):
            m = hub.load_manifest(f["manifest"])
            for fl in m["files"]:
                row = {"form": f["form"], "name": fl["name"]}
                if data.is_file():
                    if data.as_posix() != fl["name"] and not data.as_posix().endswith("/" + fl["name"]):
                        continue
                    p = data
                else:
                    p = data / fl["name"]
                rows.append(_check_one(row, p, {**fl, "note": fl.get("note") or m.get("note")}, sizes_only))
            continue
        for fl in f.get("files", []):
            name = fl["name"]
            row: dict[str, Any] = {"form": f["form"], "name": name}
            if _GLOB & set(name):
                rows.append(row | {"status": "not-checkable", "note": fl.get("note")})
                continue
            p = data if data.is_file() else data / name
            if data.is_file() and data.name != Path(name).name:
                continue  # one file given: check only its own registry row
            rows.append(_check_one(row, p, fl, sizes_only))
    return rows


#: With more rows than this, ``verify`` prints only the rows that are not ``ok`` / ``size-ok`` plus a count.
_MAX_LINES = 20


def cmd_verify(a: argparse.Namespace) -> int:
    d = _entry(a)
    if not Path(a.data).exists():
        raise SystemExit(f"{a.data}: no such file or folder")
    rows = verify_files(d, a.data, a.form, sizes_only=a.sizes_only)
    manifest_forms = [f for f in d["forms"] if f.get("manifest") and (not a.form or f["form"] == a.form)]
    folder = Path(a.data).is_dir()
    complete = a.complete if a.complete is not None else bool(folder and manifest_forms)
    extra = extra_files(d, a.data, a.form) if folder else []
    found = [r for r in rows if r["status"] not in ("missing", "not-checkable")]
    bad = [r for r in rows if r["status"].endswith("mismatch")]
    missing = [r for r in rows if r["status"] == "missing"]
    code = 1 if bad or (complete and missing and found) else (0 if found else 2)
    if a.json:
        print(json.dumps({"dataset": d["id"], "version": d["version"], "complete_mode": complete, "files": rows,
                          "extra": extra, "exit": code}, indent=1))
        return code
    rows = rows + extra
    show = rows if len(rows) <= _MAX_LINES else [r for r in rows if r["status"] not in ("ok", "size-ok")]
    for r in show:
        detail = r.get("note") or r.get("path") or ""
        print(f"{r['status']:16s} [{r['form']}] {r['name']}" + (f"  ({detail})" if detail else ""))
    if len(rows) > _MAX_LINES:
        counts: dict[str, int] = {}
        for r in rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(f"{len(rows)} registered files: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    if not rows:
        print("no registered file matches this path")
    if d["verify"].get("units"):
        print(f"next: check the split units with\n  {d['verify']['units']}")
    if extra:
        print(f"{len(extra)} local files are not in the manifest (status extra; not a failure)")
    if code == 1 and not bad:
        msg = (f"FAIL: {len(missing)} of {len(rows) - len(extra)} registered files are missing (complete mode; "
               "use --partial to check a partial copy)")
    elif code == 0 and missing:
        msg = f"OK: every found file matches the registry ({len(missing)} registered files not checked: missing)"
    else:
        msg = {0: "OK: every found file matches the registry", 1: "FAIL: a file does not match the registry",
               2: "no registered file found at this path"}[code]
    print(msg, file=sys.stderr)
    return code


def cmd_check(a: argparse.Namespace) -> int:
    if a.entry:
        errs = hub.check_dataset(json.loads(Path(a.entry).read_text(encoding="utf-8")))
        name = a.entry
    else:
        reg = json.loads(Path(a.registry).read_text(encoding="utf-8")) if a.registry else hub.load_registry()
        errs = hub.check_registry(reg)
        name = a.registry or hub.REGISTRY_FILE
    for e in errs:
        print(e, file=sys.stderr)
    if not errs:
        print(f"{name}: OK")
    return 1 if errs else 0


def _card(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_recipe(a: argparse.Namespace) -> int:
    from fidetype.benchmark.hub.recipe import check_recipe, recipe_text

    card = _card(a.card)
    r = card.get("rerun")
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        print(recipe_text(r))
    errs = check_recipe(r) if r else []
    for e in errs:
        print(e, file=sys.stderr)
    return 1 if errs else 0


def cmd_rerun(a: argparse.Namespace) -> int:
    if a.level == "replay":
        if a.data is None:
            a.usage_error("--level replay requires --data")
        if a.truth is not None:
            a.usage_error("--truth is for rescore; replay rebuilds truth from --data")
        from fidetype.benchmark.hub.card_replay import rerun_card

        try:
            return rerun_card(a.card, a.data, submission=a.submission, out=a.out)
        except (ValueError, OSError, LookupError) as exc:
            print(f"hub rerun: {exc}", file=sys.stderr)
            return 1

    if a.data is not None:
        a.usage_error("--data requires --level replay")
    if a.submission is None or a.truth is None:
        a.usage_error("rescore requires --submission and --truth")
    from fidetype.benchmark.hub.recipe import card_json, rescore

    out = rescore(_card(a.card), a.submission, a.truth)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(card_json(out["card"]), encoding="utf-8")
    if out["same"]:
        print(f"{a.card}: rerun gives the same card (byte for byte, rerun block left out)")
        return 0
    print(f"{a.card}: rerun gives a DIFFERENT card; keys: {', '.join(out['diff']) or '(formatting only)'}")
    return 1


def cmd_replay(a: argparse.Namespace) -> int:
    from zipfile import BadZipFile

    from fidetype.benchmark.hub.replay import replay

    try:
        out = a.out or Path("hub-replay") / a.track / a.split
        count = replay(a.dataset, a.track, a.data, a.split, out, a.decoder_inputs, a.cache, a.sentences)
    except (BadZipFile, EOFError) as exc:
        print(f"hub replay: incomplete or invalid input archive ({type(exc).__name__})", file=sys.stderr)
        return 1
    except (ValueError, LookupError, OSError) as exc:
        print(f"hub replay: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {count} streams to {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m fidetype.benchmark.hub",
                                 description="Benchmark hub: dataset registry tools and rerun recipes (metadata "
                                             "only; the hub never downloads or re-hosts data).")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("list", help="list the registry datasets")
    p.add_argument("--all", action="store_true", help="also candidate and withdrawn entries")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_list)
    for name, fn, help_ in (("show", cmd_show, "show one dataset entry"),
                            ("instructions", cmd_instructions,
                             "print the download and verify steps (official source only; never downloads)")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("dataset")
        p.add_argument("--version", default=None, help="upstream version (default: the newest listed)")
        if name == "show":
            p.add_argument("--json", action="store_true")
        p.set_defaults(fn=fn)
    p = sub.add_parser("verify", help="check local files against the registry sizes and SHA-256")
    p.add_argument("dataset")
    p.add_argument("--data", required=True, help="one downloaded file, or the folder that holds the files")
    p.add_argument("--version", default=None)
    p.add_argument("--form", default=None, help="check one form only (for example pkl)")
    p.add_argument("--sizes-only", action="store_true",
                   help="compare file sizes only (fast; no SHA-256), for example for a first check of a large copy")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--complete", dest="complete", action="store_true", default=None,
                   help="fail when a registered file is missing (default for a folder and a per-file manifest)")
    g.add_argument("--partial", dest="complete", action="store_false",
                   help="do not fail on missing files (check a partial copy)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("check", help="check the registry or one dataset entry")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--registry", default=None, help="a registry JSON file (default: the committed one)")
    g.add_argument("--entry", default=None, help="one dataset entry JSON file")
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser("recipe", help="print the rerun recipe of a score card")
    p.add_argument("card")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_recipe)
    p = sub.add_parser("replay", help="write one local NTS JSON Lines stream per registered split unit")
    p.add_argument("dataset")
    p.add_argument("--data", type=Path, required=True, help="local registered data or prepared MEG cache")
    p.add_argument("--track", required=True)
    p.add_argument("--split", default="test")
    p.add_argument("--out", type=Path, help="new output directory (default: hub-replay/TRACK/SPLIT)")
    p.add_argument("--decoder-inputs", type=Path, help="MEG or Toronto per-unit NPZ directory (default: DATA/replay-inputs)")
    p.add_argument("--cache", help="Toronto window cache")
    p.add_argument("--sentences", help="Toronto held-out sentence list")
    p.set_defaults(fn=cmd_replay)
    p = sub.add_parser("rerun", help="rescore a submission or replay a supported card from source data")
    p.add_argument("card")
    p.add_argument("--level", choices=("rescore", "replay"), default="rescore", help="default: rescore")
    p.add_argument("--submission", help="required for rescore; optional original manifest directory for replay")
    p.add_argument("--truth", help="required for rescore: the local truth file")
    p.add_argument("--data", help="required for replay: the registered T15 pickle or its directory")
    p.add_argument("--out", help="write the result card here (replay requires a new file)")
    p.set_defaults(fn=cmd_rerun, usage_error=p.error)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if not getattr(a, "fn", None):
        return cmd_check(argparse.Namespace(entry=None, registry=None))
    return int(a.fn(a))
