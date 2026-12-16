"""Reproduce the guide's limits using the published preset aggregates only."""

import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = ROOT / "experiments/2026-12-01-p4-31-preset-validation/results/summary.json"
GUIDE = ROOT / "docs/signal-processing.md"


def count(row, field, denominator):
    """Only a single file's share can be multiplied by its sample count."""
    value = row[field]["mean"] * denominator
    if (row["recordings"] != 1 or not 0 <= value <= denominator
            or not isclose(value, round(value), rel_tol=0, abs_tol=1e-8)):
        raise ValueError(f"cannot recover count for {field}")
    return round(value)


def check():
    rows = json.loads(SUMMARY.read_text(encoding="utf-8"))["rows"]
    guide = GUIDE.read_text(encoding="utf-8")

    def get(dataset, variant, hz):
        row, = (r for r in rows if r["dataset"] == dataset and r["variant"] == variant)
        if row["line_used"] != [hz]:
            raise ValueError(f"unexpected notch for {dataset}")
        return row

    def verify(fragment):
        if fragment not in guide:
            raise ValueError(f"guide does not match aggregate: {fragment}")
        print(fragment.replace("→", "->"))

    # The reported fractions are means across runs, not pooled counts.
    wrong, matched = get("kt-semg", "wrong-line", 50), get("kt-semg", "z=plain", 60)
    for row in (wrong, matched):
        if (row["recordings"], row["seconds"]) != (3, 385):
            raise ValueError("unexpected KT-sEMG denominator")
    verify(f'{wrong["seconds"] * 32:,.0f} channel-blocks')
    flag = wrong["flags.line_noisy"]
    verify(f'**{flag["mean"]:.2%}**')
    verify(f'{flag["min"]:.2%} to {flag["max"]:.2%}')
    for threshold in (0.5, 0.1):
        field = f"flags.line_residual_at.{threshold}"
        verify(f'| {wrong[field]["mean"]:.2%} | {matched[field]["mean"]:.2%} |')

    # Rates and channel counts come from the validation report's Data table.
    for dataset, hz, fs, channels, expected_flags in (("openbci-gui-sample", 60, 250, 8, 0),
                                                      ("mendeley-cp586sfzrt", 50, 125, 16, 180)):
        plain, robust = (get(dataset, mode, hz) for mode in ("z=plain", "z=robust"))
        wrong = get(dataset, "wrong-line", 110 - hz)
        duration = int(plain["seconds"])
        if any(r["seconds"] != duration for r in (plain, robust, wrong)):
            raise ValueError("unmatched recording durations")
        blocks = duration * channels
        hits = count(wrong, "flags.line_noisy", blocks)
        verify(f"{hits:,} of {blocks:,} ({hits / blocks:.2%})")
        samples = (duration - 65) * fs * channels
        scales, clamps = [], []
        for row in (plain, robust):
            scales.append(row["z_after_warmup.iqr_scale_median"]["mean"])
            hits = count(row, "z_after_warmup.clamp_share", samples)
            clamps.append(f"{hits:,} / {samples:,} ({hits / samples:.2%})")
        verify(f"last {duration - 65} of {duration} s, {channels} channels at {fs} Hz | "
               f"{scales[0]:.2f} → {scales[1]:.2f} | {clamps[0]} | {clamps[1]} |")
        flags = {k for row in (plain, robust) for k in row if k.startswith("flags.")}
        if any(plain[k] != robust[k] for k in flags):
            raise ValueError(f"flag summaries differ for {dataset}")
        flagged = count(robust, "flags.blocks_any", duration)
        if flagged != expected_flags:
            raise ValueError(f"unexpected flagged duration for {dataset}")
        if flagged:
            verify(f'all {flagged} blocks')
            verify(f'standard deviation on that file was {robust["z_after_warmup.std_median"]["mean"]:.2f}')
        else:
            verify(f'none of the {duration} one-second blocks')
        print(f"{dataset}: {flagged}/{duration} seconds flagged, {len(flags)} equal flag summaries")


if __name__ == "__main__":
    check()
