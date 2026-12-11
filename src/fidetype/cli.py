"""The ``fidetype`` command line (M7-01): one entry point, one subcommand per tool.

::

    fidetype validate stream.jsonl --level trust-ready   # conformance check of stream files
    fidetype trust --config trust.json stream.jsonl      # streaming trust layer -> trust_decision JSON Lines
    fidetype intent replay --config icfg.json s.jsonl    # FEP-0003 intent trust layer -> trust_decision JSON Lines
    fidetype control replay --config ccfg.json s.jsonl   # FEP-0005 control trust layer -> trust_decision JSON Lines
    fidetype demo                                        # offline demo (synthetic streams)
    fidetype demo live                                   # browser replay demo (recorded data, P14-06)
    fidetype live --source synthetic|brainflow|lsl|file  # live decode + trust guard -> decisions, NTS (P14-04)
    fidetype ui                                          # typing page in the browser (demo, decision log, stream, live)
    fidetype aac-bridge --decisions run.decisions.jsonl  # committed text -> a local endpoint for an AAC app
    fidetype decoders list|info|path|verify|decode       # pretrained decoders: load, decode -> NTS (P14-01)
    fidetype conformance ...                             # full conformance suite (check, consumer, vectors, ...)
    fidetype lsl run|replay-to-lsl|list ...              # Lab Streaming Layer input (needs the [lsl] extra)
    fidetype lsl brainflow-bridge --board synthetic      # BrainFlow board -> LSL (needs [lsl,brainflow])
    fidetype ws run|replay-to-ws|subscribe ...           # WebSocket input and output, FEP-0004 (needs the [ws] extra)
    fidetype benchmark tracks|prepare|score|...          # open benchmark v0.1
    fidetype hub list|show|instructions|verify|check|recipe|rerun   # benchmark hub registry (P13-06)
    fidetype audit no-brain --pipeline mod:fn ...        # share of the score that the language model gives alone
    fidetype ledger verify|report ...                    # provenance ledger tools
    fidetype collector --config collector.toml           # collector v0: receivers -> processors -> exporters (FEP-0006)
    fidetype version

Each subcommand runs the same code as its ``python -m`` module, which
still works: ``python -m fidetype.conformance``,
``python -m fidetype.trust.streaming``, ``python -m fidetype.trust.intent``,
``python -m fidetype.adapters.lsl``, ``python -m fidetype.adapters.ws``,
``python -m fidetype.benchmark``, ``python -m fidetype.benchmark.hub``, ``python -m fidetype.benchmark.no_brain``, ``python -m fidetype.trust.provenance``,
``python -m fidetype.collector``, ``python -m fidetype.demo``, ``python -m fidetype.live``,
``python -m fidetype.typing_ui``, ``python -m fidetype.aac_bridge`` and ``python -m fidetype.pretrained``.
"""

from __future__ import annotations

import sys
from typing import Callable, Sequence


def _validate(argv: list[str]) -> int:
    from fidetype.conformance.__main__ import main

    return main(["check", *argv])


def _conformance(argv: list[str]) -> int:
    from fidetype.conformance.__main__ import main

    return main(argv)


def _trust(argv: list[str]) -> int:
    from fidetype.trust.streaming import main

    return main(["replay", *argv])


def _intent(argv: list[str]) -> int:
    from fidetype.trust.intent import main

    return main(argv)


def _control(argv: list[str]) -> int:
    from fidetype.trust.control import main

    return main(argv)


def _lsl(argv: list[str]) -> int:
    from fidetype.adapters.lsl import main

    return main(argv)


def _ws(argv: list[str]) -> int:
    from fidetype.adapters.ws import main

    return main(argv)


def _benchmark(argv: list[str]) -> int:
    from fidetype.benchmark.__main__ import main

    return main(argv)


def _hub(argv: list[str]) -> int:
    from fidetype.benchmark.hub.cli import main

    return main(argv)


def _audit(argv: list[str]) -> int:
    from fidetype.benchmark.no_brain import main

    return main(argv)


def _ledger(argv: list[str]) -> int:
    from fidetype.trust.provenance import main

    return main(argv)


def _collector(argv: list[str]) -> int:
    from fidetype.collector.__main__ import main

    return main(argv)


def _demo(argv: list[str]) -> int:
    from fidetype.demo.__main__ import main

    return main(argv)


def _live(argv: list[str]) -> int:
    from fidetype.live.__main__ import main

    return main(argv)


