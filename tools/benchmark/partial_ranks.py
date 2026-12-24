"""Dormant, future-only ranking adapter. No board, evidence or file discovery."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from copy import deepcopy
from hashlib import sha256
import json
import math
import re
from typing import Any

from fidetype.benchmark import leaderboard, scorecard

if __package__:
    from . import compare_coverage as coverage
    from .preview_rules import overlap
else:
    import compare_coverage as coverage
    from preview_rules import overlap

Card = dict[str, Any]
Rows = dict[str, list[Card]]


def _digest(value: Any) -> bytes:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).digest()


def _binding(card: Card) -> bytes:
    # load_results adds the filename after scoring. Bind all actual card fields.
    return _digest({k: v for k, v in card.items() if k != "_file"})


class ScorerIndex:
    """Private in-memory side input. Populate only inside the trusted scoring boundary."""

    def __init__(self) -> None:
        self._records: dict[bytes, tuple[bool, str, bytes, bytes]] = {}

    def record(self, card: Card, *, universe: Sequence[str], scored: Sequence[str],
               rules: str, eligible: bool) -> None:
        """Capture the scorer's complete truth_keys and final ids before discarding them."""
        coverage.require(isinstance(rules, str) and rules.strip() and type(eligible) is bool)
        match = coverage.compare(card, card)
        coverage.require(match["status"] in ("partial_unknown", "full_full"))
        if card["coverage"]["partial"]:
            reason = card["coverage"].get("subset")
            coverage.require(isinstance(reason, str) and reason.strip())
        prompts = card["track"] == "emg2qwerty"
        pattern = re.compile(r"[0-9a-f]{16}" + (r"#(?:0|[1-9][0-9]*)" if prompts else ""))
        for keys, count in ((universe, match["total"]), (scored, match["left_covered"])):
            coverage.require(isinstance(keys, (list, tuple)) and len(keys) == count
                             and all(isinstance(k, str) and pattern.fullmatch(k) for k in keys)
                             and len(set(keys)) == count)
        coverage.require(set(scored) <= set(universe))
        check = card["check"]
        coverage.require(check["n_parent_covered"] == len(coverage.parent_keys(scored))
                         and len(coverage.parent_keys(universe)) <= check["n_parent_units"])
        key = _binding(card)
        coverage.require(key not in self._records)
        # Two private set commitments, including prompt indices. No raw keys persist.
        self._records[key] = eligible, rules, _digest(sorted(universe)), _digest(sorted(scored))

    def _group(self, card: Card) -> tuple[Any, ...] | None:
        proof = self._records.get(_binding(card))
        if proof is None or not proof[0]:
            return None
        info = card["track_info"]
        # Independently compare visible scoring settings as well as the scorer's rule revision.
        scorer = card["rerun"]["scorer"]
        settings = _digest([card["user_model"], card["timing"], card.get("language", "en"),
                            card.get("rates_source"), info["rate_source"], card["ci"],
                            card["check"]["n_parent_units"], scorer["metrics"], scorer.get("B"), scorer.get("seed"),
                            card.get("safe_wpm_headline"), (card.get("safe_wpm_v02") or {}).get("definition")])
        return (card["track"], info["split_digest"], coverage.target(card),
                card["coverage"]["partial"], settings, *proof[1:])


def _eligible(card: Card) -> bool:
    controls = card["controls"]
    score = card["metrics"]["ewpm"]["value"]
    target = card.get("target")
    if target is not None and target != scorecard.target_block(target["name"]):
        return False
    return (card["status"] == "scored" and controls["passed"] is True
            and all(controls[k]["status"] == "pass" for k in ("shuffled", "zeros", "null_commit"))
            and card.get("conformance", {}).get("passed", True) is True
            and type(score) in (float, int) and math.isfinite(score)
            and overlap(card)[0] in ("clear", "declared_none"))


def _identity(row: Card) -> tuple[str, str | None, str] | None:
    # The scorer can preserve non-string JSON IDs. Never hash or stringify them.
    entry_id = row["entry_id"]
    if not isinstance(entry_id, str) or not entry_id.strip():
        return None
    return row["track"], row["target"], entry_id


def build_rows(prior: Mapping[str, list[Card]], future: Sequence[Card], index: ScorerIndex) -> Rows:
    """Private board integration. Prior is a frozen build_rows snapshot, future holds reviewed cards."""
    rows = {track: deepcopy(items) for track, items in prior.items()}
    previous = set()
    for track, items in rows.items():
        for row in items:
            coverage.require(row["track"] == track and "rank_period" not in row)
            row.update(rank_period="prior", rank_group=None)
            if (identity := _identity(row)) is not None:
                previous.add(identity)

    additions = [leaderboard.row(card) for card in future]
    identities = [_identity(r) for r in additions]
    counts = Counter(key for key in identities if key is not None)
    groups: dict[tuple[Any, ...], list[Card]] = {}
    for row, identity, card in zip(additions, identities, future, strict=True):
        row.update(rank_period="future", ranking="partial" if row["coverage_partial"] else "full",
                   rank=None, rank_group=None, rank_reason="unverified")
        rows.setdefault(row["track"], []).append(row)
        if identity is None or identity in previous or counts[identity] != 1:
            row["rank_reason"] = "ambiguous_entry"
            continue
        try:
            group = index._group(card)
            if group is None:
                continue
            if not _eligible(card):
                row["rank_reason"] = "ineligible"
                continue
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
        row["rank_reason"] = "no_peer"
        groups.setdefault(group, []).append(row)

    number = 0
    for peers in groups.values():
        if len(peers) < 2:
            continue
        number += 1
        previous_score = None
        rank = 0
        for place, row in enumerate(sorted(peers, key=lambda r: -r["ewpm"]), 1):
            if row["ewpm"] != previous_score:
                rank, previous_score = place, row["ewpm"]
            row.update(rank=rank, rank_group=number, rank_reason="matched")
    return rows


def tables(rows: Sequence[Card]) -> list[list[Card]]:
    """Split one track into display tables. Prior and unranked rows retain input order."""
    groups: dict[tuple[Any, ...], list[Card]] = {}
    for row in rows:
        key = (row["track"], row["rank_period"], row["target"], row["ranking"], row["rank_group"])
        groups.setdefault(key, []).append(row)
    for group in groups.values():
        if group[0]["rank_group"] is not None:
            group.sort(key=lambda r: r["rank"])
    return list(groups.values())


def public_ranks(rows: Rows) -> list[Card]:
    """Aggregate preview in input order within track. Never export the private board or index."""
    fields = ("track", "target", "rank_period", "ranking", "rank_group", "rank", "rank_reason",
              "n_covered", "n_scored_units", "ewpm")
    result = []
    for track, items in rows.items():
        for i, r in enumerate(items, 1):
            coverage.require(track in leaderboard.TRACKS or track in leaderboard.TR2.TRACKS)
            coverage.require(r["track"] == track and r["target"] in (None, *coverage.TARGETS))
            coverage.require(all(r[k] is None or type(r[k]) is int for k in ("n_scored_units", "n_covered", "rank")))
            result.append(dict(position=i, **{k: r.get(k) for k in fields}))
    return result
