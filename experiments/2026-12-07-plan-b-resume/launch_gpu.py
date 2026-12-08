"""Queue launcher for the registered generated checkpoint comparison."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    output = parser.parse_args().out.expanduser().resolve()
    # The queue runs from the checkout root. Record its revision in the private job log.
    revision = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    print(json.dumps({"revision": revision}), flush=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    script = Path(__file__).resolve().with_name("check_resume.py")
    return subprocess.call([sys.executable, "-IB", str(script), "--device", "cuda", "--out", str(output)], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
