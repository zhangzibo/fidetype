"""Figures and tables of preprint 1, made only from the aggregate result files.

Inputs (one folder): ``<ds>-report.json``, ``<ds>-words.json`` and ``family.json`` as the frozen
harness writes them (experiments/2026-12-13-preprint1-lm-share-audit). These hold counts and
scores, never text.

    .venv\\Scripts\\python.exe -I papers/preprint1/make_figures.py <results dir> <out dir>

Before the audit is complete, run it only on the dev folder (practice items): every figure then
carries the label "DEV ITEMS - NOT A RESULT".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ORDER = ("t15", "t12", "hw", "ge", "e2q", "sb")  # prereg section 3a
NAME = {
    "t15": "Speech implant (T15)",
    "t12": "Speech implant (T12)",
    "hw": "Handwriting implant (T5)",
    "ge": "Silent speech, face EMG",
    "e2q": "Typing, wrist EMG",
    "sb": "Typing, MEG (Spanish)",
}
TIER_LABEL = {"L0": "none", "L1": "n-gram", "L2": "word 3-gram", "L3": "+ LLM"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"  # categorical slots 1 and 2; neutral

plt.rcParams.update({
    "font.size": 7, "axes.titlesize": 7, "axes.labelsize": 7, "xtick.labelsize": 6.5,
    "ytick.labelsize": 6.5, "legend.fontsize": 6.5, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42,
})


def load(d: Path) -> tuple[dict, dict, dict]:
    rep = {ds: json.loads((d / f"{ds}-report.json").read_text(encoding="utf-8"))
           for ds in ORDER if (d / f"{ds}-report.json").is_file()}
    words = {ds: json.loads((d / f"{ds}-words.json").read_text(encoding="utf-8"))
             for ds in ORDER if (d / f"{ds}-words.json").is_file()}
    fam = json.loads((d / "family.json").read_text(encoding="utf-8")) if (d / "family.json").is_file() else {}
    return rep, words, fam


def wrap(ds: str) -> str:
    return NAME[ds].replace(" (", "\n(").replace(", ", "\n")


def is_dev(rep: dict) -> bool:
    return any("dev" in str(r.get("item_source", "")) for r in rep.values())


def tiers(r: dict) -> list[str]:
    return [t for t in ("L0", "L1", "L2", "L3") if t in r["intervals"]]


def stamp(fig, dev: bool) -> None:
    if dev:
        fig.text(0.5, 1.0, "DEV ITEMS - NOT A RESULT", ha="center", va="bottom", color="#ec4647",
                 fontsize=8, weight="bold")


def save(fig, out: Path, name: str) -> None:
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None})
    fig.savefig(out / f"{name}.png", dpi=200)
    plt.close(fig)


def grid(n: int):
    fig, axes = plt.subplots(2, 3, figsize=(7.0, 3.9), sharey=True)
    return fig, axes.ravel()


def fig_tiers(rep: dict, out: Path, dev: bool) -> None:
    """Fig. 2: share of the score without signal, by LM tier (fixed-floor 95 % intervals)."""
    fig, axes = grid(len(rep))
    for ax, ds in zip(axes, ORDER):
        if ds not in rep:
            ax.set_visible(False)
            continue
        r = rep[ds]
        ts = tiers(r)
        x = list(range(len(ts)))
        v = [r["intervals"][t]["lm_share_fixed_floor"]["value"] for t in ts]
        lo = [r["intervals"][t]["lm_share_fixed_floor"]["ci95"][0] for t in ts]
        hi = [r["intervals"][t]["lm_share_fixed_floor"]["ci95"][1] for t in ts]
        ax.axhline(0, color=INK2, lw=0.6)
        ax.axhline(0.10, color=GRAY, lw=0.8, ls="--")
        ax.fill_between(x, lo, hi, color=BLUE, alpha=0.15, lw=0)
        ax.plot(x, v, "-o", color=BLUE, lw=2, ms=4, mec="white", mew=1)
        ax.set_xticks(x, [TIER_LABEL[t] for t in ts])
        ax.set_title(f"{NAME[ds]}\nn = {r.get('primary_items', r['items'])} items, {r['clusters']} clusters")
    axes[0].set_ylabel("lm_share (share of score\nwithout signal)")
    axes[3].set_ylabel("lm_share (share of score\nwithout signal)")
    axes[0].annotate("0.10", (0, 0.10), xytext=(2, 2), textcoords="offset points", color=INK2, fontsize=6)
    fig.supxlabel("Language-model stages added", fontsize=7)
    fig.tight_layout()
    stamp(fig, dev)
    save(fig, out, "fig2-share-by-tier")


def fig_parts(rep: dict, out: Path, dev: bool) -> None:
    """Fig. 3: prior share P (lengthswap) and duration share D at L0 and L3, with 95 % intervals."""
    fig, ax = plt.subplots(figsize=(7.0, 2.4))
    ds_list = [ds for ds in ORDER if ds in rep]
    for i, ds in enumerate(ds_list):
        iv = rep[ds]["intervals"]
        for j, (t, mk) in enumerate((("L0", "o"), ("L3", "s"))):
            for k, (key, col) in enumerate((("lengthswap", ORANGE), ("duration_share", BLUE))):
                x = i + (j - 0.5) * 0.36 + (k - 0.5) * 0.14
                q = iv[t][key]
                ax.errorbar(x, q["value"], yerr=[[q["value"] - q["ci95"][0]], [q["ci95"][1] - q["value"]]],
                            fmt=mk, color=col, ms=4.5, mec="white", mew=0.8, elinewidth=1, capsize=0,
                            label=(("prior share P" if key == "lengthswap" else "duration share D")
                                   + f", {TIER_LABEL[t]}") if i == 0 else None)
    ax.axhline(0, color=INK2, lw=0.6)
    ax.set_xticks(range(len(ds_list)), [wrap(d) for d in ds_list])
    ax.set_ylabel("share of score")
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.30))
    fig.tight_layout()
    stamp(fig, dev)
    save(fig, out, "fig3-prior-and-duration")


def fig_words(words: dict, out: Path, dev: bool) -> None:
    """Fig. 4: right words without signal, above chance, by surprisal quintile (L0 and L3)."""
    fig, axes = grid(len(words))
    for ax, ds in zip(axes, ORDER):
        if ds not in words:
            ax.set_visible(False)
            continue
        w = words[ds]
        x = [1, 2, 3, 4, 5]
        ax.axhline(0, color=INK2, lw=0.6)
        top = "L3" if "L3" in w["tiers"] else max(w["tiers"])
        for t, col in (("L0", GRAY), (top, BLUE)):
            c = w["tiers"][t]["curve"]
            v = [q["lm_only"]["rate"] - q["floor"] for q in c]
            lo = [q["lm_only"]["ci95"][0] - q["floor"] for q in c]
            hi = [q["lm_only"]["ci95"][1] - q["floor"] for q in c]
            ax.fill_between(x, lo, hi, color=col, alpha=0.15, lw=0)
            ax.plot(x, v, "-o", color=col, lw=2, ms=4, mec="white", mew=1,
                    label=f"LM stages: {TIER_LABEL[t]}")
        ax.set_xticks(x, ["Q1\nleast\nsurprising", "Q2", "Q3", "Q4", "Q5\nmost\nsurprising"])
        ax.set_title(f"{NAME[ds]}\n{w['words']} reference words")
    axes[0].legend(frameon=False, loc="upper right")
    for a in (axes[0], axes[3]):
        a.set_ylabel("right words without signal\nminus chance")
    fig.supxlabel("Surprisal quintile of the reference word (LLM bits)", fontsize=7)
    fig.tight_layout()
    stamp(fig, dev)
    save(fig, out, "fig4-words-by-surprisal")


def f3(x) -> str:
    return "—" if x is None else f"{x:+.3f}" if x < 0 or x > 0 else "0.000"


def ci(q) -> str:
    return f"[{q[0]:.3f}, {q[1]:.3f}]"


def table_main(rep: dict, fam: dict) -> str:
    """Table 7: per-dataset scores, shares and the primary contrast; H1 below."""
    prim = fam.get("primary", {})
    rows = ["| Data set | Items | Clusters | Accuracy L0 → L3 | Floor | lm_share L0 [95 % CI] | lm_share L3 [95 % CI] "
            "| Δ [95 % CI] | Holm p | H2 |", "|---|---:|---:|---|---:|---|---|---|---:|---|"]
    for ds in ORDER:
        if ds not in rep:
            continue
        r, iv = rep[ds], rep[ds]["intervals"]
        top = "L3" if "L3" in iv else tiers(r)[-1]
        d = prim.get("datasets", {}).get(ds)
        ex = prim.get("excluded", {}).get(ds)
        acc = f"{r['tiers']['L0']['real_char_accuracy']:.3f} → {r['tiers'][top]['real_char_accuracy']:.3f}"
        a = iv["L0"]["lm_share_fixed_floor"]
        b = iv[top]["lm_share_fixed_floor"]
        if d:
            tail = f"{f3(d['delta'])} {ci(d['ci95'])} | {d['p_holm']:.3f} | {'pass' if d['h2'] else 'fail'} |"
        else:
            tail = f"left out: {ex or 'no contrast'} | — | — |"
        rows.append(f"| {NAME[ds]} | {r.get('primary_items', r['items'])} | {r['clusters']} | {acc} | "
                    f"{r['floor']:.3f} | {a['value']:.3f} {ci(a['ci95'])} | {b['value']:.3f} {ci(b['ci95'])} | {tail}")
    h = prim.get("h1")
    if h:
        rows.append("")
        rows.append(f"Pooled Δ (random effects, k = {h['k']}): {f3(h['mean'])}, one-sided 95 % lower bound "
                    f"{f3(h['lower_one_sided'])}, two-sided [{h['ci_low']:.3f}, {h['ci_high']:.3f}], "
                    f"τ² = {h['tau2']:.4f}. H1: {'pass' if h['pass'] else 'fail'}. "
                    f"Reading: {prim.get('reading', '—')}. Material share (L3 fixed-floor lower bound "
                    f"above 0.10): {', '.join(NAME[m] for m in prim.get('material', [])) or 'none'}.")
    return "\n".join(rows) + "\n"


def table_sens(fam: dict) -> str:
    """Table S2: the pooled contrast under each pre-registered sensitivity."""
    rows = ["| Analysis | k | Pooled Δ | One-sided lower bound | H1 |", "|---|---:|---:|---:|---|"]
    for key, v in fam.items():
        if isinstance(v, dict) and "h1" in v:
            h = v["h1"]
            rows.append(f"| {key} | {h['k']} | {f3(h['mean'])} | {f3(h['lower_one_sided'])} | "
                        f"{'pass' if h['pass'] else 'fail'} |")
    return "\n".join(rows) + "\n"


def table_words(words: dict) -> str:
    """Table S1: per-word measures at L3 (or the top tier), with 95 % cluster-bootstrap intervals."""
    rows = ["| Data set | Reference words | Real word rate | LM-only word rate | Chance | Excess over chance "
            "| Slope Q1 − Q5 |", "|---|---:|---|---|---:|---|---|"]
    for ds in ORDER:
        if ds not in words:
            continue
        w = words[ds]
        t = w["tiers"]["L3" if "L3" in w["tiers"] else max(w["tiers"])]
        def rc(q, key="rate"):
            return f"{q[key]:.3f} {ci(q['ci95'])}"
        rows.append(f"| {NAME[ds]} | {w['words']} | {rc(t['real_word_rate'])} | {rc(t['lm_only_word_rate'])} | "
                    f"{w['hit_floor']['rate']:.3f} | {t['excess_over_chance']['rate']:.3f} "
                    f"{ci(t['excess_over_chance']['ci95'])} | {t['slope_q1_minus_q5']['value']:.3f} "
                    f"{ci(t['slope_q1_minus_q5']['ci95'])} |")
    return "\n".join(rows) + "\n"


def main(src: str, dst: str) -> None:
    d, out = Path(src), Path(dst)
    out.mkdir(parents=True, exist_ok=True)
    rep, words, fam = load(d)
    if not rep:
        raise SystemExit(f"no <ds>-report.json in {d}")
    dev = is_dev(rep)
    fig_parts(rep, out, dev)
    fig_tiers(rep, out, dev)
    if words:
        fig_words(words, out, dev)
    head = "> DEV ITEMS - NOT A RESULT\n\n" if dev else ""
    (out / "table7-main.md").write_text(head + table_main(rep, fam), encoding="utf-8")
    if words:
        (out / "table-s1-words.md").write_text(head + table_words(words), encoding="utf-8")
    if fam:
        (out / "table-s2-sensitivity.md").write_text(head + table_sens(fam), encoding="utf-8")
    print(f"wrote {len(list(out.iterdir()))} files to {out} (dev={dev})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
