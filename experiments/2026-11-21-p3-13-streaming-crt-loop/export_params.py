"""P3-13: export the eight P11-01 per-user CRT weights (best.pt) to NumPy arrays for fidetype.pretrained._crt.

Runs in the torch venv on the CPU only: it loads the state dicts (map_location cpu) and
writes <bci-data>/derived/p3-13/params-u{i}.npz (local only: research-only weights, never committed)
plus params.json (sha256 of each best.pt; the P11-09 infer stage checked the same files against the P11-01 NTS
stream headers). No model is run here.

    <torch-python> -I experiments/2026-11-21-p3-13-streaming-crt-loop/export_params.py
"""

from __future__ import annotations

import os

os.environ["HIP_VISIBLE_DEVICES"] = "-1"  # CPU only
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from contextlib import suppress  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402

DATA_ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
DER = DATA_ROOT / "derived"
P1101 = DER / "p11-01-emg-decoder"  # READ ONLY
OWN = DER / "p3-13"


def _save_log(message: str) -> None:
    # Keep private paths and OS details out of retry diagnostics.
    try:
        print("Retrying output save" if ": retry " in message else "Output save recovered",
              file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass  # A closed log must not interrupt publication.


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    # This standalone script can run without an installed Fidetype SDK.
    import runpy

    atomic = runpy.run_path(str(Path(__file__).resolve().parents[2] / "src/fidetype/utils/atomic.py"))
    write_text_atomic = atomic["write_text_atomic"]
    replace_retry = atomic["replace_retry"]

    OWN.mkdir(parents=True, exist_ok=True)
    info: dict = {"users": {}}
    for i in range(8):
        w = P1101 / "train" / f"personal-u{i}" / "best.pt"
        sd = torch.load(w, map_location="cpu", weights_only=True)["model"]
        params = {k: v.detach().cpu().numpy().astype(np.float32) for k, v in sd.items()}
        tmp = OWN / f"params-u{i}.{os.getpid()}.tmp.npz"
        try:
            np.savez(tmp, **params)
            replace_retry(tmp, OWN / f"params-u{i}.npz", log=_save_log)
        except BaseException:
            with suppress(OSError):
                tmp.unlink()
            raise
        info["users"][f"u{i}"] = {"weights_sha256": sha256_file(w), "n_arrays": len(params)}
        print(f"u{i}: {len(params)} arrays", flush=True)
    write_text_atomic(OWN / "params.json", (json.dumps(info, indent=1) + "\n").replace("\n", os.linesep), log=_save_log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
