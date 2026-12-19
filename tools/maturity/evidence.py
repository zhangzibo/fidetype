"""Compare declared maturity checks with inspectable evidence in a checkout."""

import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tomllib

import yaml


ROOT = Path(__file__).resolve().parents[2]
ASSESSMENT = "docs/maturity-levels.json"
WORKFLOW = ".github/workflows/tests.yml"
LEVELS = {"beta": "Beta", "rc": "Release Candidate", "stable": "Stable"}
PYTHON_COMPONENTS = {"trust-layer", "python-sdk", "collector", "benchmark", "pretrained-decoders",
                     "typing-page", "devices", "aac-bridge"}
POLICY = "docs/versioning.md"
DECLARATION = "A deprecated public name keeps working, with a warning, for at least one minor release before it is removed."
KIT = "spec/conformance/kit"
# When tools/conformance/certify.py last produced the three reports (NTS 1.0 RC5 kit of
# 3d102a2f, re-certified for P18-10), the index and the 36 tested inputs had this digest.
# The reports themselves do not contain input digests. A kit change makes the derived
# state unknown until the reports are produced again and this digest is updated.
REPORTED_KIT = "4883def91e88f2cd0795f46163b301dd1504d6262432adca32f5ecc45b25eaf3"
# These signatures bind the local guide executions to their reviewed test bodies.
# Guide and workflow placement are checked separately. Unrelated test edits are ignored.
REVIEWED_TESTS = {
    "test_collector_guide": "fe9c46dc474d2b11a21672623b0676068e547cf15a82da3181612e04f21e2663",
    "test_pretrained_guide_empty_cache": "3fc93bb89a5b465896b724509b087b50946f05d8bb171255964000c94ff8bfdc",
    "test_rust_sdk_writer_guide": "bf6e5e76bff74ef769e2344fd7b475d633aa7d372639669908d9278b50d4c48a",
    "test_on_device_guide": "24b3290ef846089717d6f90efb5b7c74453760746c82a3bae492e6eb9376cf80",
    "rust_consumer": "27b81524717f8dfe67431c8443556b81baed65cb48b20dfac2920c2a59c7148d",
    "guide_example": "24b6f4d50669e444634582e9cdb8c7f96250163a9278e25887366118e09fb7a9",
}
VALIDATORS = {
    "python-sdk": ("python", "reference (fidetype Python: consumer + producer check)"),
    "typescript-sdk": ("typescript", "node sdk/typescript/bin/fidetype-ts.mjs consume --profile {profile} --level {level} {path}"),
    "rust-sdk": ("rust", "fidetype-rs consume --profile {profile} --level {level} {path}"),
}


def text(root, path):
    return (root / path).read_text(encoding="utf-8")


def markdown(root, path):
    # Code samples and hidden comments are not declarations of policy or limits.
    page = re.sub(r"<!--.*?-->", "", text(root, path), flags=re.S)
    return re.sub(r"(?ms)^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", page)


def limits(page):
    for section in re.finditer(r"(?m)^#{1,6} (?:\d+\. )?(?:Known limits|Open items|Limits|What is NOT guaranteed)\s*$", page):
        body = re.split(r"(?m)^#{1,6} ", page[section.end():], maxsplit=1)[0]
        if re.search(r"[A-Za-z]", body):
            return True
    # The device guide gives limits per row instead of collecting them under a heading.
    lines = page.splitlines()
    for i, line in enumerate(lines):
        cells = [value.strip() for value in line.strip("|").split("|")]
        if line.startswith("|") and "Known limits" in cells:
            column = cells.index("Known limits")
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                values = row.strip("|").split("|")
                if column < len(values) and re.search(r"[A-Za-z]", values[column]):
                    return True
    return False


def version(root, component):
    if component == "typescript-sdk":
        path = "sdk/typescript/package.json"
        return json.loads(text(root, path))["version"], path
    if component in {"rust-sdk", "on-device-trust-core"}:
        path = "sdk/rust/Cargo.toml"
        return tomllib.loads(text(root, path))["package"]["version"], path
    if component not in PYTHON_COMPONENTS:
        raise ValueError(f"no reviewed package mapping for {component}")
    path = "src/fidetype/__init__.py"
    for node in ast.parse(text(root, path)).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets):
            return ast.literal_eval(node.value), path
    raise ValueError(f"{path}: missing literal package version")


