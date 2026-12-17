"""KT-sEMG calibration limits from published counts and generated binary losses."""

import json
import math
from pathlib import Path

import pytest

from fidetype.trust.dropin import _split
from fidetype.trust.risk_control import crc_threshold, ltt_threshold

ROOT = Path(__file__).resolve().parents[1]


def test_kt_published_counts():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    sheet = read("experiments/2026-11-16-p6-02-scorer/results/guard-kt.json")["sheet"]
    prefix = "benchmark/results/v0.2/kt-semg__lda-oracle__"
    guard = read(prefix + "guard.json")
    always = read(prefix + "always-commit.json")
    sizes = tuple(sheet[k] for k in ("n_fit", "n_policy", "n_ltt"))
    assert sizes == _split(sheet["n_items"]) == (22, 33, 34)
    assert sheet["n_items"] == 89 and not sheet["feasible"]
    assert (sheet["alpha"], sheet["delta"], sheet["n_ltt_min"]) == (0.05, 0.1, 45)
    assert next(n for n in range(8, 121) if _split(n)[2] >= 45) == 120
    for key in ("safe_wpm", "safe_wpm_v02"):
        assert guard[key]["n_trials"] == always[key]["n_trials"] == 172
        assert guard[key]["n_commits"] == always[key]["n_correct_commits"] == 0
        assert guard[key]["status"] == "vacuous"
        assert always[key]["n_wrong_commits"] == 172


@pytest.mark.parametrize(
    "n,ltt_max,crc_max",
    [(3, -1, -1), (18, -1, -1), (19, -1, 0), (34, -1, 0), (44, -1, 1),
     (45, 0, 1), (67, 0, 2), (89, 1, 3)],
)
def test_kt_loss_limits(n, ltt_max, crc_max):
    # One fixed threshold accepts every generated item. CRC may fall back to infinity.
    scores = [0.9] * n
    for k in range(crc_max + 2):
        losses = [1] * k + [0] * (n - k)
        ltt = ltt_threshold(scores, losses, alpha=0.05, delta=0.1, grid=[0.9])
        crc = crc_threshold(scores, losses, alpha=0.05)
        tail = sum(math.comb(n, i) * 19 ** (n - i) for i in range(k + 1))
        assert ltt.feasible == (10 * tail <= 20**n) == (k <= ltt_max)
        assert math.isfinite(crc.threshold) == (20 * (k + 1) <= n + 1) == (k <= crc_max)
        assert crc.feasible == (n >= 19)


def test_kt_counts_alone_do_not_determine_commits():
    for n, method in [(34, crc_threshold), (67, ltt_threshold)]:
        # Same n and one error. Moving that error to the highest score blocks all commits.
        scores = [0.9] + [0.5] * (n - 1)
        kwargs = {"grid": [0.9, 0.5], "delta": 0.1} if method is ltt_threshold else {}
        losses = [1] + [0] * (n - 1)
        assert method(scores, losses, alpha=0.05, **kwargs).commit_rate == 0
        assert method(scores, losses[::-1], alpha=0.05, **kwargs).commit_rate == 1 / n
