"""Build the bioRxiv PDF of preprint 1 from manuscript.md, supplement.md and the figure PNGs.

The build does not change manuscript.md or supplement.md. It only cleans the build input:
- it removes the internal banners, the draft markers and any placeholder lines,
- it turns repository-relative links into GitHub links at a fixed commit,
- it puts Fig. 1-4 into the text, after the paragraph that first cites each figure,
- it adds the supplement (Tables S1 and S2) after the references, on a new page.

Then Microsoft Edge (headless) prints the HTML to PDF, without the browser
header and footer (they would show a local path).

Usage (repo root):
    .venv\\Scripts\\python.exe -I papers\\preprint1\\biorxiv\\build_pdf.py [--commit <sha>]
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
REPO = PAPER.parent.parent
GITHUB = "https://github.com/zhangzibo/fidetype"
EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

AUTHOR = "Zibo Zhang"
AFFILIATION = "Independent researcher"

FIGURES = {
    "fig1-method.png": (
        "Fig. 1",
        "The audit. Each decoder reads the real signal and three no-brain inputs. The same "
        "decoder and LM stage run at each LM tier. The score of each input gives its share of the "
        "real score above the floor; <code>lm_share</code>, P, D and Δ follow from these shares.",
    ),
    "fig2-share-by-tier.png": (
        "Fig. 2",
        "<code>lm_share</code> at each LM tier, one panel per data set, with fixed-floor "
        "95 % intervals and the 0.10 line. Primary items.",
    ),
    "fig3-prior-and-duration.png": (
        "Fig. 3",
        "Prior share P and duration share D at L0 and at L3, with 95 % intervals "
        "(floor resampled with the items). Descriptive.",
    ),
    "fig4-words-by-surprisal.png": (
        "Fig. 4",
        "Excess over chance of the LM-only word rate per surprisal quintile, at L0 and at L3.",
    ),
}

CSS = """
@page { size: A4; margin: 18mm 17mm 18mm 17mm; }
html { font-family: "Cambria", "Georgia", "Times New Roman", serif; font-size: 10.5pt; line-height: 1.38; color: #111; }
body { margin: 0; }
h1 { font-size: 17pt; line-height: 1.2; margin: 0 0 6pt 0; }
h2 { font-size: 13pt; margin: 14pt 0 4pt 0; break-after: avoid; }
h3 { font-size: 11pt; margin: 10pt 0 3pt 0; break-after: avoid; }
p { margin: 0 0 6pt 0; text-align: justify; hyphens: auto; }
.byline { margin: 0 0 2pt 0; font-size: 11pt; }
.meta { font-size: 9.5pt; color: #333; margin-bottom: 10pt; }
table { border-collapse: collapse; margin: 4pt 0 10pt 0; font-size: 8.4pt; line-height: 1.25; width: 100%; break-inside: avoid; }
th, td { border-top: 0.5pt solid #999; border-bottom: 0.5pt solid #999; padding: 2pt 4pt; vertical-align: top; text-align: left; }
th { background: #f0f0f0; }
td[style*="right"], th[style*="right"] { text-align: right; }
code { font-family: "Consolas", monospace; font-size: 0.92em; }
ul { margin: 0 0 6pt 0; padding-left: 16pt; }
li { margin-bottom: 3pt; }
figure { margin: 6pt 0 12pt 0; break-inside: avoid; }
figure img { width: 100%; display: block; }
figcaption { font-size: 9pt; margin-top: 3pt; }
a { color: #1a4f8b; text-decoration: none; word-break: break-all; }
.tbl { break-inside: avoid; }
.refs li { font-size: 9pt; text-align: left; }
.supp { break-before: page; }
"""


def gh_url(rel_target: str, commit: str) -> str:
    """Repository-relative link (relative to papers/preprint1) -> GitHub URL."""
    target = (PAPER / rel_target).resolve()
    rel = target.relative_to(REPO).as_posix()
    kind = "tree" if rel.endswith("/") or target.is_dir() else "blob"
    return f"{GITHUB}/{kind}/{commit}/{rel}"


def clean(md: str, commit: str) -> tuple[str, list[str]]:
    out: list[str] = []
    notes: list[str] = []
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("> **Internal draft"):
            notes.append("removed an internal banner")
            continue
        if s == "*Draft. To be reviewed before release.*":
            notes.append("removed Discussion draft marker")
            continue
        if re.fullmatch(r"\[Table \d+:.*\]", s):
            notes.append(f"removed placeholder: {s[:40]}...")
            continue
        if s.startswith("*Draft v0, "):
            line = line.replace("Draft v0, 2026-12-17. ", "", 1)
            notes.append("removed 'Draft v0' from the version line")
        line = re.sub(r"\s*\[CHECK:[^\]]*\]", "", line)
        line = line.replace("**Practical advice (draft).**", "**Practical advice.**")
        line = line.replace(
            "are open (Apache-2.0) in the Fidetype repository.",
            f"are open (Apache-2.0) in the Fidetype repository ({GITHUB}).",
        )
        # Figure and table file links: "Fig. 3 ([fig3-...png](figures/...))" -> "Fig. 3" (+ figure block)
        figs = re.findall(r"\(\[[^\]]+\]\(figures/([^)]+\.png)\)\)", line)
        line = re.sub(r" ?\(\[[^\]]+\]\(figures/[^)]+\)\)", "", line)
        # Other relative links -> GitHub at a fixed commit
        def repl(m: re.Match) -> str:
            text, target = m.group(1), m.group(2)
            if re.match(r"https?://", target):
                return m.group(0)
            return f"[{text}]({gh_url(target, commit)})"
        line = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl, line)
        out.append(line)
        for f in figs:
            label, cap = FIGURES[f]
            src = (PAPER / "figures" / f).resolve().as_uri()
            out.append("")
            out.append(
                f'<figure><img src="{src}" alt="{label}"><figcaption><b>{label}.</b> {cap}</figcaption></figure>'
            )
            out.append("")
    return "\n".join(out) + "\n", notes


def to_html(md: str) -> str:
    mdi = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table")
    body = mdi.render(md)
    # Byline after the title
    byline = (
        f'<p class="byline">{html.escape(AUTHOR)}</p>'
        f'<p class="meta">{html.escape(AFFILIATION)}. Code and audit results: '
        f'<a href="{GITHUB}">{GITHUB}</a></p>'
    )
    body = re.sub(r"(</h1>)", r"\1" + byline, body, count=1)
    # Keep each table caption on the same page as its table
    body = re.sub(
        r"(<p><strong>Table [^<]+</strong>.*?</p>\s*<table>.*?</table>)",
        r'<div class="tbl">\1</div>',
        body,
        flags=re.S,
    )
    # Reference list styling
    body = body.replace("<h2>References</h2>\n<ul>", '<h2>References</h2>\n<ul class="refs">')
    title = re.search(r"<h1>(.*?)</h1>", body).group(1)
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{title}</title><style>{CSS}</style></head><body>{body}</body></html>"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", help="commit for GitHub links (default: HEAD)")
    ap.add_argument("--out", default=str(HERE / "preprint1-biorxiv.pdf"))
    args = ap.parse_args()
    commit = args.commit or subprocess.check_output(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True
    ).strip()
    md, notes = clean((PAPER / "manuscript.md").read_text(encoding="utf-8"), commit)
    supp = PAPER / "supplement.md"
    if supp.is_file():
        smd, snotes = clean(supp.read_text(encoding="utf-8"), commit)
        md += '\n<div class="supp"></div>\n\n' + smd
        notes += [f"supplement: {n}" for n in snotes]
    page = to_html(md)
    edge = next((p for p in EDGE_CANDIDATES if p.exists()), None)
    if edge is None:
        print("Microsoft Edge not found", file=sys.stderr)
        return 1
    out = Path(args.out).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "preprint1.html"
        src.write_text(page, encoding="utf-8")
        subprocess.run(
            [
                str(edge), "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
                "--no-pdf-header-footer", f"--user-data-dir={Path(tmp) / 'edge'}",
                f"--print-to-pdf={out}", src.as_uri(),
            ],
            check=True, capture_output=True, timeout=180,
        )
    for n in notes:
        print("build:", n)
    print("links pinned to commit", commit)
    print("wrote", out, out.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
