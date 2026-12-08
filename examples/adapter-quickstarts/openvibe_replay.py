"""Replay a generated OpenViBE-format LSL outlet on this computer."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from fidetype.conformance import check_file
from fidetype.conformance.binding_producers import LSL_LOOPBACK_CFG


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new NTS JSON Lines file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new output file")
    producer = Path(__file__).resolve().parents[1] / "toolkit-inputs" / "signal_outlet.py"
    with TemporaryDirectory() as work:
        config = Path(work) / "lsl.cfg"
        config.write_text(LSL_LOOPBACK_CFG, encoding="utf-8")
        env = dict(os.environ, LSLAPICFG=str(config))
        name = f"generated-speller-signal-{uuid4().hex}"
        stream = Path(work) / "signal.jsonl"
        with subprocess.Popen([sys.executable, str(producer), "--stream-name", name], env=env) as outlet:
            try:
                subprocess.run(
                    [sys.executable, "-m", "fidetype.toolkit_inputs.openvibe", "--stream-name", name,
                     "--model", "builtin:synthetic-keys", "--guard", "builtin:synthetic-keys",
                     "--segment-s", "1", "--max-decisions", "1", "--out", str(stream)],
                    env=env, check=True, timeout=30,
                )
                if outlet.wait(timeout=10):
                    raise SystemExit("The generated outlet failed.")
            finally:
                if outlet.poll() is None:
                    outlet.kill()
        with stream.open(encoding="utf-8") as lines:
            finals = sum(event["type"] == "hypothesis" and event.get("is_final") is True
                         for event in map(json.loads, lines))
        if finals != 1 or check_file(stream).failures("trust-ready"):
            raise SystemExit("Expected a trust-ready stream with one final hypothesis.")
        with stream.open("rb") as source, args.output.open("xb") as target:
            shutil.copyfileobj(source, target)
    print("Received one generated segment. NTS trust-ready.")


if __name__ == "__main__":
    main()
