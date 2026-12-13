"""Generate the SDK matrix inside a local site preview with its conformance assets."""

import argparse
from collections import Counter
import hashlib
from html import escape
import json
from pathlib import Path


SDKS = {"python": "Python", "typescript": "TypeScript", "rust": "Rust"}
PROFILES = ("v0.1", "fep-0001", "fep-0002", "fep-0003", "fep-0004", "fep-0005")
LEVELS = ("core", "trust-ready", "provenance")
UNKNOWN = "Unmeasured"
OUTCOMES = ("accept", "reject", "accept (not ok)", "reject (not ok)", "missing")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_rows(rows, key):
    ids = [row[key] for row in rows]
    require(all(isinstance(i, str) and i for i in ids) and len(ids) == len(set(ids)),
            f"Invalid or repeated {key} in evidence")


def kit_counts(report):
    require(report["schema"] == "fidetype.nts-conform.kit-report/1"
            and report["level"]["class"] == "consumer", "Expected a consumer kit report")
    rows = report["entries"]
    check_rows(rows, "id")
    counts = {}
    for row in rows:
        profile, level = row["profile"], row.get("stream_level")
        require(profile in PROFILES and (level is None or level in LEVELS), "Unknown kit group")
        require(type(row["ok"]) is bool, "Expected a measured kit outcome")
        count = counts.setdefault((profile, level), Counter())
        count["total"] += 1
        count["passed"] += row["ok"]
        if level and "level_actual" not in row:
            count["unchecked"] += 1
    require(report["total"] == len(rows) and report["passed"] == sum(r["ok"] for r in rows),
            "Kit totals disagree with entries")
    return counts


def agreement(report):
    require(report["schema"] == "fidetype.sdk-ts.cross-check/1", "Expected SDK cross-check output")
    profiles = report["profiles"]
    check_rows(profiles, "profile")
    summary = {}
    for profile in profiles:
        name, rows = profile["profile"], profile["rows"]
        require(name in PROFILES and profile["vectors"] == len(rows), "Unexpected cross-check profile or size")
        check_rows(rows, "id")
        rust_run = "rust_agree" in profile
        pairs = {lang: {"matched": 0, "compared": 0}
                 for lang in (("typescript", "rust") if rust_run else ("typescript",))}
        joint_matches = 0
        for row in rows:
            python, ts = row.get("python"), row.get("typescript")
            require(python in OUTCOMES and ts in OUTCOMES, "Missing or invalid SDK verdict")
            # Python-only rows carry its bare verdict and omit Rust even during a Rust run.
            require(ts != "missing" or python in ("accept", "reject"), "Invalid Python-only row")
            compare_rust = rust_run and ts != "missing"
            require(("rust" in row) == compare_rust and ("rust_agrees" in row) == compare_rust,
                    "Unexpected or missing Rust result")
            joint = True
            for lang in (("typescript", "rust") if compare_rust else ("typescript",)):
                result = row[lang]
                require(result in OUTCOMES, "Invalid SDK verdict")
                matched = python != "missing" and python == result
                require(row.get(lang + "_agrees") is matched, "Contradictory pair outcomes")
                pairs[lang]["matched"] += matched
                pairs[lang]["compared"] += 1
                joint = joint and matched
            require(row.get("agree") is joint, "Contradictory row agreement")
            joint_matches += joint
        for lang, counts in pairs.items():
            require(counts["matched"] == profile[lang + "_agree"], "Inconsistent pair outcomes")
        require(joint_matches == profile.get("agree"), "Inconsistent profile agreement")
        summary[name] = {"rows": len(rows), "pairs": pairs}
    return summary


def table(headers, rows):
    head = "".join(f'<th scope="col">{h}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def generate(site, cross_check=None):
    site = Path(site)
    dest = site / "conformance/compliance-matrix"
    status, matrix = [], []
    for sdk, label in SDKS.items():
        filename = f"fidetype-{sdk}.kit-report.json"
        source = site / "conformance/certified" / filename
        counts = {}
        if source.is_file():
            report = json.loads(source.read_bytes())
            counts = kit_counts(report)
            level = report["level"]["level"]
            require(level in (None, "core", "full", "trust-ready"), "Unknown consumer level")
            scope = level or "None reached"
            if "note" in report["level"]:
                scope += " (partial run)"
            status.append([label, escape(report["spec"]), escape(report["kit_version"]),
                           scope, f'<a href="../certified/{filename}">Kit report</a>'])
        else:
            status.append([label, UNKNOWN, UNKNOWN, UNKNOWN, "Report unavailable"])
        for profile in PROFILES:
            cells = []
            for level in (*LEVELS, None):
                count = counts.get((profile, level))
                cell = UNKNOWN
                if count:
                    cell = f'{count["passed"]}/{count["total"]}'
                    if count["unchecked"]:
                        cell += f' ({count["unchecked"]} without level check)'
                cells.append(cell)
            matrix.append([label, profile, *cells])

    parity = "<p>No cross-check output supplied. Pairwise agreement is unknown.</p>"
    evidence = None
    if cross_check is not None:
        raw = Path(cross_check).read_bytes()
        summary = agreement(json.loads(raw))
        evidence = {"input_sha256": hashlib.sha256(raw).hexdigest(), "profiles": summary}
        rows = []
        for profile in PROFILES:
            measured = summary.get(profile, {})
            cells = []
            for lang in ("typescript", "rust"):
                pair = measured.get("pairs", {}).get(lang)
                cells.append(f'{pair["matched"]}/{pair["compared"]}' if pair and pair["compared"] else UNKNOWN)
            rows.append([profile, measured.get("rows", UNKNOWN), *cells])
        parity = (table(["Profile", "Reported vector rows", "TypeScript vs Python", "Rust vs Python"], rows)
                  + '<p><a href="agreement.json">Measured pair counts and source file SHA-256</a></p>')

    html = """<!doctype html><html lang="en"><meta charset="utf-8">
<title>SDK compliance matrix | Fidetype</title><main><h1>SDK compliance matrix</h1>"""
    if (dest.parent / "index.html").is_file():
        html += '<p><a href="../index.html">Conformance registry and evidence</a></p>'
    html += '<h2>SDK status</h2><p>The consumer level applies to the whole reported kit run.</p>'
    html += table(["SDK", "Specification", "Kit version", "Reported consumer level", "Evidence"], status)
    html += """<h2>Kit outcomes by vector profile and expected stream level</h2>
<p>Each cell counts passing entries over reported entries in that group. An expected rejection
can pass. The Python reference also checks producer diagnostics. Unmeasured means the report
or group is absent. These runs cover the listed vectors only.</p>"""
    html += table(["SDK", "Vector profile", *LEVELS, "No expected stream level"], matrix)
    html += """<h2>Cross-SDK agreement</h2><p>Cells count equal verdict and check status over
pair comparisons recorded by the cross-check. Two implementations can agree on a failing vector.
Skipped pairs are unmeasured. The runner enumerates TypeScript and Python vector IDs.</p>"""
    html += parity + "</main></html>\n"
    dest.mkdir(parents=True, exist_ok=False)
    if evidence is not None:
        (dest / "agreement.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    (dest / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--cross-check", type=Path, help="Measured cross-check.mjs --json output")
    args = parser.parse_args()
    generate(args.site, args.cross_check)
