"""Offline PR pipeline rehearsal. No credentials, external calls or live authorization.

Run with --out NEW_DIRECTORY to retain only the public-split fixture. Only its
benchmark/submissions subfolder has PR files. The separate outputs/ files use
reserved .invalid pointers. They would need approved hosting and fresh pointer
verification before a real submission. Never submit this as benchmark evidence.

The public fixture exercises prepare and the normal gate against simulated PR
metadata. A second instance on the self-test split exercises all four stages
with generated answers. Fetch uses an in-memory transport, report checks the
comment locally. No deploy-key, hosted log, comment delivery or CI claim.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile

from fidetype.benchmark import pr
from fidetype.benchmark import scorecard as sc

TRACK = "kt-semg"
ENTRY = "pipeline-check__abstain"
SPLIT = "dfe0acb7444ff4094314a5c50de3a07d43db43d0db92da1d229e50793e869fa4"
HEAD = "0" * 40
BOOTSTRAP_DRAWS = 20  # Smoke test only. No performance estimates leave scratch.
BASE = f"{pr.SUBMISSIONS_DIR}/{TRACK}/{ENTRY}"
FILES = ("units.jsonl", "controls/shuffled.jsonl", "controls/zeros.jsonl")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def fixture(root, split):
    """Only the scored unit hashes enter the predictions, never answers or features."""
    manifest = sc.manifest_dict(
        TRACK, decoder={"name": "pipeline-check", "weights_licence": "none"},
        policy={"name": "abstain"}, regime="cross-session", training_data="none",
        controls={k: "constant abstention, no signal input" for k in ("shuffled", "zeros")},
        notes="Pipeline check only. No model, no inputs, no candidates. Control gaps should fail.")
    rows = [sc.unit_row(unit, [], action="abstain") for unit in sc.scored_entries(split)]
    outputs = root / "outputs"
    sc.write_submission(outputs, manifest, rows, {"shuffled": rows, "zeros": rows})
    folder = root / BASE
    folder.mkdir(parents=True)
    (outputs / "submission.json").rename(folder / "submission.json")
    submission = folder / "submission.json"
    submission.write_bytes(submission.read_bytes().replace(b"\r\n", b"\n"))
    pointer = {}
    for name in FILES:
        path = outputs / name
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        pointer[name] = {"url": f"https://example.invalid/{name}", "sha256": pr.sha256_file(path),
                         "bytes": path.stat().st_size}
    encoded = json.dumps({"schema": pr.POINTER_SCHEMA, "files": pointer}, indent=1)
    (folder / "outputs.json").write_text(encoded + "\n", encoding="utf-8", newline="\n")
    return pointer


class LocalPull:
    """Fixed PR metadata only. No HTTP client or real repository."""

    def __init__(self, root, labelled):
        self.files = {f"{BASE}/{name}": (root / BASE / name).read_bytes()
                      for name in ("submission.json", "outputs.json")}
        self.labelled = labelled

    def pull(self, repo, n):
        require((repo, n) == ("offline/test", 1), "unexpected pull")
        return {"state": "open", "head": {"sha": HEAD},
                "labels": [{"name": pr.SCORE_LABEL}] if self.labelled else []}

    def pull_files(self, repo, n):
        return [{"status": "added", "filename": name} for name in self.files]

    def file(self, repo, path, ref, limit):
        require(repo == "offline/test" and ref == HEAD, "unexpected revision")
        return self.files.get(path)


def gated(root, work, split):
    art = work / "artifact"
    pull = LocalPull(root, False)
    pr.prepare(root, [("A", name) for name in pull.files], art, pr=1, head_sha=HEAD,
               outputs_dir=root / "outputs", split=split)
    result = pr.gate(art, work, pull, repo="offline/test", run_head_sha=HEAD, split=split)
    require(not result.go and not result.comment, "unlabelled pull was not held")
    result = pr.gate(art, work, LocalPull(root, True), repo="offline/test", run_head_sha=HEAD, split=split)
    require(result.go and result.comment and (result.pr, result.track, result.entry) == (1, TRACK, ENTRY),
            "fixture gate failed")
    return result.folder


class GeneratedStore:
    def __init__(self, data):
        self.data = data

    def _get(self, path, *, accept, limit):
        require(path == f"/repos/offline/generated/contents/{pr.truth_store_path(TRACK)}?ref=main"
                and len(self.data) <= limit, "unexpected fixture request")
        return self.data


def check_report(out, result, pointer, truth, log):
    require(result["scored"] is True and result["status"] == "scored: controls failed"
            and result["card"] == f"{TRACK}__{ENTRY}.json", "unexpected score outcome")
    card_path = out / "card" / result["card"]
    blobs = {"card": card_path.read_text(encoding="utf-8"),
             "text": card_path.with_suffix(".txt").read_text(encoding="utf-8").rstrip("\n"),
             "comment": (out / "comment.md").read_text(encoding="utf-8"),
             "result": (out / "result.json").read_text(encoding="utf-8"), "log": log}
    require(truth and pr.leak_findings(next(iter(truth.values()))["text"], truth, TRACK),
            "leak detector positive control failed")
    hits = {key: len(pr.leak_findings(blob, truth, TRACK)) for key, blob in blobs.items()}
    require(not any(hits.values()), "leak check failed")
    card = json.loads(blobs["card"])
    require(json.loads(blobs["result"]) == result and card["schema"] == sc.RESULT_SCHEMA_V02
            and card["track"] == TRACK and card["status"] == result["status"]
            and card["coverage"]["n_covered"] == len(truth) and not card["coverage"]["partial"]
            and card["submission"] == {"via": "pull request", "pr": 1, "head_sha": HEAD, "outputs": pointer},
            "score evidence mismatch")
    require(blobs["text"] and blobs["comment"] == pr.render_comment(
        track=TRACK, entry=ENTRY, pr=1, head_sha=HEAD, card_text=blobs["text"], status=result["status"]),
        "report mismatch")
    return hits


def rehearse(destination=None):
    log = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp, redirect_stdout(log), redirect_stderr(log):
        root = Path(tmp)
        public = sc.TR.load_split(TRACK)
        require(public["digest"] == SPLIT and len(sc.scored_entries(public)) == 172, "public split changed")
        pointer = fixture(root / "public", public)
        gated(root / "public", root / "validation", public)

        # Keep the original self-test submission (which includes answers) isolated.
        case = pr.make_fake_case(root / "generated")
        split = case["split"]
        fake_pointer = fixture(root / "fake", split)
        work = root / "work"
        folder = gated(root / "fake", work, split)
        store = GeneratedStore(pr.local_truth(case["store"], TRACK).read_bytes())
        path = pr.fetch_truth(TRACK, root / "scratch" / "truth.jsonl", repo="offline/generated",
                              token="", gh=store)
        require(path.read_bytes() == store.data, "generated fetch mismatch")
        truth = sc.read_truth(path, TRACK, split)
        out = work / "out"
        result = pr.score_pr(TRACK, ENTRY, folder, path, out, pr=1, head_sha=HEAD, split=split,
                             B=BOOTSTRAP_DRAWS, pointer=json.loads((work / "outputs.json").read_bytes()))
        leaks = check_report(out, result, fake_pointer, truth, log.getvalue())
        if destination is not None:
            shutil.copytree(root / "public", destination)
    return {"live_verified": False, "public_split": {"units": 172, "offline_gate": "passed", "files": pointer},
            "synthetic": {"gate": "passed", "fetch-truth": "generated transport", "score": result["status"],
                          "report": "comment verified locally", "leak_hits": leaks, "positive_control": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new local directory for the no-truth fixture only")
    args = parser.parse_args()
    try:
        evidence = rehearse(args.out)
    except Exception:
        parser.error("offline rehearsal failed or destination unavailable; no live verification")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
