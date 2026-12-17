"""Read-only paired consumer EEG check. See clamp-plan.md."""
import ast
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "2026-12-01-p4-31-preset-validation/validate.py"
EXPECTED = {
    "openbci-gui-sample": ("cc5f303bba1270a9a236b42497dfec531c8a1e91d8540eab1e097848940395d3",
                           250, 8, 89, 60, 1844),
    "mendeley-cp586sfzrt": ("fbace3efd34b9d342480c59651eea26994ceea79e3df3e635aaeec1b25e87453",
                            125, 16, 180, 50, 5513),
}


def require(value):
    if not value:
        raise ValueError("consumer EEG replay alignment failed")


def paths(root):
    # Recover just the two original relative paths. Do not run the other validation arms.
    tree = ast.parse(ORIGINAL.read_bytes())
    eeg = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "eeg")
    files, = [a.value for a in eeg.body if isinstance(a, ast.Assign)
              and getattr(a.targets[0], "id", None) == "files"]
    for pair in files.elts:
        key, expr = pair.elts
        parts = []
        while isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
            parts.append(ast.literal_eval(expr.right))
            expr = expr.left
        require(isinstance(expr, ast.Name) and expr.id == "DATA")
        path = root.joinpath(*reversed(parts)).resolve()
        require(path.is_relative_to((root / "raw").resolve()))
        yield ast.literal_eval(key), path


def main():
    require(sys.flags.isolated and sys.dont_write_bytecode
            and all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            and all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    original = runpy.run_path(str(ORIGINAL))
    from fidetype.adapters.openbci_gui import read_openbci_gui

    measure = runpy.run_path(str(HERE / "clamp_effect.py"))["measure"]
    inventory = list(paths(original["DATA"].expanduser()))
    require([key for key, _ in inventory] == list(EXPECTED))
    out = {}
    for key, path in inventory:
        sha, fs, channels, seconds, line, contacts = EXPECTED[key]
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == sha)
        recording = read_openbci_gui(path, on_drop="error")
        require(recording["sample_rate"] == fs and recording["index_checked"] and not recording["gaps"])
        x = np.asarray(recording["signal"][:180 * fs], dtype=np.float64)
        x = x[:len(x) // fs * fs]
        require(x.shape == (seconds * fs, channels))
        require((original["raw_spectrum_line"](x, float(fs))["line_hz"] or 50.) == line)
        r = measure(x, fs=fs, line_hz=line)
        pairs = r["paired"]
        c = pairs["limit_contact_samples"]
        require(c["both"] + c["on_only"] == contacts)
        require(r["channel_blocks"] == (seconds - 65) * channels and
                r["channel_samples"] == (seconds - 65) * channels * fs)
        for name, counts in pairs.items():
            denom = "channel_samples" if name.endswith("_samples") else "channel_blocks"
            require(sum(counts.values()) == r[denom])
            if name.startswith("input_"):
                require(counts["on_only"] == counts["off_only"] == 0)
        out[key] = dict(sha256=sha, seconds=seconds, **r)
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
