"""Verify the byte-pinned third-party CSV excerpt and print aggregate counts."""

import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from fidetype.adapters import text_nbest


REV = "dacfc1bc7960967bb515a46e66b07e33bb081ddf"
URL = f"https://huggingface.co/datasets/dmitva/human_ai_generated_text/resolve/{REV}/model_training_dataset.csv"
SIZE = 593006
DIGEST = "c173434506637d38b962121f7ee82a54dd69ded75e4f0ee02840aaa0b026e303"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, help="local copy of the exact excerpt")
    args = parser.parse_args()
    if args.prefix:
        with args.prefix.open("rb") as source:
            data = source.read(SIZE + 1)
    else:
        request = Request(URL, headers={"Range": f"bytes=0-{SIZE - 1}", "Accept-Encoding": "identity"})
        with urlopen(request, timeout=30) as response:
            if response.status != 206 or response.headers["Content-Range"] != f"bytes 0-{SIZE - 1}/3933185055":
                raise SystemExit("Source did not serve the requested range.")
            data = response.read(SIZE + 1)
    if len(data) != SIZE or hashlib.sha256(data).hexdigest() != DIGEST:
        raise SystemExit("Excerpt digest or length mismatch.")

    temp_root = Path(tempfile.gettempdir()).resolve()
    if temp_root.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Set the temporary directory outside the repository.")
    with tempfile.TemporaryDirectory(dir=temp_root) as scratch:
        sample = Path(scratch) / "sample.csv"
        sample.write_bytes(data)
        with sample.open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file, strict=True))
        expected = [(row["id"], [{"text": row["ai_text"], "score": 0.0}]) for row in rows]
        utterances = text_nbest.read_csv(sample, id_col="id", text_col="ai_text")
        if [(u.id, u.nbest) for u in utterances] != expected:
            raise SystemExit("Reader round-trip mismatch.")

        stream = Path(scratch) / "sample.nts.jsonl"
        decoder = text_nbest.TextDecoderInfo(modality="other", name="ai-text-export", version="1", causal=False)
        text_nbest.write_stream(utterances, decoder, stream, score_semantics="none")
        with stream.open(encoding="utf-8") as file:
            events = [event for line in file if (event := json.loads(line))["type"] == "hypothesis"]
        if [(e["id"], e["nbest"]) for e in events] != expected or any(e["score_semantics"] != "none" for e in events):
            raise SystemExit("Written hypothesis round-trip mismatch.")
        failures = text_nbest.check_stream_file(stream, level="trust-ready")
        texts = [row["ai_text"] for row in rows]
        counts = dict(rows=len(rows), hypotheses=len(events), leading_space=sum(t.startswith(" ") for t in texts),
                      trailing_space=sum(t.endswith(" ") for t in texts), comma=sum("," in t for t in texts),
                      double_quote=sum('"' in t for t in texts), newline=sum("\n" in t for t in texts),
                      conformance_failures=len(failures))
        print(json.dumps(counts, sort_keys=True))
        return int(bool(failures) or not counts["leading_space"] or not counts["trailing_space"])


if __name__ == "__main__":
    raise SystemExit(main())
