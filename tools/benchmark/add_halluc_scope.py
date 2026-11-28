r"""Add the pool scope line to the hallucination-benchmark score cards (2026-11-28).

Basis: the pooled-guard check (commit ``74a21f8``, ``experiments/2026-11-25-pooled-guard-check/results.md``) and
``tools/benchmark/add_pool_scope.py``, which added the same line to the leaderboard cards. This tool changes no
number on any card. It adds one top-level key, ``scope``, to every ``*.card.json`` in
``benchmark/results/halluc-*`` whose guard has a pooled bound (``rerun.policy.guarantee`` is ``ltt`` or ``crc``).

The held-out trials of a hallucination split come from many sessions or days of one participant (T12: the test
sessions; T15: the val_eval part of every session day). The guard's bound covers that pool, not each session or
day (docs/trust-guarantee.md section 4). ``scope`` is a publisher field like ``rerun``: the scorer does not write
it, and ``rescore --check`` leaves it out of the comparison.

A card without a pooled bound gets no ``scope`` key; the tool prints the reason. The tool is idempotent: a second
run changes nothing. Cards are written in the scorer's JSON form.

    python -I tools/benchmark/add_halluc_scope.py            # dry run: print what would change
    python -I tools/benchmark/add_halluc_scope.py --write    # update the cards
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from fidetype.benchmark.hub.recipe import card_json  # noqa: E402

SECTION4 = "https://github.com/zhangzibo/fidetype/blob/main/docs/trust-guarantee.md#4-what-is-not-guaranteed"
SCOPE_MARK = "the bound covers the pool"
POOLED = ("ltt", "crc")

#: Data track of the hallucination split -> (plural, singular, "of one participant") of the pooled groups.
#: The same words as tools/benchmark/add_pool_scope.py uses for the leaderboard cards of these tracks.
POOL = {
    "b2t24-t12": ("sessions", "session", " of one participant"),
    "b2t25-t15": ("days", "day", " of one participant"),
}


def data_track(card: dict) -> str:
    return str(((card.get("rerun") or {}).get("track") or {}).get("data_track") or "")


def scope_line(card: dict) -> str:
    """The scope line of one card (KeyError if its data track is not in POOL)."""
    plural, single, of = POOL[data_track(card)]
    method = str(((card.get("rerun") or {}).get("policy") or {}).get("guarantee")).upper()
    return (f"held-out trials of split {card['dataset']} pooled over all {plural}{of}; {SCOPE_MARK} (the {method} "
            f"bound of the guard covers all {plural}{of} together), not each {single}: one {single} can be worse "
            f"(trust guarantee section 4: {SECTION4})")


def no_scope_reason(card: dict) -> str | None:
    """Why a card needs no scope line, or None when it needs one."""
    g = ((card.get("rerun") or {}).get("policy") or {}).get("guarantee")
    if g not in POOLED:
        return f"no pooled bound (rerun.policy.guarantee = {g!r})"
    return None


def with_scope(card: dict) -> dict:
    """The card with ``scope`` right before ``rerun`` (at the end without ``rerun``); unchanged if already there."""
    if no_scope_reason(card) or SCOPE_MARK in str(card.get("scope", "")):
        return card
    line = scope_line(card)
    out: dict = {}
    for k, v in card.items():
        if k == "scope":
            continue
        if k == "rerun":
            out["scope"] = line
        out[k] = v
    if "scope" not in out:
        out["scope"] = line
    return out


def cards(folders: list[Path]) -> list[Path]:
    return [p for d in folders for p in sorted(d.glob("*.card.json"))]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", nargs="+", default=[str(p) for p in sorted((REPO / "benchmark/results").glob("halluc-*"))])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    n_changed = 0
    for f in cards([Path(x) for x in a.results]):
        text = f.read_text(encoding="utf-8")
        card = json.loads(text)
        if card_json(card) != text:
            raise SystemExit(f"{f.name}: the card is not in the scorer's JSON form")
        why = no_scope_reason(card)
        if why:
            print(f"skip {f.parent.name}/{f.name}: {why}")
            continue
        new_card = with_scope(card)
        new = card_json(new_card)
        if new == text:
            continue
        if {k: v for k, v in new_card.items() if k != "scope"} != card:
            raise SystemExit(f"{f.name}: a key other than scope would change (this tool must not change a number)")
        n_changed += 1
        print(f"{'WRITE' if a.write else 'would'} {f.parent.name}/{f.name}: scope")
        if a.write:
            f.write_text(new, encoding="utf-8", newline="\n")
    print(f"{n_changed} cards {'changed' if a.write else 'would change'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
