r"""Bring the ``rerun.dataset`` block of every committed score card in line with the hub registry.

The rerun recipe of a card names the registry entry of its dataset (``id``, ``version``, ``revision``). A card
whose dataset was not yet in the registry has ``dataset: null`` and a ``dataset_note``. When the registry gets a
new entry, or a metadata revision (for example a new checksum), this tool writes the current block into the
recipe, removes the note and adds a dated line to ``rerun.amended``. It changes nothing else: the tool checks
every other key of the card, and every other key of the recipe, before it writes.

    python -I tools/benchmark/refresh_recipe_datasets.py            # dry run
    python -I tools/benchmark/refresh_recipe_datasets.py --write    # update the cards
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from fidetype.benchmark.hub import load_registry  # noqa: E402
from fidetype.benchmark.hub.recipe import card_json, check_recipe, dataset_for_track  # noqa: E402

DATE = "2026-11-30"


def amend_line() -> str:
    return f"{DATE}: dataset block from the hub registry {load_registry()['registry_version']}"


#: Notes for metadata revisions that change no byte of the dataset (added to ``rerun.amended``; 2026-12-01).
REVISION_NOTES = {
    ("brain-to-text-25", 2): (
        "2026-12-01: registry revision 1 -> 2 is a metadata change only: it adds the SHA-256 of "
        "t15_copyTask_neuralData.zip. The dataset bytes are unchanged"),
    ("spanishbcbl", 2): (
        "2026-12-01: registry revision 1 -> 2 is a metadata change only: it adds a per-file manifest of the same "
        "pinned snapshot. The dataset bytes are unchanged. The file set is now described as 315 files (231 FIF "
        "recordings + 84 .mat behavioural logs); earlier registry text said \"316 MEG files\" (the download count "
        "of 316 also held the dataset README)"),
}


def revision_note(card: dict) -> dict:
    """Add the note of a bytes-unchanged registry revision to ``rerun.amended`` (idempotent)."""
    r = card.get("rerun")
    ds = r.get("dataset") if isinstance(r, dict) else None
    if not isinstance(ds, dict):
        return card
    note = REVISION_NOTES.get((ds.get("id"), ds.get("revision")))
    if not note or note in str(r.get("amended") or ""):
        return card
    amended = f"{r['amended']}; {note}" if r.get("amended") else note
    return {**card, "rerun": {**r, "amended": amended}}


def refresh(card: dict) -> dict:
    card = revision_note(card)
    r = card.get("rerun")
    if not isinstance(r, dict) or "dataset" not in r:
        return card
    track = (r.get("track") or {}).get("track") or card.get("track")
    d = dataset_for_track(str(track))
    if d is None:
        return card
    block = {"id": d["id"], "version": d["version"], "revision": d["revision"]}
    if r.get("dataset") == block and "dataset_note" not in r:
        return card  # (may already carry a new revision note)
    new_r = {}
    for k, v in r.items():
        if k == "dataset_note":
            continue
        new_r[k] = block if k == "dataset" else v
    line = amend_line()
    new_r["amended"] = f"{r['amended']}; {line}" if r.get("amended") else line
    return {**card, "rerun": new_r}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    n = 0
    for f in sorted((REPO / "benchmark" / "results").glob("*/*.json")):
        text = f.read_text(encoding="utf-8")
        card = json.loads(text)
        new = refresh(card)
        if new is card:
            continue
        if card_json(card) != text:
            raise SystemExit(f"{f.name}: the card is not in the scorer's JSON form")
        out = card_json(new)
        diff = [k for k in set(card) | set(new) if card.get(k) != new.get(k)]
        rdiff = [k for k in set(card["rerun"]) | set(new["rerun"])
                 if card["rerun"].get(k) != new["rerun"].get(k) and k not in ("dataset", "dataset_note", "amended")]
        if diff != ["rerun"] or rdiff:
            raise SystemExit(f"{f.name}: other keys would change ({diff}, {rdiff})")
        if check_recipe(new["rerun"]):
            raise SystemExit(f"{f.name}: the new recipe is not valid: {check_recipe(new['rerun'])}")
        n += 1
        print(f"{'WRITE' if a.write else 'would'} {f.parent.name}/{f.name}: dataset {new['rerun']['dataset']}")
        if a.write:
            f.write_text(out, encoding="utf-8", newline="\n")
    print(f"{n} cards {'changed' if a.write else 'would change'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
