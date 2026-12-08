"""Export one KT-sEMG decoder burst for replay, offline.

From the checkout, run::

    python -I examples/three-device-replay/prepare_wrist.py --run /local/run28.csv --weights /local/kt-semg-lda --out /private/burst.npz

Keep the run's key log and time file beside the CSV. The decoder uses logged
press times and EMG scores. The optional zero-based --burst selects a whole
burst. Preceding bursts are decoded in order to preserve the running scaler.
"""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fidetype import pretrained
from fidetype.adapters import kt_semg


def prepare(run, weights, burst, out):
    out = out.parent.resolve() / out.name
    if out.is_relative_to(Path(__file__).resolve().parents[2]) or out.suffix.lower() != ".npz":
        raise ValueError("choose a new private .npz file outside the checkout")
    if burst < 0:
        raise ValueError("burst index must be nonnegative")
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    model = pretrained.load("kt-semg-lda", weights=weights, download=False)
    streams = model.decode_file(run, limit=burst + 1)
    if len(streams) <= burst:
        raise ValueError("run has no burst at that index")
    decoded = streams[burst]
    # The packaged model wraps the native key stream with its own producer ID.
    # Keep the wrapper provenance when exporting through the replay adapter.
    meta = dict(decoded.meta)
    meta["fidetype.upstream_adapter"] = meta["adapter.name"]
    meta["adapter.name"] = kt_semg.ADAPTER_NAME
    export = kt_semg.keypress_stream(decoded.log_probs, decoded.frame_times,
                                     meta=meta, latency=decoded.latency, source=decoded.source)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        staged = Path(tmp) / "burst.npz"
        export.to_npz(staged)
        os.link(staged, out)  # Publish the complete file only if the name is free.
    return export.n_frames


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path, help="local KT-sEMG LDA release folder")
    parser.add_argument("--burst", type=int, default=0)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    frames = prepare(args.run, args.weights, args.burst, args.out)
    print(f"Wrote one burst with {frames} key frames.")


if __name__ == "__main__":
    main()
