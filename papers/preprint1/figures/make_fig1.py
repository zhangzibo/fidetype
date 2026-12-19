"""Fig. 1 of preprint 1: overview of the no-brain audit (a schematic, no data).

    .venv\\Scripts\\python.exe -I papers/preprint1/figures/make_fig1.py

Writes fig1-method.png and fig1-method.pdf next to this script.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent
INK, INK2 = "#191919", "#555555"
FILL_REAL, FILL_NULL, FILL_PIPE, FILL_OUT = "#ffffff", "#eeeeee", "#f6f6f6", "#ffffff"

plt.rcParams.update({"font.size": 7, "text.color": INK, "pdf.fonttype": 42,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.03})


def box(ax, x, y, w, h, text, fill, bold_first=True, size=7, ls="-"):
    """A rounded box. With bold_first, line 1 is a bold title at the top; the rest sits below it."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.01",
                                fc=fill, ec=INK2, lw=0.8, ls=ls))
    lines = text.split("\n")
    if bold_first and len(lines) > 1:
        ax.text(x + w / 2, y + h - 0.035, lines[0], ha="center", va="top", fontsize=size,
                weight="bold")
        ax.text(x + w / 2, (y + h - 0.035 - 0.05 + y) / 2, "\n".join(lines[1:]), ha="center",
                va="center", fontsize=size - 0.6, color=INK2, linespacing=1.4)
    else:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
                weight="bold" if bold_first else "normal", linespacing=1.4)


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=INK2,
                                 shrinkA=0, shrinkB=0))


def main() -> None:
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    ax.set_xlim(-0.01, 1.01)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Column headers
    for x, t in ((0.09, "1. Input condition"), (0.40, "2. Same decoder and LM stage"),
                 (0.815, "3. Score and shares")):
        ax.text(x, 0.98, t, ha="center", va="center", fontsize=7.5, weight="bold")

    # Inputs: one real condition and three no-brain (null) conditions
    inputs = [
        ("real\nrecorded signal", FILL_REAL),
        ("zeroed\nzeros, own duration", FILL_NULL),
        ("noise\nnoise, own duration", FILL_NULL),
        ("lengthswap\nnoise, duration of\nanother trial", FILL_NULL),
    ]
    x0, bw = 0.0, 0.18
    geo = [(0.76, 0.16), (0.56, 0.16), (0.36, 0.16), (0.10, 0.22)]
    for (t, f), (y, h) in zip(inputs, geo):
        box(ax, x0, y, bw, h, t, f)
    ax.text(x0 + bw / 2, 0.04, "grey: no-brain (null) inputs", ha="center", fontsize=6, color=INK2)

    # Decoder
    dx, dw, dy, dh = 0.235, 0.12, 0.36, 0.30
    box(ax, dx, dy, dw, dh, "decoder\ntrained on\nreal data only", FILL_PIPE)
    for y, h in geo:
        arrow(ax, (x0 + bw, y + h / 2), (dx, dy + dh / 2))

    # LM tiers, one run per tier
    gx, gw, gy, gh = 0.405, 0.19, 0.10, 0.80
    ax.add_patch(FancyBboxPatch((gx, gy), gw, gh, boxstyle="round,pad=0.006,rounding_size=0.01",
                                fc="white", ec=INK2, lw=0.8, ls=(0, (3, 2))))
    ax.text(gx + gw / 2, gy + gh - 0.04, "LM tier, one run each", ha="center", va="top",
            fontsize=6.3, weight="bold")
    tiers = ["L0  no external LM", "L1  n-gram LM", "L2  word trigram\n(speech implants)",
             "L3  + LLM rescoring"]
    ty = [0.67, 0.52, 0.34, 0.16]
    th = [0.11, 0.11, 0.14, 0.11]
    for t, y, h in zip(tiers, ty, th):
        box(ax, gx + 0.015, y, gw - 0.03, h, t, FILL_PIPE, bold_first=False, size=6.6)
    arrow(ax, (dx + dw, dy + dh / 2), (gx, dy + dh / 2))

    # Score and measures
    ox, ow = 0.635, 0.365
    box(ax, ox, 0.63, ow, 0.27,
        "score per condition c\ns(c) = character accuracy = 1 − CER\n"
        "floor = score of an unrelated reference\nshare(c) = (s(c) − floor) / (s(real) − floor)",
        FILL_OUT, size=6.8)
    box(ax, ox, 0.02, ow, 0.55,
        "measures\nlm_share = largest share of\nzeroed, noise and lengthswap\n\n"
        "prior share P = share(lengthswap)\nduration share D =\nshare(noise) − share(lengthswap)\n\n"
        "Δ = max(0, lm_share at L3)\n− max(0, lm_share at L0)",
        FILL_OUT, size=6.8)
    arrow(ax, (gx + gw, 0.765), (ox, 0.765))
    arrow(ax, (ox + ow / 2, 0.63), (ox + ow / 2, 0.57))

    fig.savefig(OUT / "fig1-method.pdf", metadata={"CreationDate": None})
    fig.savefig(OUT / "fig1-method.png", dpi=200)
    plt.close(fig)
    print("wrote", OUT / "fig1-method.png")


if __name__ == "__main__":
    main()
