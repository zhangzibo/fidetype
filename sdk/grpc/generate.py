"""Compile the repository's NTS event model and experimental replay RPC for Python."""

import argparse
from pathlib import Path

import grpc_tools
from grpc_tools import protoc


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1] / "spec/proto"


def generate(out):
    out.mkdir(parents=True, exist_ok=True)
    includes = [f"-I{PROTO}", f"-I{HERE}", f"-I{Path(grpc_tools.__file__).parent / '_proto'}"]
    models = sorted((PROTO / "neuraltextstream/v1").glob("*.proto"))
    result = protoc.main(["protoc", *includes, f"--python_out={out}", *map(str, models)])
    if result == 0:
        result = protoc.main(["protoc", *includes, f"--python_out={out}", f"--grpc_python_out={out}",
                              str(HERE / "replay.proto")])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    raise SystemExit(generate(parser.parse_args().out.resolve()))
