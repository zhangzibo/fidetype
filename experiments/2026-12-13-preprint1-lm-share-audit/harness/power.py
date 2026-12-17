"""Power and false-positive rate of H1 (prereg.md section 8). Simulation only: no test item is read.

Each draw: true effects ~ N(mean, tau^2) for the k datasets, estimates ~ N(effect, se^2), then the registered
pooled test (``stats.pooled``: lower one-sided 95 % bound > 0). Standard errors are treated as known and normal;
real bootstrap errors from few clusters are noisier, so the real power is somewhat lower.

    .venv\\Scripts\\python.exe -I harness/power.py --se 0.02 0.03 ... [--out power.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats as S  # noqa: E402


def pass_rate(mean: float, tau: float, se: np.ndarray, n: int, rng: np.random.Generator) -> float:
    y = mean + rng.standard_normal((n, len(se))) * np.sqrt(tau**2 + se**2)
    return float(np.mean([S.pooled(r, se)["lower_one_sided"] > 0 for r in y]))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--se", type=float, nargs="+", required=True, help="standard error of the contrast per dataset")
    p.add_argument("--means", type=float, nargs="+", default=[0.0, 0.02, 0.05, 0.10, 0.15, 0.20])
    p.add_argument("--taus", type=float, nargs="+", default=[0.0, 0.05, 0.10])
    p.add_argument("--sims", type=int, default=4000)
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    rng = np.random.default_rng([0, 307])
    se = np.array(a.se)
    doc = {"se": a.se, "sims": a.sims, "pass_rate": {f"tau={t:g}": {f"mean={m:g}": round(pass_rate(m, t, se, a.sims, rng), 3)
                                                                     for m in a.means} for t in a.taus}}
    text = json.dumps(doc, indent=1)
    print(text)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
