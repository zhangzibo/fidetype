"""Watch a simulated typing session with a held guess and a correction.

Run with ``python -m fidetype.demo.typing``. The inputs are generated here.
Only the in-memory session receives text. No keyboard events or feedback logs.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator, Sequence
from time import sleep

import numpy as np
from numpy.typing import NDArray

from fidetype.fast_ctc import CTCScorer
from fidetype.streams.vocab import BLANK_ID, VOCAB
from fidetype.typing_decoder import TypingDecoder
from fidetype.typing_ui.session import TypingSession

# An illustrative rule for these generated examples only.
_COMMIT_SHARE = 0.90


def _chunks(text: str, alternate_initial: str | None) -> Iterator[NDArray[np.float64]]:
    """Emit one character and a separating CTC blank per push, including between repeats."""
    for i, char in enumerate(text):
        probs = np.full((2, len(VOCAB)), 0.0005, dtype=np.float64)
        symbol = VOCAB.index(char)
        if i == 0 and alternate_initial is not None:
            probs[0, VOCAB.index(alternate_initial)] = 0.46
        probs[0, symbol] += 1.0 - probs[0].sum()
        probs[1, BLANK_ID] += 1.0 - probs[1].sum()
        yield np.log(probs)


def _simulate(scorer: CTCScorer, *, no_wait: bool) -> TypingSession:
    session = TypingSession()
    print(f"Simulated live typing   |   Backend  {scorer.backend}")
    print("Generated input only. The demo sends no keystrokes.")
    print("Confidence cue   Shares are uncalibrated and relative to the candidate set.")
    print(f"Demo rule        Commit at {_COMMIT_SHARE:.0%} share or higher. Otherwise hold.")

    # Only the simulated user knows the correction. The decoder gets frames alone.
    for text, alternate, correction in (("meet at", None, None), ("moon", "n", "noon")):
        decoder = TypingDecoder(scorer=scorer)
        print("\nPreview   ", end="", flush=True)
        previous = ""
        for chunk in _chunks(text, alternate):
            decoder.push(chunk)
            preview = decoder.preview().strip()
            if preview and preview != previous:
                session.set_candidates([preview])
                print((" -> " if previous else "") + preview, end="", flush=True)
                previous = preview
            if not no_wait:
                sleep(0.22)
        print()
        ranked = decoder.finish()
        top = ranked[0]
        commit = top.share >= _COMMIT_SHARE
        shown = ranked[:1] if commit else ranked[:2]
        entry = session.add_decision({
            "is_final": True,
            "action": "COMMIT" if commit else "OFFER",
            "shown": [candidate.text for candidate in shown],
        })
        if entry is None:
            raise RuntimeError("The simulated decision did not reach the typing session.")
        choices = "  |  ".join(f"{item.text}  {item.share:.1%}" for item in shown)
        print(f"{'Commit' if commit else 'Hold':<10}{choices}")
        print(f"Text      {session.text()}", flush=True)
        if entry.needs_user and correction is not None:
            if not no_wait:
                sleep(0.9)
            corrected = session.act("correct", entry.id, text=correction)
            print(f"Simulated correction   {top.text} -> {corrected.text}")

    print(f"\nFinal text   {session.text()}")
    return session


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Simulate live typing and a correction in memory.")
    parser.add_argument("--no-wait", action="store_true", help="show all previews without pauses")
    parser.add_argument("--native", action="store_true", help="compile the temporary native CPU scorer")
    parser.add_argument("--compiler", metavar="PATH", help="C compiler to use with --native")
    args = parser.parse_args(argv)
    if args.compiler is not None and not args.native:
        parser.error("--compiler requires --native")
    try:
        scorer = CTCScorer.compile(compiler=args.compiler) if args.native else CTCScorer()
    except (OSError, RuntimeError, ValueError):
        parser.error("Could not start the scorer. Check the compiler or omit --native for NumPy.")
    with scorer:
        _simulate(scorer, no_wait=args.no_wait)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