def _ui(argv: list[str]) -> int:
    from fidetype.typing_ui.__main__ import main

    return main(argv)


def _aac_bridge(argv: list[str]) -> int:
    from fidetype.aac_bridge.__main__ import main

    return main(argv, prog="fidetype aac-bridge")


def _devices(argv: list[str]) -> int:
    from fidetype.devices.__main__ import main

    return main(argv)


def _decoders(argv: list[str]) -> int:
    from fidetype.pretrained.__main__ import main

    return main(argv)


def _version(argv: list[str]) -> int:
    from fidetype import __version__
    from fidetype.streams.spec import SPEC_VERSION

    print(f"fidetype {__version__} (NeuralTextStream spec {SPEC_VERSION})")
    return 0


#: name -> (function, one-line help, same as)
COMMANDS: dict[str, tuple[Callable[[list[str]], int], str, str]] = {
    "validate": (_validate, "check stream files for NeuralTextStream conformance", "python -m fidetype.conformance check"),
    "trust": (_trust, "run the streaming trust layer on stream files; print decisions", "python -m fidetype.trust.streaming replay"),
    "replay": (_trust, "same as 'trust'", "python -m fidetype.trust.streaming replay"),
    "intent": (_intent, "FEP-0003 intent trust layer (discrete intent events)", "python -m fidetype.trust.intent"),
    "control": (_control, "FEP-0005 control trust layer (continuous control events)", "python -m fidetype.trust.control"),
    "demo": (_demo, "offline demo (synthetic streams); `demo live`: browser replay demo", "python -m fidetype.demo"),
    "live": (_live, "live decode from LSL, BrainFlow / OpenBCI or synthetic input, with the trust guard",
             "python -m fidetype.live"),
    "ui": (_ui, "the typing page in your browser: committed and partial text, guesses, abstentions; accept, "
                "correct, delete", "python -m fidetype.typing_ui"),
    "aac-bridge": (_aac_bridge, "serve committed text (only final commits) to an AAC app on a local HTTP endpoint",
                   "python -m fidetype.aac_bridge"),
    "devices": (_devices, "consumer EEG / EMG device profiles (BrainFlow and LSL paths): list, check, scan, live",
                "python -m fidetype.devices"),
    "decoders": (_decoders, "pretrained decoders: list, verify, decode a data file into NTS",
                 "python -m fidetype.pretrained"),
    "conformance": (_conformance, "the full conformance suite (check, consumer, vectors)", "python -m fidetype.conformance"),
    "lsl": (_lsl, "Lab Streaming Layer input and output (needs the [lsl] extra)", "python -m fidetype.adapters.lsl"),
    "ws": (_ws, "WebSocket input and output, FEP-0004 (needs the [ws] extra)", "python -m fidetype.adapters.ws"),
    "benchmark": (_benchmark, "open benchmark v0.1 (tracks, prepare, score, leaderboard)", "python -m fidetype.benchmark"),
    "hub": (_hub, "benchmark hub: dataset registry, download / verify steps, rerun recipes",
            "python -m fidetype.benchmark.hub"),
    "audit": (_audit, "audits of a pipeline: `audit no-brain` (how much of the score the language model gives alone)",
              "python -m fidetype.benchmark.no_brain"),
    "ledger": (_ledger, "provenance ledger tools (verify, report)", "python -m fidetype.trust.provenance"),
    "collector": (_collector, "collector v0: receivers -> processors -> exporters from one config (FEP-0006)",
                  "python -m fidetype.collector"),
    "version": (_version, "print the package and spec versions", ""),
}


def _usage() -> str:
    lines = ["usage: fidetype <command> [options]", "", "Fidetype: a trust layer for neural text entry.", "",
             "commands:"]
    for name, (_, help_, _same) in COMMANDS.items():
        lines.append(f"  {name:<12} {help_}")
    lines += ["", "Run 'fidetype <command> --help' for the options of one command."]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of the ``fidetype`` console script."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(_usage())
        return 0
    if args[0] in ("-V", "--version"):
        return _version([])
    cmd = COMMANDS.get(args[0])
    if cmd is None:
        print(f"fidetype: unknown command {args[0]!r}\n", file=sys.stderr)
        print(_usage(), file=sys.stderr)
        return 2
    try:
        rc = cmd[0](args[1:])
    except SystemExit as e:  # argparse exits on --help and on usage errors
        code = e.code
        return code if isinstance(code, int) else (0 if code is None else 1)
    return int(rc or 0)


if __name__ == "__main__":
    raise SystemExit(main())