def has_test(root, path, name, required_endpoints=()):
    for node in ast.parse(text(root, path)).body:
        if not isinstance(node, ast.FunctionDef) or node.name != name:
            continue
        if any(re.search(r"\b(skip|skipif|xfail)\b", ast.unparse(dec)) for dec in node.decorator_list):
            return False
        if not any(isinstance(n, ast.Assert) for n in ast.walk(node)):
            return False
        calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)
                 and ast.unparse(n.func) == "urllib.request.urlopen"]
        return all(any(isinstance(value, ast.Constant) and value.value == endpoint
                       for call in calls for value in ast.walk(call)) for endpoint in required_endpoints)
    return False


def ci_commands(workflow, job_name, directory):
    """Recognize unconditional steps and the project's ordinary changes gate."""
    events = workflow.get("on", {})
    if not isinstance(events, dict) or events.get("push") != {"branches": ["main"]} or events.get("pull_request") != "":
        return set()
    jobs = workflow["jobs"]
    job = jobs.get(job_name, {})
    gate = job.get("if")
    if gate or job.get("needs"):
        changes = jobs.get("changes", {})
        # The filter is executable code. Its reviewed records-only exclusion also
        # requires a previously green commit; an arbitrary replacement needs review.
        filter_hash = sha256(json.dumps(changes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if (gate != "needs.changes.outputs.run == 'true'" or job.get("needs") != "changes" or "if" in changes
                or filter_hash != "fbd9d2d38441a29850f637a233284c4269ec6c50ea2b1bd1f99de9f5aaa1ccb9"):
            return set()
    if job.get("continue-on-error", "false") != "false":
        return set()
    defaults = {**workflow.get("defaults", {}).get("run", {}), **job.get("defaults", {}).get("run", {})}
    default_dir = defaults.get("working-directory", ".")
    result = set()
    for step in job.get("steps", []):
        if "if" in step or step.get("continue-on-error", "false") != "false":
            continue
        if step.get("working-directory", default_dir) != directory or step.get("shell", defaults.get("shell")) not in (None, "bash"):
            continue
        # Match the whole run step. An echoed or conditionally executed command is not the job.
        result.add(step.get("run", "").strip())
    return result


def weights(root):
    directory = "src/fidetype/pretrained/manifests"
    files = sorted((root / directory).glob("*.json"))
    if not files:
        raise ValueError(f"{directory}: empty inventory")
    for file in files:
        card = json.loads(file.read_text(encoding="utf-8"))
        if card["status"] != "available":
            continue
        entries = [row for row in card["files"] if row["role"] == "weights"]
        if not entries or any(not row.get("url") or not re.fullmatch(r"[a-fA-F0-9]{64}", row.get("sha256", "")) for row in entries):
            return "unmet", f"{directory}/{file.name}", "An available model lacks a weights URL or SHA-256."
    return "unknown", directory, "Manifest inspection alone cannot verify a download."


def sdk_report(root, component):
    sdk, validator = VALIDATORS[component]
    source = f"spec/conformance/certified/fidetype-{sdk}.kit-report.json"
    index = text(root, KIT + "/kit.json")
    kit = json.loads(index)
    digest = sha256(index.encode("utf-8"))
    for entry in kit["entries"]:
        path = root / KIT / entry["path"]
        content = path.read_bytes() if path.suffix == ".npz" else path.read_text(encoding="utf-8").encode()
        digest.update(sha256(content).digest())
    report = json.loads(text(root, source))
    rule_labels = [ast.literal_eval(n.value) for n in ast.parse(text(root, "src/fidetype/conformance/rules.py")).body
                   if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SPEC_LABEL" for t in n.targets)]
    if (rule_labels != [kit["spec"]] or digest.hexdigest() != REPORTED_KIT or report["validator"] != validator
            or report["schema"] != "fidetype.nts-conform.kit-report/1"
            or (report["kit_version"], report["spec"]) != (kit["kit_version"], kit["spec"])):
        return "unknown", source, "Report identity, release candidate or tested kit changed."
    entries = {e["id"]: e for e in report["entries"]}
    if len(entries) != len(report["entries"]) or entries.keys() != {e["id"] for e in kit["entries"]}:
        return "unknown", source, "Report roster does not match the complete kit."
    for expected in kit["entries"]:
        observed = entries[expected["id"]]
        if any(observed.get(k) != expected.get(k) for k in ("path", "profile", "expect", "verdict", "rules", "wire_form", "stream_level")):
            return "unknown", source, "Report row does not match its registered input."
    passed = sum(e["ok"] is True and e["verdict_ok"] is True and e["actual"] == e["expect"]
                 and e.get("level_actual") == e.get("stream_level") for e in entries.values())
    full = passed == len(entries)
    if (report["passed"], report["total"], report["ok"]) != (passed, len(entries), full):
        return "unknown", source, "Entry verdicts and report totals disagree."
    if full and (report["level"]["class"], report["level"]["level"]) != ("consumer", "trust-ready"):
        return "unknown", source, "Reported level differs from the assessed Trust-ready consumer result."
    return ("met" if full else "unmet", source, f"{passed}/{len(entries)} on archived {kit['spec']}, kit {kit['kit_version']}.")


GUIDE_BLOCKS = {
    "collector": [("## Run it", "sh", "6c60912a9ffdb0f5eb310538b40c5bf5e7d7783adc9d4202a8269546698e278e")],
    "rust-sdk": [
        ("## Quick start", "bash", "750b12412eca47536955c00e85225cb62309b60b884682f3363da4d28193ffc0"),
        ("### Write a stream", "rust", "cc8737ab686790c42b54a7404f4be33147671fdd2098bb06b79b515edd4ded55"),
    ],
    "typescript-sdk": [
        ("## Quick start", "bash", "b207a5b1c83339db01096d0a319bbef7042d30e2b7030023876dd440ff2a573f"),
        ("### Write a stream", "ts", "0fab3c5304a6d54e455f2082cb6b8da925a825115e99416e3bec61c2b63d0865"),
    ],
    "on-device-trust-core": [
        ("## Step 1: export the calibrated guard", "bash", "5425362a086be90b00541d74408349eba62f05a21235eaf8f519baa8a1cb1b04"),
        ("## Step 2: decide on the device", "rust", "306d593338be72685a9ac312aecae510c3ec4fbe87d09c3f2b181a0aece488e4"),
    ],
    "pretrained-decoders": [
        ("# Pretrained decoders", "python", "fa45be1b3eec5692d4d07142137f1a576a283a84de048d1c51c111c02e6b7a35"),
    ],
}


def reviewed_guide(page, component):
    # Check the first fenced example at each documented step, including all its commands.
    # read_text normalizes line endings. A matching example elsewhere is irrelevant.
    for heading, language, expected in GUIDE_BLOCKS[component]:
        parts = re.split(r"(?m)^" + re.escape(heading) + r"[ \t]*\n", page)
        if len(parts) != 2:
            return False
        section = re.split(r"(?m)^#{1,6} ", parts[1], maxsplit=1)[0]
        block = re.search(r"(?ms)^(`{3,}|~{3,})([^\n]*)\n(.*?)^\1[ \t]*$", section)
        if not block or "<!--" in section[:block.start()]:
            return False
        if block[2].strip() != language or sha256(block[3].encode()).hexdigest() != expected:
            return False
    return True


def quickstart(root, comp, workflow):
    guides = {
        "rust-sdk": ("sdk/rust/README.md", "test_rust_sdk_writer_guide"),
        "collector": ("docs/collector.md", "test_collector_guide"),
        "on-device-trust-core": ("docs/on-device-trust.md", "test_on_device_guide"),
        "typescript-sdk": ("sdk/typescript/README.md", "README writer quick start"),
        "pretrained-decoders": ("docs/pretrained-decoders.md", "test_pretrained_guide_empty_cache"),
    }
    if comp["id"] not in guides:
        return None
    guide, case = guides[comp["id"]]
    contents = text(root, guide)
    if not re.search(r"(?m)^\*\*Status:\*\* " + re.escape(comp["level"]) + r"\b", markdown(root, guide)):
        return "unmet", guide, "The guide lacks a matching status line."
    if comp["id"] == "typescript-sdk":
        path = "sdk/typescript/test/core.test.mjs"
        commands = ci_commands(workflow, "typescript", "sdk/typescript")
        scripts = json.loads(text(root, "sdk/typescript/package.json"))["scripts"]
        test_body = re.search(r'(?ms)^test\("README writer quick start([^\n]*\n.*?^}\);)', text(root, path))
        enabled = ("npm run ci" in commands and "npm test" in [s.strip() for s in scripts["ci"].split("&&")]
                   and scripts["test"].startswith("node --test ") and "test/core.test.mjs" in scripts["test"].split()
                   and test_body and sha256(test_body[0].encode()).hexdigest() == "e8095fee413a5b404f094c3ad94cff6db62304e9e6bbe951adb90801f2f357f2"
                   and "### Write a stream" in contents)
    else:
        path = "tests/test_maturity_quickstarts.py"
        commands = ci_commands(workflow, "pytest", ".")
        normal = "uv run pytest -q -rs --shard ${{ matrix.shard }} --durations=30 --file-durations"
        config = tomllib.loads(text(root, "pyproject.toml"))["tool"]["pytest"]["ini_options"]
        module = text(root, path)
        functions = {n.name: n for n in ast.parse(module).body if isinstance(n, ast.FunctionDef)}
        required = [case]
        if comp["id"] in {"rust-sdk", "on-device-trust-core"}:
            required.extend(["rust_consumer", "guide_example"])
        verified = all(n in functions and sha256(ast.get_source_segment(module, functions[n]).encode()).hexdigest()
                       == REVIEWED_TESTS[n] for n in required)
        enabled = normal in commands and "tests" in config["testpaths"] and has_test(root, path, case) and verified
    source = f"{guide}; {path}::{case}; {WORKFLOW}"
    if not enabled:
        return "unknown", source, "The reviewed quick-start test or CI invocation could not be verified."
    if not reviewed_guide(contents, comp["id"]):
        return "unknown", source, "The documented example differs from the reviewed guide execution."
    if comp["id"] == "pretrained-decoders":
        release = json.loads(text(root, "src/fidetype/pretrained/manifests/t15-m4-13.json"))
        missing_url = any(f["role"] == "weights" and not f.get("url") for f in release["files"])
        if 'ftp.load("t15-m4-13")' in contents and missing_url:
            return "unmet", source, "The verified empty-cache failure still lacks a weights download."
        return "unknown", source, "Exercise the real load after its prerequisites change."
    return "met", source, "The reviewed guide example is exercised by the configured test; hosted results are separate."


def derive(root, comp, criterion, workflow):
    name = comp["id"]
    if criterion == "beta.limits":
        return ("met" if limits(markdown(root, comp["doc"])) else "unmet",
                comp["doc"], "Nonempty limits section or populated limits column.")
    if criterion == "stable.semver":
        value, path = version(root, name)
        # A source version is a necessary condition, not proof of release or API compatibility.
        state = "unmet" if re.fullmatch(r"0\.\d+\.\d+(?:[-+a-zA-Z].*)?", value) else "unknown"
        return state, path, f"Source version {value}; release and breaking-change history need review at 1.0+."
    if criterion in {"beta.deprecation", "stable.deprecation-window"}:
        policy = markdown(root, POLICY)
        current = "| **0.x** (now) |" in policy and f"**Rule D1. {DECLARATION}**" in policy
        if criterion == "beta.deprecation":
            return ("met" if current else "unknown", POLICY, "Checks the active 0.x rule for warnings before removal.")
        return ("unmet" if current else "unknown", POLICY, "Checks whether the shorter 0.x minimum is still the active policy.")
    if criterion == "stable.support-window":
        active = markdown(root, "SECURITY.md")
        excludes = "| Older versions | No |" in active and "Only the latest code gets security fixes." in active
        return ("unmet" if excludes else "unknown", "SECURITY.md", "The support policy excludes older versions; a new policy needs review.")
    if criterion == "beta.pretrained.weights":
        return weights(root)
    if criterion == "rc.sdk.spec":
        return sdk_report(root, name)
    if criterion == "stable.sdk.spec-final":
        path = "spec/release-1.0-rc-checklist.md"
        draft = "**Status:** Preparation only. No tag exists yet." in markdown(root, path)
        return ("unmet" if draft else "unknown", path, "A release-candidate checklist cannot certify final-spec SDK conformance.")
    if criterion == "beta.docs":
        return quickstart(root, comp, workflow)
    if criterion == "beta.collector.ops":
        path = "tests/test_collector.py"
        name = "test_tail_mode_cuts_open_stream_at_stop_and_health_endpoint"
        present = has_test(root, path, name, ("/healthz", "/metrics"))
        return "met" if present else "unknown", f"{path}::{name}", "The integration test requests both endpoints and asserts the response."
    if criterion == "beta.rust.no-std":
        command = "cargo build --locked --no-default-features --lib --target thumbv7em-none-eabihf"
        present = command in ci_commands(workflow, "rust", "sdk/rust")
        return "met" if present else "unknown", WORKFLOW + "#rust", "Configured bare-metal library build with default features disabled."
    if criterion == "beta.core.parity":
        commands = ci_commands(workflow, "rust-parity", ".")
        check = (".venv/bin/python tools/trust_core/make_vectors.py --check\n"
                 "cd sdk/rust && cargo test --locked --release --test trust_core -- --nocapture")
        available = all((root / file).is_file() for file in ("tools/trust_core/make_vectors.py", "sdk/rust/tests/trust_core.rs"))
        return ("met" if available and check in commands else "unknown", WORKFLOW + "#rust-parity",
                "CI checks Python vectors and runs Rust parity. The workflow configuration does not establish a job result.")
    return None


def assess(root):
    data = json.loads(text(root, ASSESSMENT))
    # BaseLoader keeps the workflow key 'on' and expression strings intact.
    workflow = yaml.load(text(root, WORKFLOW), Loader=yaml.BaseLoader)
    rows = []
    for comp in data["components"]:
        for section, level in LEVELS.items():
            expected = {c["id"] for c in data["criteria"] if c["level"] == level
                        and (c["applies_to"] == "all" or comp["id"] in c["applies_to"])}
            if expected != set(comp[section]):
                raise ValueError(f"{comp['id']} {level}: assessment differs from applicable criteria")
            for criterion, (stated, evidence) in comp[section].items():
                if stated not in data["states"] or not isinstance(evidence, str) or not evidence.strip():
                    raise ValueError(f"{comp['id']} {criterion}: missing state or evidence")
                proof = derive(root, comp, criterion, workflow)
                row = {"component": comp["id"], "level": comp["level"], "criterion": criterion,
                       "stated": stated, "evidence": evidence}
                if proof is None:
                    row.update(method="manual", state=stated)
                else:
                    state, source, basis = proof
                    row.update(method="derived", state=state, source=source, basis=basis)
                rows.append(row)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true", help="emit every cell with its evidence and method")
    parser.add_argument("--check", action="store_true", help="check declared states (also the default)")
    args = parser.parse_args(argv)
    try:
        rows = assess(args.root)
    except (OSError, ValueError, KeyError, SyntaxError, yaml.YAMLError) as exc:
        parser.exit(2, f"Cannot assess evidence: {exc}\n")
    differences = [r for r in rows if r["stated"] != r["state"]]
    if args.json:
        declared = json.loads(text(args.root, ASSESSMENT))
        context = {key: declared[key] for key in declared if key.endswith("assessed_on") or key in ("project_wide", "not_assessed")}
        print(json.dumps({"schema": "fidetype.maturity-evidence/1", "assessment": ASSESSMENT,
                          "context": context, "cells": rows}, indent=2))
    else:
        counts = Counter(r["method"] for r in rows)
        print(f"{len(rows)} assessments, {counts['derived']} derived, {counts['manual']} manual.")
    for r in differences:
        print(f"{r['component']} {r['criterion']}: declared {r['stated']}, derived {r['state']} ({r['source']})",
              file=sys.stderr)
    return int(bool(differences))


if __name__ == "__main__":
    sys.exit(main())
