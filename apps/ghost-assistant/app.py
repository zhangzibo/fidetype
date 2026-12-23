"""Make a standalone practice desk from generated slips and replay events."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import random

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.assistant import BATCH, plan

TEMPLATE = Path(__file__).with_name("desk.html")
TOKEN = "__DESK_DATA__"
PRODUCTS = (
    "Canvas bag", "Desk lamp", "Pocket notebook", "Travel mug", "Plant pot",
    "Pen tray", "Paper clips", "Tea towel", "Glass jar", "Wooden spoon",
    "Cotton napkin", "Soap dish", "Cable tie", "Wall hook", "Photo frame",
    "Binder clips", "Felt coaster", "Pencil case", "Lunch box", "Water bottle",
)


def event(i, state, p):
    return StateEvent(state, p, False, "example", ("synthetic",), float(i), i + .7,
                      i + .8, "practice", "1",
                      {"quality": "good", "marker": "review_item", "item": str(i)})


def practice_batch(rng: random.Random):
    # Generate a noisy cue and a separate outcome from the same hidden difficulty.
    # No item details or answer keys enter plan(). This is a UI exercise only.
    difficulty = rng.sample(range(BATCH), BATCH)
    windows = []
    for i, level in enumerate(difficulty):
        windows.append([event(i, "error", (level + rng.random() * 10) / 30)])
    picks = plan(windows, adaptive=True)
    windows[picks[1].index].append(event(picks[1].index, "attention", .2))
    cue = picks[0].index
    windows[cue].append(event(cue, "mattered", .85))
    orders = []
    for item, level in zip(rng.sample(PRODUCTS, BATCH), difficulty, strict=True):
        wanted = rng.randint(2, 12)
        offset = rng.choice((-1, 1)) if level + rng.random() * 15 >= 21 else 0
        orders.append(dict(item=item, requested=wanted, packed=wanted + offset))
    return dict(orders=orders,
                adaptive=[asdict(s) for s in plan(windows, adaptive=True)],
                fixed=[asdict(s) for s in plan(windows, adaptive=False)])


def render(template: str, seed: int) -> str:
    if template.count(TOKEN) != 1:
        raise ValueError("expected one desk data block")
    rng = random.Random(seed)
    data = {"batches": [practice_batch(rng) for _ in range(3)]}
    payload = json.dumps(data, allow_nan=False, ensure_ascii=True).replace("<", "\\u003c")
    return template.replace(TOKEN, payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new local .html file")
    parser.add_argument("--seed", type=int, default=25, help="practice variation")
    args = parser.parse_args(argv)
    if args.output.suffix.lower() != ".html":
        parser.error("choose a new .html file")
    page = render(TEMPLATE.read_text(encoding="utf-8"), args.seed)
    try:
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(page)
    except FileExistsError:
        parser.error("file already exists, choose a new path")
    print("Review desk ready. Open the HTML file locally. All examples are synthetic.")


if __name__ == "__main__":
    main()
