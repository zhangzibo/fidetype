"""Private Windows VM smoke check. All decoder input is generated in memory."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from fidetype import conformance, pretrained


MODEL = "kt-semg-lda"
NAMES = {"card": f"{MODEL}.model.json", "weights": f"{MODEL}.weights.json",
         "guard": f"{MODEL}.guard.json"}


def check_payload(install_dir):
    folder = install_dir.resolve() / "models" / MODEL
    manifest = pretrained.info(MODEL)
    if manifest.name != MODEL or {entry.role: entry.name for entry in manifest.files} != NAMES:
        raise ValueError("unexpected bundled KT manifest")
    for name in NAMES.values():
        path = folder / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError("missing or redirected KT component file")

    # An empty cache and explicit paths keep the install check independent of user caches.
    with TemporaryDirectory() as cache:
        model = pretrained.load(MODEL, weights=folder, cache_dir=cache, verify=True, download=False)
        if model.files != {name: folder / name for name in NAMES.values()}:
            raise ValueError("decoder loaded files outside the selected component")
        if model.guard_path() != folder / NAMES["guard"]:
            raise ValueError("decoder selected a different guard")
        guard = model.guard()
        if guard.config_id != manifest.trust["config_id"]:
            raise ValueError("guard config does not match the bundled manifest")

        # Two generated onset markers in one second of 32-channel input at 2 kHz.
        signal = np.random.default_rng(17).standard_normal((2000, 32)).astype(np.float32)
        stream = model.decode(signal, times=[0.3, 0.7])
        if (stream.vocab_type != "key" or stream.log_probs.shape[0] != 2
                or stream.meta.get("decoder.weights_sha256") != manifest.weights_sha256
                or stream.meta.get("fidetype.pretrained") != f"{MODEL}@{manifest.version}"
                or not conformance.check(stream).passes("provenance")):
            raise ValueError("generated stream failed KT provenance checks")
        result = model.decide(stream, guard=guard)
        if result.config_id != guard.config_id:
            raise ValueError("decision does not identify the selected guard")


def main(install_dir):
    runtime = install_dir.resolve() / "runtime"
    if (not sys.flags.isolated or Path(sys.executable).resolve() != runtime / "python.exe"
            or not Path(pretrained.__file__).resolve().is_relative_to(runtime)):
        raise ValueError("use the installed isolated runtime and SDK")
    check_payload(install_dir)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
