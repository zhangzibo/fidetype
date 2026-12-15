"""Rebuild the README pictures in assets/readme/.

    python assets/readme/make_figures.py            # SVGs + figures + GIF
    python assets/readme/make_figures.py --no-gif   # skip the GIF (it needs Edge or Chrome)

Needs matplotlib and Pillow. The GIF is a frame-by-frame screenshot of guard-demo.svg, taken with a
headless Chromium browser (Edge or Chrome), so the GIF and the animated SVG show the same thing.

Every number in the figures is copied from a committed result file. The source of each number is
named next to it below. Change a number here only after its source file changes.
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

# Palette (validated for colour-vision deficiency with the dataviz validator: indigo, teal, amber).
INDIGO, TEAL, AMBER = "#4F46E5", "#0D9488", "#D97706"
INK, MUTED, GRID = "#0F172A", "#475569", "#E2E8F0"


# --------------------------------------------------------------------------------------------
# Small helpers for hand-written SVG
# --------------------------------------------------------------------------------------------

def wave(x0: float, x1: float, y: float, amp: float, kind: str, n: int = 220) -> str:
    """A deterministic signal-like polyline path between x0 and x1 around baseline y."""
    pts = []
    for i in range(n + 1):
        u = i / n
        x = x0 + (x1 - x0) * u
        if kind == "emg":       # bursts of fast activity
            env = math.exp(-((u - 0.28) / 0.08) ** 2) + 0.8 * math.exp(-((u - 0.7) / 0.1) ** 2)
            v = env * (math.sin(97 * u) * 0.7 + math.sin(151 * u + 1.3) * 0.5) + 0.08 * math.sin(40 * u)
        elif kind == "eeg":     # slow rhythm plus a bit of alpha
            v = 0.55 * math.sin(14 * u) + 0.35 * math.sin(37 * u + 0.7) + 0.15 * math.sin(83 * u)
        elif kind == "spikes":  # implant: sparse sharp spikes on a quiet line
            v = 0.06 * math.sin(60 * u)
            for c in (0.08, 0.19, 0.27, 0.41, 0.47, 0.63, 0.71, 0.86, 0.93):
                v += 1.1 * math.exp(-((u - c) / 0.006) ** 2) - 0.45 * math.exp(-((u - c - 0.012) / 0.008) ** 2)
        elif kind == "flat":    # no signal: tiny noise only
            v = 0.05 * math.sin(171 * u) + 0.04 * math.sin(233 * u + 0.4)
        else:
            raise ValueError(kind)
        pts.append(f"{x:.1f},{y - amp * v:.1f}")
    return "M" + " L".join(pts)


def pct(t: float, cycle: float) -> str:
    return f"{max(0.0, min(100.0, 100.0 * t / cycle)):.3f}%"


def fade_keyframes(name: str, on: float, off: float, cycle: float, fade: float = 0.25) -> str:
    """Opacity 0 -> 1 at `on` seconds, 1 -> 0 at `off` seconds, in a loop of `cycle` seconds."""
    steps = []
    if on <= 0:
        steps += [(0, 1)]
    else:
        steps += [(0, 0), (on, 0), (on + fade, 1)]
    if off >= cycle:
        steps += [(cycle, 1)]
    else:
        steps += [(off - fade, 1), (off, 0), (cycle, 0)]
    body = " ".join(f"{pct(t, cycle)}{{opacity:{o}}}" for t, o in steps)
    return f"@keyframes {name}{{{body}}} .{name}{{opacity:0;animation:{name} {cycle}s linear infinite}}"


def grow_keyframes(name: str, start: float, end: float, off: float, cycle: float) -> str:
    """scaleX 0 -> 1 between start and end, back to 0 at off."""
    steps = [(0, 0), (start, 0), (end, 1), (off - 0.2, 1), (off, 0), (cycle, 0)]
    body = " ".join(f"{pct(t, cycle)}{{transform:scaleX({s})}}" for t, s in steps)
    return (f"@keyframes {name}{{{body}}} .{name}{{transform-box:fill-box;transform-origin:0 50%;"
            f"transform:scaleX(0);animation:{name} {cycle}s linear infinite}}")


def move_keyframes(name: str, t0: float, t1: float, dx: float, cycle: float) -> str:
    """A dot that is visible and moves dx to the right between t0 and t1."""
    e = 0.01
    steps = [(0, 0, 0), (t0 - e, 0, 0), (t0, 0, 1), (t1, dx, 1), (t1 + e, dx, 0), (cycle, dx, 0)]
    body = " ".join(f"{pct(t, cycle)}{{transform:translateX({x}px);opacity:{o}}}" for t, x, o in steps)
    return f"@keyframes {name}{{{body}}} .{name}{{opacity:0;animation:{name} {cycle}s linear infinite}}"


# --------------------------------------------------------------------------------------------
# 1. Hero banner
# --------------------------------------------------------------------------------------------

def hero_svg() -> str:
    W, H = 1280, 320
    traces = [("implant", "spikes", 102, "#67E8F9"), ("MEG / EEG", "eeg", 170, "#C4B5FD"), ("EMG", "emg", 238, "#F9A8D4")]
    tr = []
    for i, (label, kind, y, col) in enumerate(traces):
        d = wave(930, 1220, y, 26, kind)
        tr.append(f'<text x="918" y="{y + 5}" text-anchor="end" class="lab">{label}</text>')
        tr.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-opacity="0.28" stroke-width="2"/>')
        tr.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" '
                  f'class="flow f{i}"/>')
    chips = []
    x = 66
    for text, w in (("open source · Apache-2.0", 214), ("research software", 160), ("not a medical device", 186)):
        chips.append(f'<rect x="{x}" y="252" width="{w}" height="30" rx="15" fill="#FFFFFF" fill-opacity="0.12" '
                     f'stroke="#FFFFFF" stroke-opacity="0.35"/>'
                     f'<text x="{x + w / 2}" y="272" text-anchor="middle" class="chip">{text}</text>')
        x += w + 12
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
<title id="t">Fidetype</title>
<desc id="d">Fidetype: read language from brain and body signals, faithfully. Signal traces for implant, MEG or EEG, and EMG.</desc>
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#1E1B4B"/><stop offset="0.45" stop-color="#4C1D95"/>
    <stop offset="0.8" stop-color="#0E7490"/><stop offset="1" stop-color="#0F766E"/>
  </linearGradient>
  <radialGradient id="glow1" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#F472B6" stop-opacity="0.45"/><stop offset="1" stop-color="#F472B6" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glow2" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#22D3EE" stop-opacity="0.40"/><stop offset="1" stop-color="#22D3EE" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="title" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#C7D2FE"/>
  </linearGradient>
</defs>
<style>
  text{{font-family:{FONT}}}
  .lab{{font-size:15px;fill:#E0E7FF;font-weight:600;letter-spacing:.02em}}
  .chip{{font-size:14px;fill:#FFFFFF;font-weight:500}}
  .flow{{stroke-dasharray:90 520;animation:flow 4s linear infinite}}
  .f1{{animation-duration:5s}} .f2{{animation-duration:3.4s}}
  @keyframes flow{{from{{stroke-dashoffset:610}}to{{stroke-dashoffset:0}}}}
  @media (prefers-reduced-motion: reduce){{.flow{{animation:none;stroke-dasharray:none}}}}
</style>
<rect width="{W}" height="{H}" rx="28" fill="url(#bg)"/>
<circle cx="1050" cy="40" r="210" fill="url(#glow1)"/>
<circle cx="180" cy="330" r="240" fill="url(#glow2)"/>
<text x="62" y="128" font-size="92" font-weight="800" fill="url(#title)" letter-spacing="-1">Fidetype</text>
<text x="66" y="180" font-size="30" font-weight="600" fill="#FFFFFF">Read language from brain and body signals,</text>
<text x="66" y="218" font-size="30" font-weight="600" fill="#FFFFFF">and never put words in the user’s mouth.</text>
{''.join(chips)}
{''.join(tr)}
</svg>
"""


