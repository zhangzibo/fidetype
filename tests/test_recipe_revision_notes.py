"""Cards whose dataset moved to a bytes-unchanged registry revision say so in rerun.amended (2026-12-01)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _tool():
    spec = importlib.util.spec_from_file_location("refresh_recipe_datasets",
                                                  REPO / "tools/benchmark/refresh_recipe_datasets.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _cards():
    for f in sorted((REPO / "benchmark" / "results").glob("*/*.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        ds = (c.get("rerun") or {}).get("dataset")
        if isinstance(ds, dict) and ds.get("id") in ("brain-to-text-25", "spanishbcbl"):
            yield f, c, ds


def test_revision_2_cards_say_the_bytes_are_unchanged():
    n = 0
    for f, c, ds in _cards():
        if ds["revision"] != 2:
            continue  # an older card outside the refresh (keeps revision 1)
        amended = c["rerun"]["amended"]
        assert "metadata change only" in amended and "bytes are unchanged" in amended, f.name
        if ds["id"] == "spanishbcbl":
            assert "315 files (231 FIF" in amended and "316 MEG files" in amended, f.name
        n += 1
    assert n >= 20


def test_refresh_is_idempotent():
    from fidetype.benchmark.hub.recipe import card_json

    t = _tool()
    for f, c, _ in _cards():
        assert card_json(t.refresh(c)) == f.read_text(encoding="utf-8"), f.name
