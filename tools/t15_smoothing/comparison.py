"""Offline smoothing ablation and guard-conditioned target. No trainer or data loader."""
from hashlib import sha1
import json
import math
from pathlib import Path

import numpy as np

RADIUS = 4
TARGET = 4.02
TIMING = "measured trial duration: 20 ms neural bins per val_eval trial (B2T '25)"
ROOT = Path(__file__).resolve().parents[2]


def require(ok):
    if not ok:
        raise ValueError("incompatible smoothing comparison")


def centered_model(cfg):
    """Build in place of build_torch_model, before M4-13's normal patch_model."""
    import torch
    from torch.nn import functional as F
    from fidetype.decoders.lookahead_gru import build_torch_model

    require(cfg.smooth_sd == 2)
    model = build_torch_model(cfg)
    offsets = np.arange(-RADIUS, RADIUS + 1, dtype=np.float64)
    weights = np.exp(-0.5 * (offsets / cfg.smooth_sd) ** 2)
    kernel = torch.from_numpy((weights / weights.sum()).astype("float32"))
    # A centered checkpoint must not silently load into the causal decoder.
    del model.kern
    model.register_buffer("offline_centered_kernel", kernel)
    original = model.forward

    def features(x, sess):
        channels = x.shape[2]
        k = model.offline_centered_kernel.view(1, 1, -1).repeat(channels, 1, 1)
        y = F.conv1d(x.transpose(1, 2), k, padding=RADIUS, groups=channels).transpose(1, 2)
        return F.softsign(torch.einsum("btc,bcd->btd", y, model.day_W[sess]) + model.day_b[sess].unsqueeze(1))

    def forward(x, sess, la_bins, lengths):
        # Centered convolution can otherwise see the next four padded bins.
        require(type(la_bins) is int and la_bins == 0 and x.ndim == 3)
        require(lengths.shape == x.shape[:1] and lengths.dtype == torch.long)
        require(bool(((lengths >= cfg.patch) & (lengths <= x.shape[1])).all()))
        valid = torch.arange(x.shape[1], device=x.device)[None, :] < lengths[:, None]
        return original(x.masked_fill(~valid.unsqueeze(-1), 0), sess, la_bins, lengths)

    model.features = features
    model.forward = forward
    return model


def target(result, exact):
    """Hold guard recall, mean words per correct commit and total minutes fixed."""
    n, correct, wrong = (result[k] for k in ("n_trials", "n_correct_commits", "n_wrong_commits"))
    words = result["committed_correct_words"]
    require(result["definition"] == "safe-wpm/0.1" and result["method"] == "ltt"
            and result["status"] == "certified" and result["controls"]["passed"] is True
            and result["alpha"] == 0.05 and result["delta"] == 0.1 and result["n_cal"] == 271)
    require(all(type(v) is int for v in (n, correct, wrong, words, exact, result["n_commits"])))
    require(n == 701 and 0 <= correct <= exact <= n - wrong <= n
            and result["n_commits"] == correct + wrong and correct <= words <= 4675)
    require(correct > 0 or words == 0)
    require(wrong / n <= result["alpha"] and result.get("measured_wrong_commit") == wrong / n)
    require(result.get("timing") == TIMING and result.get("total_words") == 4675)
    rule = result.get("correction_rule")
    require(isinstance(rule, dict) and rule.get("name") == "rewrite"
            and rule.get("overhead_s") == 2 and rule.get("s_per_char") == 120 / 152)
    require(all(result["controls"].get(key) == "pass" for key in ("shuffled", "zeros", "null_commit")))
    neural, cost = result["minutes_neural"], result["minutes_correction"]
    require(all(type(v) in (int, float) and math.isfinite(v) for v in (neural, cost, result["value"])))
    require(neural > 0 and (cost >= wrong * 2 / 60 if wrong else cost == 0)
            and math.isclose(words / (neural + cost), result["value"]))
    if not words:
        return {"status": "undefined", "exact_fraction": None}
    required = TARGET * (neural + cost) * exact / (words * n)
    return dict(status="within_range" if required <= 1 else "out_of_range",
                exact_fraction=required, measured_exact=exact / n, safe_wpm=result["value"])


def baseline():
    path = ROOT / "experiments/2026-11-16-p14-05-safe-wpm/results/safe-wpm.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    digest = sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    require(digest == "a6b93319683d6c68ccdc4750e853f6ad0dfc075a")
    # Sorted guard-input lists in the P14-23 decomposition, not the raw T=1 report.
    return target(json.loads(raw)["stages"]["t15-m4-13"]["result"], 257)


if __name__ == "__main__":
    print(json.dumps(baseline(), allow_nan=False))