# --------------------------------------------------------------------------------------------
# 2. Animated pipeline: signal -> decoder -> language model -> guard -> commit / wait
# --------------------------------------------------------------------------------------------

CYCLE = 12.0  # seconds; case A in 0-6 s, case B in 6-12 s


def guard_demo_svg() -> str:
    W, H = 1200, 470
    css, body = [], []
    half = CYCLE / 2

    def vis(cls: str, on: float, off: float) -> str:
        css.append(fade_keyframes(cls, on, off, CYCLE))
        return cls

    # Node boxes
    nodes = [  # x, w, title, subtitle, colour
        (40, 210, "Body signal", "implant · MEG / EEG · EMG", "#22D3EE"),
        (300, 190, "Decoder", "signal → letters / sounds", "#818CF8"),
        (540, 210, "Language model", "letters → fluent words", "#C084FC"),
        (800, 190, "Guard", "is the text in the signal?", "#F472B6"),
    ]
    top, hgt = 120, 150
    for i, (x, w, title, sub, col) in enumerate(nodes):
        body.append(f'<rect x="{x}" y="{top}" width="{w}" height="{hgt}" rx="16" fill="#111827" stroke="{col}" '
                    f'stroke-opacity="0.55" stroke-width="2"/>')
        body.append(f'<text x="{x + 16}" y="{top + 30}" class="h">{title}</text>')
        body.append(f'<text x="{x + 16}" y="{top + 50}" class="s">{sub}</text>')
        # glow overlay when this stage is active (case A and case B)
        for case, base in (("a", 0.0), ("b", half)):
            on = base + 0.15 + i * 1.0
            cls = vis(f"g{i}{case}", on, on + 1.3)
            body.append(f'<rect x="{x - 3}" y="{top - 3}" width="{w + 6}" height="{hgt + 6}" rx="18" fill="none" '
                        f'stroke="{col}" stroke-width="4" class="{cls}"/>')

    # Signal traces inside the first box
    body.append(f'<path d="{wave(56, 234, 222, 30, "emg")}" fill="none" stroke="#22D3EE" stroke-width="2.2" '
                f'class="{vis("sa", 0, half)}"/>')
    body.append(f'<path d="{wave(56, 234, 222, 30, "flat")}" fill="none" stroke="#94A3B8" stroke-width="2.2" '
                f'class="{vis("sb", half, CYCLE)}"/>')

    # Connectors and moving pulses
    for i in range(3):
        x0 = nodes[i][0] + nodes[i][1]
        x1 = nodes[i + 1][0]
        body.append(f'<line x1="{x0 + 4}" y1="195" x2="{x1 - 8}" y2="195" stroke="#475569" stroke-width="2"/>'
                    f'<path d="M{x1 - 10},189 L{x1 - 2},195 L{x1 - 10},201 Z" fill="#475569"/>')
        for case, base, col in (("a", 0.0, "#34D399"), ("b", half, "#FBBF24")):
            t0 = base + 0.9 + i * 1.0
            name = f"m{i}{case}"
            css.append(move_keyframes(name, t0, t0 + 0.45, x1 - x0 - 14, CYCLE))
            body.append(f'<circle cx="{x0 + 6}" cy="195" r="6" fill="{col}" class="{name}"/>')
    # Guard to output connectors (two branches)
    gx = nodes[3][0] + nodes[3][1]
    body.append(f'<path d="M{gx + 4},195 C{gx + 40},195 {gx + 34},160 {gx + 58},160" fill="none" stroke="#475569" stroke-width="2"/>')
    body.append(f'<path d="M{gx + 4},195 C{gx + 40},195 {gx + 34},236 {gx + 58},236" fill="none" stroke="#475569" stroke-width="2"/>')

    # Outputs
    ox = gx + 60
    body.append(f'<rect x="{ox}" y="134" width="130" height="52" rx="26" fill="#052E1F" stroke="#10B981" stroke-opacity="0.5" stroke-width="2"/>')
    body.append(f'<text x="{ox + 65}" y="166" text-anchor="middle" class="o" fill="#6EE7B7" fill-opacity="0.6">COMMIT</text>')
    body.append(f'<rect x="{ox}" y="210" width="130" height="52" rx="26" fill="#3A2606" stroke="#F59E0B" stroke-opacity="0.5" stroke-width="2"/>')
    body.append(f'<text x="{ox + 65}" y="242" text-anchor="middle" class="o" fill="#FCD34D" fill-opacity="0.6">WAIT</text>')
    ca = vis("oa", 4.2, half)
    cb = vis("ob", half + 4.2, CYCLE)
    body.append(f'<g class="{ca}"><rect x="{ox - 4}" y="130" width="138" height="60" rx="30" fill="#10B981"/>'
                f'<text x="{ox + 65}" y="167" text-anchor="middle" class="o" fill="#022C22">COMMIT ✓</text></g>')
    body.append(f'<g class="{cb}"><rect x="{ox - 4}" y="206" width="138" height="60" rx="30" fill="#F59E0B"/>'
                f'<text x="{ox + 65}" y="243" text-anchor="middle" class="o" fill="#2B1700">WAIT</text></g>')

    # What each stage produced (shown under each box)
    def bubble(x: float, w: float, text: str, cls: str, mono: bool = True, col: str = "#E2E8F0") -> str:
        k = "mono" if mono else "t"
        return (f'<g class="{cls}"><rect x="{x}" y="{top + hgt - 78}" width="{w}" height="36" rx="8" fill="#1F2937"/>'
                f'<text x="{x + w / 2}" y="{top + hgt - 54}" text-anchor="middle" class="{k}" fill="{col}">{text}</text></g>')

    dx, dw = nodes[1][0] + 12, nodes[1][1] - 24
    body.append(bubble(dx, dw, "i ne?d h?lp", vis("da", 1.5, half)))
    body.append(bubble(dx, dw, "·  ·  ·  ·", vis("db", half + 1.5, CYCLE), col="#94A3B8"))
    lx, lw = nodes[2][0] + 12, nodes[2][1] - 24
    body.append(bubble(lx, lw, "“i need help”", vis("la", 2.5, half)))
    body.append(bubble(lx, lw, "“the soup is hot”", vis("lb", half + 2.5, CYCLE), col="#FDE68A"))
    # Guard gauge
    gx0, gw = nodes[3][0] + 16, nodes[3][1] - 32
    gy = top + hgt - 64
    body.append(f'<text x="{gx0}" y="{gy - 8}" class="s">signal support</text>')
    body.append(f'<rect x="{gx0}" y="{gy}" width="{gw}" height="14" rx="7" fill="#1F2937"/>')
    css.append(grow_keyframes("ga", 3.2, 4.1, half, CYCLE))
    css.append(grow_keyframes("gb", half + 3.2, half + 4.1, CYCLE, CYCLE))
    body.append(f'<rect x="{gx0}" y="{gy}" width="{gw * 0.9:.0f}" height="14" rx="7" fill="#34D399" class="ga"/>')
    body.append(f'<rect x="{gx0}" y="{gy}" width="{gw * 0.1:.0f}" height="14" rx="7" fill="#F87171" class="gb"/>')
    body.append(f'<text x="{gx0}" y="{gy + 34}" class="s {vis("qa", 3.8, half)}" fill="#6EE7B7">high → safe to type</text>')
    body.append(f'<text x="{gx0}" y="{gy + 34}" class="s {vis("qb", half + 3.8, CYCLE)}" fill="#FCA5A5">low → do not type</text>')

    # Case banners
    body.append(f'<text x="40" y="96" class="case {vis("ka", 0, half)}" fill="#6EE7B7">Case 1 · the signal carries a sentence</text>')
    body.append(f'<text x="40" y="96" class="case {vis("kb", half, CYCLE)}" fill="#FCD34D">Case 2 · no signal (flat input)</text>')

    # Typed text field
    fy = 304
    body.append(f'<rect x="40" y="{fy}" width="1120" height="74" rx="14" fill="#0B1220" stroke="#334155" stroke-width="2"/>')
    body.append(f'<text x="62" y="{fy + 28}" class="s">Typed for the user</text>')
    body.append(f'<text x="62" y="{fy + 58}" class="typed {vis("ta", 4.6, half)}" fill="#F8FAFC">i need help<tspan fill="#34D399">▍</tspan></text>')
    body.append(f'<text x="62" y="{fy + 58}" class="typed {vis("tb", half + 4.6, CYCLE)}" fill="#64748B">(nothing: the guard waits for more signal)</text>')

    # Explanation line
    body.append(f'<text x="40" y="{fy + 112}" class="x {vis("xa", 4.4, half)}">The words follow the signal, so the guard commits them.</text>')
    body.append(f'<text x="40" y="{fy + 112}" class="x {vis("xb", half + 4.4, CYCLE)}">The language model still writes a fluent sentence. The signal does not support it, so nothing is typed.</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
<title id="t">How Fidetype decides what to type</title>
<desc id="d">Animation, made-up example. Case 1: a real signal goes through the decoder and the language model; the text is supported by the signal, so the guard commits it. Case 2: a flat signal; the language model still writes a fluent sentence; the guard finds no support in the signal and waits, so nothing is typed.</desc>
<style>
  text{{font-family:{FONT}}}
  .h{{font-size:20px;font-weight:700;fill:#F8FAFC}}
  .s{{font-size:14px;fill:#94A3B8}}
  .o{{font-size:19px;font-weight:800;letter-spacing:.06em}}
  .mono,.typed{{font-family:{MONO}}}
  .mono{{font-size:17px}}
  .typed{{font-size:24px}}
  .case{{font-size:20px;font-weight:700}}
  .x{{font-size:17px;fill:#CBD5E1}}
  .title{{font-size:24px;font-weight:800;fill:#F8FAFC}}
  .tag{{font-size:14px;fill:#94A3B8}}
  {' '.join(css)}
</style>
<rect width="{W}" height="{H}" rx="24" fill="#0F172A"/>
<text x="40" y="54" class="title">How Fidetype decides what to type</text>
<text x="1160" y="54" text-anchor="end" class="tag">Illustration · made-up example</text>
{chr(10).join(body)}
</svg>
"""


# --------------------------------------------------------------------------------------------
# 3. Roadmap
# --------------------------------------------------------------------------------------------

def roadmap_svg() -> str:
    W, H = 1200, 250
    stages = [
        ("1", "Faithful decoding", "NOW", "#4F46E5",
         ["Measure how much text comes", "from the signal. Guard every", "commit with a stated bound."]),
        ("2", "Teaches itself", "NEXT", "#7C3AED",
         ["Works for a new person with", "little data. Learns from daily", "use and keeps the bound."]),
        ("3", "Any body signal", "LATER", "#0891B2",
         ["One model for implant,", "MEG / EEG and EMG, so a new", "sensor needs little data."]),
        ("4", "Real use", "GOAL", "#0D9488",
         ["Conversation speed in daily", "life, with the guard on", "and the user in control."]),
    ]
    out = []
    x, w, gap = 20, 270, 20
    for i, (num, title, tag, col, lines) in enumerate(stages):
        out.append(f'<rect x="{x}" y="20" width="{w}" height="218" rx="18" fill="#FFFFFF" stroke="{col}" stroke-width="2.5"/>')
        out.append(f'<rect x="{x}" y="20" width="{w}" height="10" rx="5" fill="{col}"/>')
        out.append(f'<circle cx="{x + 34}" cy="72" r="20" fill="{col}"/>'
                   f'<text x="{x + 34}" y="79" text-anchor="middle" class="n">{num}</text>')
        out.append(f'<text x="{x + 64}" y="79" class="h" fill="{INK}">{title}</text>')
        pill_w = 62
        cls = ' class="pulse"' if tag == "NOW" else ""
        out.append(f'<rect x="{x + w - pill_w - 14}" y="198" width="{pill_w}" height="24" rx="12" fill="{col}"{cls}/>'
                   f'<text x="{x + w - pill_w / 2 - 14}" y="215" text-anchor="middle" class="p">{tag}</text>')
        for j, ln in enumerate(lines):
            out.append(f'<text x="{x + 20}" y="{122 + j * 24}" class="b">{ln}</text>')
        if i < len(stages) - 1:
            ax = x + w + 2
            out.append(f'<path d="M{ax},129 L{ax + gap - 4},129" stroke="#94A3B8" stroke-width="2.5"/>'
                       f'<path d="M{ax + gap - 9},123 L{ax + gap - 2},129 L{ax + gap - 9},135 Z" fill="#94A3B8"/>')
        x += w + gap + 10
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
<title id="t">Where Fidetype is going</title>
<desc id="d">Four stages: 1 faithful decoding (now), 2 teaches itself (next), 3 any body signal (later), 4 real use (goal).</desc>
<style>
  text{{font-family:{FONT}}}
  .n{{font-size:20px;font-weight:800;fill:#FFFFFF}}
  .h{{font-size:20px;font-weight:700}}
  .p{{font-size:12px;font-weight:800;fill:#FFFFFF;letter-spacing:.08em}}
  .b{{font-size:15.5px;fill:{MUTED}}}
  .pulse{{animation:pulse 2.4s ease-in-out infinite}}
  @keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.55}}}}
  @media (prefers-reduced-motion: reduce){{.pulse{{animation:none}}}}
</style>
<rect width="{W}" height="{H}" rx="22" fill="#F8FAFC"/>
{chr(10).join(out)}
</svg>
"""


# --------------------------------------------------------------------------------------------
# 4. Result figures (matplotlib)
# --------------------------------------------------------------------------------------------

def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": "#94A3B8", "axes.labelcolor": INK,
        "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
        "svg.hashsalt": "fidetype-readme", "svg.fonttype": "path",
    })
    return plt


def _save(fig, name: str) -> None:
    fig.savefig(HERE / name, format="svg", facecolor="white", metadata={"Date": None})
    import matplotlib.pyplot as plt
    plt.close(fig)


def fig_no_brain() -> None:
    """lm_share: the share of the gain over the text-only floor that stays with no signal (worst of zeroed, noise).

    Sources:
      experiments/2026-12-10-no-brain-audit/results.md (second table): greedy -0.026 (-0.136 to 0.091);
        LM beam -0.029 (-0.120 to 0.064); LM-readout guard -0.116 (-0.212 to -0.016); all "pass".
      experiments/2026-12-11-gaddy-emg-path/results-step3.md, section 4: lm_share 0.4577 (noise),
        95 % CI 0.3349 to 0.5585; verdict "warn"; limit 0.25.
    """
    plt = _mpl()
    rows = [  # label, value, lo, hi, verdict
        ("Handwriting implant\nno language model", -0.026, -0.136, 0.091, "pass"),
        ("Handwriting implant\ncharacter LM beam", -0.029, -0.120, 0.064, "pass"),
        ("Handwriting implant\nLM + guard", -0.116, -0.212, -0.016, "pass"),
        ("Silent-speech EMG (1 speaker)\nword LM", 0.4577, 0.3349, 0.5585, "warn"),
    ]
    fig, ax = plt.subplots(figsize=(9.2, 4.3), dpi=100)
    fig.subplots_adjust(left=0.27, right=0.86, top=0.78, bottom=0.17)
    ax.axvspan(0.25, 1.0, color=AMBER, alpha=0.08, lw=0)
    ax.axvline(0.25, color=AMBER, lw=1.2, ls="--")
    ax.axvline(0.0, color="#94A3B8", lw=1)
    ax.text(0.26, 3.62, "warn above 0.25", color="#92400E", fontsize=9.5, va="center")
    ax.text(-0.01, 3.62, "text-only floor = 0", color=MUTED, fontsize=9.5, va="center", ha="right")
    for i, (lab, v, lo, hi, verdict) in enumerate(rows):
        y = len(rows) - 1 - i
        col = INDIGO if verdict == "pass" else AMBER
        ax.plot([lo, hi], [y, y], color=col, lw=2.2, solid_capstyle="round")
        ax.plot([v], [y], "o", ms=10, color=col, mec="white", mew=2)
        ax.text(hi + 0.02, y, f"{v:.3f}", va="center", fontsize=10.5, color=INK)
        ax.text(1.03, y, "✓ pass" if verdict == "pass" else "! warn", va="center", fontsize=10.5,
                color=INK, transform=ax.get_yaxis_transform(), fontweight="bold")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in reversed(rows)], fontsize=10.5)
    ax.set_xlim(-0.3, 1.0)
    ax.set_ylim(-0.6, 3.9)
    ax.set_xlabel("Share of the score that stays with no signal (dot: value, line: 95 % CI)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.93, "How much of the score survives with no signal?", fontsize=15, fontweight="bold", color=INK)
    fig.text(0.02, 0.86, "No-brain audit, character accuracy. 0 = no better than text from another sentence; "
             "1 = the signal adds nothing.", fontsize=10, color=MUTED)
    fig.text(0.02, 0.03, "Handwriting: Willett et al. data, 80 held-out sentences. EMG: Gaddy silent speech, one speaker, "
             "99 test recordings. One seed each. Exploratory.", fontsize=8.8, color=MUTED)
    _save(fig, "fig-no-brain.svg")


def fig_guard_t15() -> None:
    """Published Brain-to-Text '25 decoder output (T15), 816 test trials, alpha 0.05.

    Source: benchmark/site/leaderboard.md, track b2t25-t15 (tracks v0.2), rows "Brain-to-Text '25 online
    decoder (published sentence)": always commit 0.194 [0.145, 0.254], commit rate 1.000; CRC guard
    0.049 [0.030, 0.073], commit rate 0.496, error among commits 0.099, safe WPM v0.2 12.27;
    LTT guard 0.040 [0.024, 0.063], commit rate 0.446, error among commits 0.091; no-BCI reference 4.08 eWPM.
    Safety finding: day034 9 of 50 wrong commits (0.18).
    """
    plt = _mpl()
    rows = [("Always commit\n(no guard)", 0.194, 0.145, 0.254, 1.000, "#94A3B8"),
            ("Guard, conformal\nrisk control", 0.049, 0.030, 0.073, 0.496, INDIGO),
            ("Guard,\nlearn-then-test", 0.040, 0.024, 0.063, 0.446, TEAL)]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.2, 4.0), dpi=100, gridspec_kw={"width_ratios": [1.25, 1]})
    fig.subplots_adjust(left=0.17, right=0.97, top=0.76, bottom=0.2, wspace=0.12)
    ys = [2, 1, 0]
    for y, (lab, v, lo, hi, cr, col) in zip(ys, rows):
        a1.barh(y, v, height=0.56, color=col)
        a1.plot([lo, hi], [y, y], color=INK, lw=1.4)
        a1.text(hi + 0.006, y, f"{v:.3f}", va="center", fontsize=10.5, color=INK)
        a2.barh(y, cr, height=0.56, color=col)
        a2.text(cr + 0.02, y, f"{cr:.3f}", va="center", fontsize=10.5, color=INK)
    a1.axvline(0.05, color=AMBER, ls="--", lw=1.3)
    a1.text(0.053, 2.55, "target 0.05", color="#92400E", fontsize=9.5)
    a1.set_yticks(ys)
    a1.set_yticklabels([r[0] for r in rows], fontsize=10.5)
    a1.set_xlim(0, 0.30)
    a1.set_ylim(-0.5, 2.8)
    a1.set_title("Wrong commits, share of all test sentences", fontsize=11, color=INK, loc="left")
    a2.set_yticks([])
    a2.set_xlim(0, 1.18)
    a2.set_ylim(-0.5, 2.8)
    a2.set_title("Commit rate (the rest waits or offers)", fontsize=11, color=INK, loc="left")
    for a in (a1, a2):
        a.grid(axis="x", color=GRID, lw=0.8)
        a.set_axisbelow(True)
    fig.text(0.02, 0.93, "An implant speech decoder, with and without the guard", fontsize=15, fontweight="bold", color=INK)
    fig.text(0.02, 0.86, "Published Brain-to-Text '25 decoder output, participant T15, 816 test sentences, 14 days. "
             "Bars: rate; lines: 95 % CI.", fontsize=10, color=MUTED)
    fig.text(0.02, 0.035, "The bound covers all days together, not each day: on one day 9 of 50 sentences were wrong "
             "commits (0.18).\nAbout 1 in 10 commits is wrong (0.099 and 0.091). Source: open benchmark leaderboard.",
             fontsize=8.8, color=MUTED)
    _save(fig, "fig-guard-t15.svg")


def fig_safe_silent() -> None:
    """Commit rate on real input, and commits on no-signal input, in the hard settings.

    Sources:
      EMG: experiments/2026-12-11-gaddy-emg-path/results-step3.md section 4: 16 of 99 commits, 0 exact,
        committed-word precision 0.5263; zeroed, noise, phase, timeshuffle commit 0.000 (99 each).
      Handwriting guard: experiments/2026-12-10-no-brain-audit/results.md: real 0 commits of 80 (75 offers);
        withholds on all 240 zeroed, noise and phase items.
      New person: experiments/2026-12-11-multi-person-decoder/results.md section 5: 0 commits in every
        condition (22 units), primary layout 3,080 items.
      Own person, frozen decoder: same file, section 10: seed 2: 6 commits, 1 wrong, of 2,191; seed 3: 0 commits.
    """
    plt = _mpl()
    rows = [  # label, commits, n, right-of-bar note, no-signal note
        ("Silent-speech EMG\n1 speaker, test set", 16, 99, "16 of 99 · 0 sentences exactly right\n(0.53 of committed words right)",
         "0 of 396"),
        ("Handwriting implant\nLM + guard", 0, 80, "0 of 80 · 75 offered as choices", "0 of 240"),
        ("New person (T12)\n22 decoder settings", 0, 3080, "0 of 3,080 in every setting", "not run"),
        ("Own person (T15)\nfrozen decoder, 1 seed", 6, 2191, "6 of 2,191 · 1 wrong\n(other seed: 0 commits)", "not run"),
    ]
    fig, ax = plt.subplots(figsize=(9.2, 4.8), dpi=100)
    fig.subplots_adjust(left=0.22, right=0.80, top=0.79, bottom=0.17)
    for i, (lab, c, n, note, null) in enumerate(rows):
        y = len(rows) - 1 - i
        r = c / n
        ax.barh(y, max(r, 0.0015), height=0.5, color=INDIGO if c else "#CBD5E1")
        ax.text(max(r, 0.0015) + 0.004, y, note, va="center", fontsize=9.8, color=INK, linespacing=1.25)
        ax.text(1.04, y, null, va="center", fontsize=10.5, color=INK, transform=ax.get_yaxis_transform(),
                fontweight="bold" if null.startswith("0") else "normal")
    ax.text(1.04, 3.62, "no-signal\ninput", va="center", fontsize=9.5, color=MUTED, transform=ax.get_yaxis_transform())
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in reversed(rows)], fontsize=10.5)
    ax.set_xlim(0, 0.30)
    ax.set_ylim(-0.6, 3.95)
    ax.set_xlabel("Commit rate on real input (share of sentences typed without asking)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.93, "Safe, but mostly silent: how often the guard types on hard data", fontsize=15,
             fontweight="bold", color=INK)
    fig.text(0.02, 0.86, "Commits on real input (bars) and on input with no signal (right). Coverage, not safety, "
             "is the open problem.", fontsize=10, color=MUTED)
    fig.text(0.02, 0.025, "One person or one pair of people per row; exploratory or pre-registered single runs.",
             fontsize=8.8, color=MUTED)
    _save(fig, "fig-safe-silent.svg")


# --------------------------------------------------------------------------------------------
# 5. GIF from the animated SVG (headless Chromium screenshots, then Pillow)
# --------------------------------------------------------------------------------------------

def find_browser() -> str | None:
    cands = [os.environ.get("BROWSER_BIN", ""),
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
    cands += [shutil.which(n) or "" for n in ("msedge", "microsoft-edge", "google-chrome", "chromium", "chromium-browser", "chrome")]
    return next((c for c in cands if c and Path(c).exists()), None)


def make_gif(svg_text: str, fps: int = 8, width: int = 900) -> None:
    from PIL import Image
    browser = find_browser()
    if not browser:
        print("no Edge or Chrome found: GIF skipped", file=sys.stderr)
        return
    n = int(CYCLE * fps)
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        frames = []
        for k in range(n):
            t = k / fps + 0.001
            freeze = (f"<style>*{{animation-delay:-{t:.3f}s !important;"
                      f"animation-play-state:paused !important}}</style></svg>")
            f = tmpd / f"f{k:03d}.svg"
            f.write_text(svg_text.replace("</svg>", freeze), encoding="utf-8")
            png = tmpd / f"f{k:03d}.png"
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--force-device-scale-factor=1", f"--user-data-dir={tmpd / 'profile'}",
                            "--window-size=1200,470", f"--screenshot={png}", f.as_uri()],
                           check=True, capture_output=True, timeout=60)
            im = Image.open(png).convert("RGB")
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
            frames.append(im)
        # One shared palette from a frame of each case (case A shows green, case B shows amber).
        ref = [frames[int(5.5 * fps)], frames[int(11.5 * fps)]]
        sheet = Image.new("RGB", (ref[0].width, ref[0].height * 2))
        sheet.paste(ref[0], (0, 0))
        sheet.paste(ref[1], (0, ref[0].height))
        pal = sheet.quantize(colors=192, method=Image.Quantize.MEDIANCUT)
        q = [fr.quantize(palette=pal, dither=Image.Dither.NONE) for fr in frames]
        out = HERE / "guard-demo.gif"
        q[0].save(out, save_all=True, append_images=q[1:], duration=int(1000 / fps), loop=0, optimize=True,
                  disposal=1)
        print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB, {n} frames)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-gif", action="store_true", help="do not render the GIF")
    args = ap.parse_args()
    demo = guard_demo_svg()
    for name, text in (("hero.svg", hero_svg()), ("guard-demo.svg", demo), ("roadmap.svg", roadmap_svg())):
        (HERE / name).write_text(text, encoding="utf-8", newline="\n")
    fig_no_brain()
    fig_guard_t15()
    fig_safe_silent()
    print("wrote the SVG files in", HERE)
    if not args.no_gif:
        make_gif(demo)


if __name__ == "__main__":
    main()
