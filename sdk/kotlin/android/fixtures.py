"""Stage public test inputs for both mobile bindings. No captured streams."""

import json
import shutil
from pathlib import Path


def stage(destination: Path) -> None:
    vectors = Path(__file__).resolve().parents[3] / "spec/conformance"
    suite = json.loads((vectors / "streaming/td-input.json").read_bytes())
    rows = []
    for case in suite["cases"]:
        rows.append("case\t" + case["id"])
        for expected, event in zip(case["expected"], case["events"], strict=True):
            rows.append(expected + "\t" + json.dumps(event, ensure_ascii=True))
    destination.mkdir(parents=True)
    (destination / "streaming.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    files = vectors / "v0.1"
    manifest = json.loads((files / "manifest.json").read_bytes())
    # The C ABI exposes the streaming validator. These rejects break its stream
    # structure, frame or input-event rules. Other file checks use a separate API.
    stream_rejects = {"V43", "V44", "V45", "V46", "V47", "V97"}
    golden = []
    for case in manifest["vectors"]:
        if case["format"] != "jsonl":
            continue
        if case["expect"] != "accept" and case["id"] not in stream_rejects:
            continue
        # Rust's streaming header requires a known vocabulary type (VER-10).
        expected = "reject" if case["id"] == "V66" else case["expect"]
        filename = case["file"]
        shutil.copyfile(files / filename, destination / filename)
        golden.append(f"{expected}\t{filename}")
    (destination / "files.tsv").write_text("\n".join(golden) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys

    stage(Path(sys.argv[1]))
