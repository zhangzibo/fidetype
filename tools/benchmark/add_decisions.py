r"""Add the commit / offer / withhold counts (the ``decisions`` block) to existing v0.2 score cards.

The scorer writes the ``decisions`` block on every new card (``fidetype.benchmark.scoring.decisions_block``).
Cards scored before the block existed give only ``metrics.commit_rate``. This tool reads the ``action`` of each
scored unit from the local submission folder of the card (``units.jsonl`` or ``streams/``; it reads no truth and
no text) and adds the block. It changes no existing number, and it checks the counts against the card:

- the submission has exactly ``n_trials`` units (= ``coverage.n_covered``), and
- commits / units is exactly ``metrics.commit_rate.value``.

If a check fails, the tool stops and writes nothing. A card whose submission folder is not found stays as it is,
unless ``--missing-null`` is given: then the block has null counts and a reason. The tool never estimates a count.

Submission folders hold decoded text, so they stay outside the repository. ``--derived`` is the folder that holds
them. The tool takes the folder that the card's rerun recipe names (``<derived>/...`` in the score command). A card
whose recipe names no folder: the tool looks for ``<derived>/*/submissions/<source>`` and
``<derived>/*/*/submissions/<source>``, where ``<source>`` is the card's ``sources[0]``, and stops if it finds more
than one.

    python -I tools/benchmark/add_decisions.py --derived <derived>            # dry run
    python -I tools/benchmark/add_decisions.py --derived <derived> --write    # update the cards

The tool is idempotent: a second run changes nothing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from fidetype.benchmark.hub.recipe import card_json  # noqa: E402
from fidetype.benchmark.scorecard import read_outputs  # noqa: E402
from fidetype.benchmark.scoring import DECISIONS_DEFINITION, decisions_block  # noqa: E402

SOURCE = "added after scoring from the action of each scored unit in the local submission (no truth read)"


def find_submission(derived: Path, name: str, card: dict[str, Any] | None = None) -> Path | None:
    for rel in re.findall(r"<derived>/(\S+?)(?=[\s\"]|$)", json.dumps((card or {}).get("rerun") or {})):
        if Path(rel).name == name and (derived / rel / "submission.json").is_file():
            return derived / rel
    hits = sorted({p.parent for pat in (f"*/submissions/{name}/submission.json",
                                        f"*/*/submissions/{name}/submission.json") for p in derived.glob(pat)})
    if len(hits) > 1:
        raise SystemExit(f"{name}: more than one submission folder: {[str(h) for h in hits]}")
    return hits[0] if hits else None


def with_block(card: dict[str, Any], block: dict[str, Any]) -> dict[str, Any]:
    """The card with ``decisions`` placed right after ``metrics`` (the scorer's key order)."""
    out: dict[str, Any] = {}
    for k, v in card.items():
        if k == "decisions":
            continue
        out[k] = v
        if k == "metrics":
            out["decisions"] = block
    return out


def block_for(name: str, card: dict[str, Any], derived: Path, missing_null: bool) -> dict[str, Any] | None:
    src = (card.get("sources") or [None])[0]
    folder = find_submission(derived, src, card) if src else None
    if folder is None:
        if not missing_null:
            print(f"skip {name}: no local submission folder for source {src!r}")
            return None
        return {"definition": DECISIONS_DEFINITION, "source": None,
                "reason": "not available: the submission outputs of this card are not on the maintainer's disk",
                "n_units": None, "commit": None, "offer": None, "withhold": None,
                "commit_rate": None, "offer_rate": None, "withhold_rate": None}
    got = read_outputs(folder, "real")
    if got is None:
        raise SystemExit(f"{name}: {folder} has no outputs")
    outs, _ = got
    n = card["n_trials"]
    cov = card.get("coverage") or {}
    if len(outs) != n or cov.get("n_covered", n) != n:
        raise SystemExit(f"{name}: {len(outs)} submission units, but the card scored {n} "
                         f"(coverage {cov.get('n_covered')})")
    b = decisions_block([o.action for o in outs.values()], source=SOURCE)
    cr = card["metrics"]["commit_rate"]["value"]
    if b["commit_rate"] != cr:
        raise SystemExit(f"{name}: commits / units = {b['commit_rate']!r}, card commit_rate = {cr!r}")
    return b


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(REPO / "benchmark/results/v0.2"))
    ap.add_argument("--derived", required=True, help="folder that holds the local submission folders")
    ap.add_argument("--missing-null", action="store_true", help="write a null block when no submission is found")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    derived = Path(a.derived)
    n_changed = 0
    for f in sorted(Path(a.results).glob("*.json")):
        text = f.read_text(encoding="utf-8")
        card = json.loads(text)
        if card_json(card) != text:
            raise SystemExit(f"{f.name}: the card is not in the scorer's JSON form")
        if (card.get("decisions") or {}).get("n_units") is not None:
            continue  # already has the counts
        b = block_for(f.name, card, derived, a.missing_null)
        if b is None:
            continue
        new = card_json(with_block(card, b))
        if new == text:
            continue
        before, after = json.loads(text), json.loads(new)
        if {k: v for k, v in after.items() if k != "decisions"} != before:
            raise SystemExit(f"{f.name}: a field other than 'decisions' would change")
        n_changed += 1
        print(f"{'WRITE' if a.write else 'would'} {f.name}: commit {b['commit']}, offer {b['offer']}, "
              f"withhold {b['withhold']} of {b['n_units']}")
        if a.write:
            f.write_text(new, encoding="utf-8", newline="\n")
    print(f"{n_changed} cards {'changed' if a.write else 'would change'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
