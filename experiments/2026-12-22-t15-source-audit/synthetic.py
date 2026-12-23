"""CPU-only arithmetic check on generated features and a randomly initialized GRU."""

import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-packages", type=Path, help="Existing trusted CPU torch package directory")
    args = parser.parse_args()
    if not (sys.flags.isolated and sys.dont_write_bytecode
            and all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            and all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"))):
        parser.error("Use isolated, masked, single-thread Python with -I -B")
    if args.cpu_packages:
        sys.path.insert(0, str(args.cpu_packages.resolve(strict=True)))
    import torch
    import torch.nn.functional as ops

    if torch.__version__ != "2.9.1+cpu" or not torch.backends.mkldnn.is_available():
        parser.error("Requires the CPU-only PyTorch 2.9.1 build with oneDNN")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.cudnn.enabled = False
    torch.random.default_generator.manual_seed(0)
    cfg = LookaheadGRUConfig(n_sessions=2, hidden=32, layers=1)
    model = build_torch_model(cfg).eval()
    rng = np.random.default_rng(0)
    lengths = torch.arange(29, 45)
    sessions = torch.arange(len(lengths)) % cfg.n_sessions
    x = np.zeros((len(lengths), int(lengths.max()), cfg.n_in), np.float32)
    for i, n in enumerate(lengths.tolist()):
        x[i, :n] = rng.standard_normal((n, cfg.n_in), dtype=np.float32).astype(np.float16)
    inputs = torch.from_numpy(x)
    conv = ops.conv1d

    def forward(enabled):
        # Change only dispatch for the production causal smoothing operation.
        smooth = []

        def capture(*args, **kwargs):
            previous = torch.backends.mkldnn.enabled
            try:
                torch.backends.mkldnn.enabled = enabled
                y = conv(*args, **kwargs)
            finally:
                torch.backends.mkldnn.enabled = previous
            smooth.extend(t[:n].numpy() for t, n in zip(y.transpose(1, 2), lengths.tolist(), strict=True))
            return y

        with torch.no_grad(), patch.object(ops, "conv1d", capture):
            lp = model(inputs, sessions, 0, lengths).log_softmax(-1)
            outputs = [t[:n].numpy() for t, n in zip(lp, model.n_frames(lengths).tolist(), strict=True)]
        return smooth, outputs

    def compare(a, b):
        if len(a) != len(lengths) or len(b) != len(lengths):
            raise ValueError("Unexpected stage count")
        if any(t.dtype != np.float32 or not np.isfinite(t).all() for t in a + b):
            raise ValueError("Expected finite float32 values")
        return dict(equal_matrices=sum(u.tobytes() == v.tobytes() for u, v in zip(a, b, strict=True)),
                    max_abs=float(np.max(np.abs(np.vstack(a) - np.vstack(b)))))

    a, b, again = forward(True), forward(False), forward(True)
    report = {}
    for name, first, alternate, repeat in zip(("smoothing", "log_probs"), a, b, again, strict=True):
        control = compare(first, repeat)
        if control["equal_matrices"] != len(lengths):
            raise ValueError("Same-dispatch control failed")
        report[name] = dict(control=control, changed_dispatch=compare(first, alternate))
    print(json.dumps(dict(generated=True, batch=len(lengths), torch=torch.__version__,
                          numpy=np.__version__, stages=report), allow_nan=False))


if __name__ == "__main__":
    main()
