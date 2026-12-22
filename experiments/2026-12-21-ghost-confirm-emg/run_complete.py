"""Amendment 1. Present complete UCI rows to the pinned, unmodified replay."""
from decimal import Decimal
from fnmatch import filter as matching
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys
import warnings
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LOCK = "f31ce91b565140fbc9cee9e88e8739e041331fb534dc0055b1fad32240213600"


def digest(name):
    return hashlib.sha256((HERE / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify():
    if digest("amendment-1.json") != LOCK:
        raise ValueError("amendment lock changed")
    plan = json.loads((HERE / "amendment-1.json").read_bytes())
    if any(digest(name) != expected for name, expected in plan["sha256_lf"].items()):
        raise ValueError("amended plan or source changed")
    return plan


def original():
    verify()
    spec = importlib.util.spec_from_file_location("_original_wrist_replay", HERE / "run.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    return base


def inspect_table(raw, header):
    """Return the complete count and, only for a truncated member, its exact prefix."""
    head, sep, body = raw.partition(b"\n")
    if not sep or head.removesuffix(b"\r") != header.encode():
        raise ValueError("UCI header mismatch")
    lines = body.removesuffix(b"\n").split(b"\n")
    prefix = None
    if lines[-1].count(b"\t") == 8:
        fields = lines.pop().split(b"\t")
        if (not lines or raw.endswith((b"\n", b"\r"))
                or any(not token.strip() or b"\r" in token for token in fields)):
            raise ValueError("invalid terminal row")
        previous = Decimal(lines[-1].split(b"\t", 1)[0].decode("ascii"))
        end = Decimal(fields[0].decode("ascii"))
        if not math.isfinite(previous) or not math.isfinite(end) or end < previous:
            raise ValueError("invalid terminal clock")
        prefix = raw[:raw.rindex(b"\n") + 1]
    if any(row.count(b"\t") != 9 or not row.strip() or b"\r" in row.removesuffix(b"\r")
           for row in lines):
        raise ValueError("unexpected UCI row structure")
    return len(lines), prefix


class CompleteTables:
    """Read-only ZIP view. Enforce the global gate before the original grid runs."""

    def __init__(self, archive, pin, expected):
        self.archive = archive
        self.replacement = {}
        complete = 0
        names = matching(archive.namelist(), pin["pattern"])
        if len(names) != pin["recordings"]:
            raise ValueError("UCI table count mismatch")
        for name in names:
            n, prefix = inspect_table(archive.read(name), pin["header"])
            complete += n
            if prefix is not None:
                self.replacement[name] = prefix
        self.counts = dict(complete_10_fields=complete, omitted_terminal_9_fields=len(self.replacement))
        if self.counts != expected:
            raise ValueError("UCI row counts differ from amendment")

    def namelist(self):
        return self.archive.namelist()

    def open(self, name):
        if name in self.replacement:
            return io.BytesIO(self.replacement[name])
        return self.archive.open(name)


def replay(folder, base):
    plan = verify()
    runner = digest("run_complete.py")
    pins, info = base.provenance()
    blobs = {name: base.archive(folder / name, pin) for name, pin in pins.items()}
    with ZipFile(io.BytesIO(blobs["uci481.zip"])) as z:
        pin = pins["uci481.zip"]
        view = CompleteTables(z, pin, plan["uci_data_rows"])
        roles, excluded = base.uci(view, pin)
    with ZipFile(io.BytesIO(blobs["physical-action-v2.zip"])) as z:
        external, spans = base.physical(z, pins["physical-action-v2.zip"])
    report = base.w.analyse(roles, external)
    if verify() != plan or digest("run_complete.py") != runner or base.provenance() != (pins, info):
        raise ValueError("sources changed")
    info["sources_sha256_lf"].update({
        "amendment-1.md": plan["sha256_lf"]["amendment-1.md"],
        "amendment-1.json": LOCK, "run_complete.py": runner,
    })
    info["original_revision"] = plan["original_revision"]
    info["transformations"] += ", one incomplete terminal UCI row omitted before gridding"
    accounting = dict(uci=excluded, uci_data_rows=view.counts, physical_action=spans)
    return dict(provenance=info, accounting=accounting, **report)


def main():
    result = dict(amendment=1, original_verdict="invalid")
    try:
        base = original()
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
        with warnings.catch_warnings(), base.np.errstate(over="raise", divide="raise", invalid="raise"):
            warnings.simplefilter("error")
            report = replay(root / "raw/g4-emg-transfer", base)
        output = json.dumps({**result, **report}, allow_nan=False, indent=2)
    except Exception:
        print(json.dumps(dict(**result, verdict="invalid", invalid_reasons=["amended replay stopped"])))
        return 1
    print(output)
    return int(report["verdict"] == "invalid")


if __name__ == "__main__":
    sys.exit(main())
