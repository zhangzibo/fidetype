r"""Add the commit / offer / withhold counts (the ``decisions`` block) to existing v0.2 score cards.

The scorer writes the ``decisions`` block on every new card (``fidetype.benchmark.scoring.decisions_block``).
Cards scored before the block existed give only ``metrics.commit_rate``. This tool reads the local submission
folder of the card (``units.jsonl`` or ``streams/``). It reads no truth. The submission rows hold n-best text, and
the tool reads them into memory as the scorer does, but it writes only counts. The block it writes is the block that
the scorer gives for the same submission (``source`` "scorer"), so a rescore shows no difference in it. The tool
adds one dated note that records the backfill. It changes no existing number.

Before it writes, it checks the submission against the card (no truth needed):

- ``submission.json``: ``decoder.name``, ``policy.name`` and the entry id are those of the card;
- ``check.n_rows`` and ``check.n_parent_covered`` of the card equal a new submission check;
- the submission has exactly ``n_trials`` units (= ``coverage.n_covered``);
- commits / units is exactly ``metrics.commit_rate.value``;
- ``latency`` recomputes from the rows' ``latency_s`` (if the card has a latency block);
- ``controls.null_commit.commit_rate_zeros`` recomputes from ``controls/zeros`` (if the card gives it).

If a check fails, the tool stops and writes nothing. The tool never estimates a count.

Submission folders hold decoded text, so they stay outside the repository. ``--derived`` is the folder that holds
them. If the card's rerun recipe names the folder (``<derived>/.../<source>``, ``<source>`` = the card's
``sources[0]``), the tool uses that folder, and stops if it is not there. Else it looks for
``<derived>/*/submissions/<source>`` and ``<derived>/*/*/submissions/<source>``, and stops if it finds more than
one. A card with no folder found stays as it is, unless ``--missing-null`` is given: then the block has null counts
and a reason.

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

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from fidetype.benchmark import scorecard as SC  # noqa: E402
from fidetype.benchmark.hub.recipe import card_json  # noqa: E402
from fidetype.benchmark.scoring import DECISIONS_DEFINITION, decisions_block, to_jsonable  # noqa: E402

DATE = "2026-12-03"
NOTE = (f"{DATE}: added the decisions block (commit, offer and withhold counts) after scoring. The counts come "
        "from the action of each scored unit in the same submission, so they equal what the scorer writes. "
        "No other number changed.")
_PATH = re.compile(r"<derived>/([^\s\"]+)")


def find_submission(derived: Path, name: str, card: dict[str, Any] | None = None) -> Path | None:
    """The submission folder of a card: the one its recipe names (it must exist), else the only glob match."""
    named = [rel for rel in _PATH.findall(json.dumps((card or {}).get("rerun") or {})) if Path(rel).name == name]
    if named:
        for rel in named:
            if (derived / rel / "submission.json").is_file():
                return derived / rel
        raise SystemExit(f"{name}: the rerun recipe names {named}, but no such submission folder is under {derived}")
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


def _stop(name: str, what: str, card_value: Any, got: Any) -> None:
    raise SystemExit(f"{name}: {what} is {card_value!r} in the card but {got!r} from the submission")


def check_against_card(name: str, card: dict[str, Any], folder: Path) -> list[str]:
    """Cheap checks (no truth) that ``folder`` is the submission of ``card``. Returns its unit actions."""
    track = card["track"]
    man = SC.load_manifest(folder)
    dec, pol = man.base.decoder.get("name"), man.base.policy.get("name")
    if dec != card["decoder"].get("name"):
        _stop(name, "decoder.name", card["decoder"].get("name"), dec)
    if pol != card["policy"].get("name"):
        _stop(name, "policy.name", card["policy"].get("name"), pol)
    eid = man.raw.get("entry_id") or f"{track}/{dec}/{pol}"
    if eid != card.get("entry_id"):
        _stop(name, "entry_id", card.get("entry_id"), eid)
    rep = SC.check_submission(track, folder)
    for k in ("n_rows", "n_parent_covered"):
        if k in (card.get("check") or {}) and card["check"][k] != rep.get(k):
            _stop(name, f"check.{k}", card["check"][k], rep.get(k))
    got = SC.read_outputs(folder, "real")
    if got is None:
        raise SystemExit(f"{name}: {folder} has no outputs")
    outs, info = got
    n = card["n_trials"]
    cov = card.get("coverage") or {}
    if len(outs) != n or cov.get("n_covered", n) != n:
        raise SystemExit(f"{name}: {len(outs)} submission units, but the card scored {n} "
                         f"(coverage {cov.get('n_covered')})")
    if card.get("latency") is not None:
        lat = to_jsonable(SC._latency(info.get("latency_s", [])))
        if lat != card["latency"]:
            _stop(name, "latency", card["latency"], lat)
    z0 = ((card.get("controls") or {}).get("null_commit") or {}).get("commit_rate_zeros")
    if z0 is not None:
        z = SC.read_outputs(folder, "zeros")
        have = [z[0][k] for k in outs if k in z[0]] if z else []
        rate = float(np.mean([o.action == "commit" for o in have])) if have else None
        if rate != z0:
            _stop(name, "controls.null_commit.commit_rate_zeros", z0, rate)
    return [o.action for o in outs.values()]


def null_block() -> dict[str, Any]:
    return {"definition": DECISIONS_DEFINITION, "source": None,
            "reason": "not available: the submission outputs of this card are not on the maintainer's disk",
            "n_units": None, "commit": None, "offer": None, "withhold": None,
            "commit_rate": None, "offer_rate": None, "withhold_rate": None}


def updated(name: str, card: dict[str, Any], derived: Path, missing_null: bool) -> dict[str, Any] | None:
    """The card with the block (and the note), or None to leave it as it is."""
    src = (card.get("sources") or [None])[0]
    folder = find_submission(derived, src, card) if src else None
    if folder is None:
        if card.get("decisions") is not None:
            return None  # keep the block it has
        if not missing_null:
            print(f"skip {name}: no local submission folder for source {src!r}")
            return None
        return with_block(card, null_block())
    b = decisions_block(check_against_card(name, card, folder))
    cr = card["metrics"]["commit_rate"]["value"]
    if b["commit_rate"] != cr:
        raise SystemExit(f"{name}: commits / units = {b['commit_rate']!r}, card commit_rate = {cr!r}")
    new = with_block(card, b)
    if NOTE not in new.get("notes", []):
        new["notes"] = [*new.get("notes", []), NOTE]
    return new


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
        upd = updated(f.name, card, derived, a.missing_null)
        if upd is None:
            continue
        new = card_json(upd)
        if new == text:
            continue
        before, after = json.loads(text), json.loads(new)
        keep = ("decisions", "notes")
        if {k: v for k, v in after.items() if k not in keep} != {k: v for k, v in before.items() if k not in keep}:
            raise SystemExit(f"{f.name}: a field other than 'decisions' and 'notes' would change")
        if after.get("notes", [])[: len(before.get("notes", []))] != before.get("notes", []):
            raise SystemExit(f"{f.name}: the tool may only append a note")
        b = after["decisions"]
        n_changed += 1
        print(f"{'WRITE' if a.write else 'would'} {f.name}: commit {b['commit']}, offer {b['offer']}, "
              f"withhold {b['withhold']} of {b['n_units']}")
        if a.write:
            f.write_text(new, encoding="utf-8", newline="\n")
    print(f"{n_changed} cards {'changed' if a.write else 'would change'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
