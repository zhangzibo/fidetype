"""``fidetype ui``: the typing page in your browser (local, offline).

::

    fidetype ui                                         # demo: made-up decoder output + a real prefix guard
    fidetype ui --decisions run.decisions.jsonl         # replay a decision log
    fidetype ui --decisions run.decisions.jsonl --follow  # ... and wait for new lines
    fidetype ui --collector                             # the collector's loopback /decisions exporter
    fidetype ui --stream s.nts.jsonl --guard g.guard.json # an NTS input stream through a saved guard
    fidetype ui --live --source synthetic               # the fidetype live decoder (every live option after --live)
    fidetype ui --save-feedback my.feedback.jsonl       # also save decisions + your actions (with text) to a local file
    fidetype ui --save-feedback f.jsonl --check-rate 0.05 --live --source lsl ...  # ... and now and then ask you
                                                        # to copy-type a sentence (live signal sources only)

Read docs/typing-ui.md first.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import webbrowser
from pathlib import Path
from typing import Sequence


def _err(msg: str) -> None:
    sys.stderr.write(f"[fidetype.ui] {msg}\n")
    sys.stderr.flush()


def _parser() -> argparse.ArgumentParser:
    from fidetype.adapters.ws import DEFAULT_PORT

    ap = argparse.ArgumentParser(
        prog="fidetype ui",
        description="The typing page: a local web page that shows committed text, partial (prefix) commits, "
                    "the decoder's uncommitted guesses and abstentions, and lets you accept, correct or delete. "
                    "Without a source option it runs a demo with made-up decoder output. Put 'fidetype live' "
                    "options after --live.")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--p300-demo", action="store_true",
                     help="replay bundled, text-redacted decisions derived from public P300 calibration EEG")
    src.add_argument("--decisions", metavar="FILE", help="replay a decision log (JSON Lines of trust_decision)")
    src.add_argument("--stream", metavar="FILE", help="an NTS input stream (.jsonl or .npz); needs --guard")
    src.add_argument("--collector", metavar="PORT", nargs="?", type=int, const=DEFAULT_PORT,
                     help=f"read decisions from the local collector at ws://127.0.0.1:{DEFAULT_PORT}/decisions "
                          "(supply PORT for a different collector port)")
    ap.add_argument("--guard", metavar="FILE", help="--stream: the saved trust guard (JSON)")
    ap.add_argument("--profile", metavar="PROFILE.json", help="start an account-local typing page for a saved "
                    "trust UserProfile; stream and feedback filenames are scoped to that profile")
    ap.add_argument("--follow", action="store_true", help="--decisions: wait for new lines (like tail -f)")
    ap.add_argument("--speed", type=float, default=1.0, help="replay speed: 1 = normal, 2 = twice as fast, "
                    "0 = as fast as possible (default 1)")
    ap.add_argument("--interval", type=float, default=1.5,
                    help="--decisions: seconds between two final decisions at speed 1 (default 1.5)")
    ap.add_argument("--utterances", type=int, default=12, help="demo: number of utterances (default 12)")
    ap.add_argument("--loop", action="store_true", help="demo: run until stopped")
    ap.add_argument("--seed", type=int, default=7, help="demo: random seed (default 7)")
    ap.add_argument("--host", default="127.0.0.1", help="address to bind (default 127.0.0.1, this computer only)")
    ap.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                    help="one more host name that the browser may use for the page (for example this computer's "
                         "name on your network); repeat for more names")
    ap.add_argument("--port", type=int, default=8780, help="port (default 8780; a free port if it is taken)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the page in the browser")
    ap.add_argument("--duration", type=float, help="stop the server after this many seconds (default: Ctrl+C)")
    providers = ap.add_mutually_exclusive_group()
    providers.add_argument("--offer-local", metavar="MODEL", help="local character language model for offer ranking")
    providers.add_argument("--offer-endpoint", metavar="HTTPS_URL", help="chat-completions endpoint for offer ranking")
    ap.add_argument("--offer-model", metavar="REVISION", help="hosted model revision")
    ap.add_argument("--offer-controls", metavar="JSON", help="measurements for this guard and provider revision")
    ap.add_argument("--rank-offers", action="store_true", help="enable ranking for this live typing session")
    ap.add_argument("--send-offer-text", action="store_true",
                    help="allow sending the candidate phrases from each eligible offer to the named HTTPS "
                         "endpoint and model for this session. Phrases can contain private or incorrect text. "
                         "The service sees its fixed instruction, model name and your IP. Its retention policy "
                         "applies. Turning ranking off cancels unsent requests. Sent text cannot be recalled.")
    ap.add_argument("--verbose", action="store_true", help="log each HTTP request")
    ap.add_argument("--save-feedback", metavar="FILE",
                    help="save each decision and your action on it (accept, correct, delete, undo) to FILE, with "
                         "the text, as labelled data for a later recalibration. Off by default. The file stays on "
                         "this computer; nothing is sent over the network. New records are added at the end. "
                         "The built-in demo also saves a separate stream of its synthetic scores beside FILE")
    ap.add_argument("--feedback-key-file", metavar="KEY", help="encrypt a .ftfeedback file with this local Fernet key")
    ap.add_argument("--feedback-retain-days", type=int, metavar="DAYS",
                    help="expire a decision and all revisions after this many days in a .ftfeedback file")
    ap.add_argument("--check-rate", type=float, default=0.0, metavar="P",
                    help="check items: after a decision, ask you with probability P (0 to 1) to copy-type a "
                         "sentence, so that its true text is known. Off by default (0). Use it with "
                         "--save-feedback and a live signal source (--live --source lsl or brainflow): the check "
                         "items bound how many errors you miss when you accept. A demo, a replay or a recording "
                         "cannot react to the sentence, so it is refused")
    ap.add_argument("--check-sentences", metavar="FILE",
                    help="check items: your own sentences, one per line (default: a short built-in list)")
    ap.add_argument("--check-seed", type=int, default=None, help="check items: random seed (default: new each run)")
    ap.add_argument("--check-test-override", action="store_true",
                    help="tests only: allow check items with a source that cannot react to a prompt (demo, replay, "
                         "recording). Every link is then uncertain, so the accept audit cannot use the items")
    return ap


def make_source(a: argparse.Namespace, live_argv: Sequence[str] | None) -> object:
    from fidetype.typing_ui import sources as S

    if live_argv is not None:
        return S.LiveSource(live_argv, log=_err)
    if a.p300_demo:
        from fidetype.typing_ui.p300_demo import P300DemoSource

        return P300DemoSource(interval_s=a.interval, speed=a.speed)
    if a.decisions:
        return S.DecisionLogSource(a.decisions, interval_s=a.interval, speed=a.speed, follow=a.follow)
    if a.stream:
        return S.StreamSource(a.stream, a.guard, speed=a.speed)
    if a.collector is not None:
        return S.CollectorSource(a.collector)
    return S.DemoSource(utterances=a.utterances, seed=a.seed, speed=a.speed, loop=a.loop, log=_err)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    live_argv = None
    if "--live" in args:
        i = args.index("--live")
        args, live_argv = args[:i], args[i + 1:]
    a = _parser().parse_args(args)
    if a.profile is None:
        return _run(a, live_argv)
    if a.host != "127.0.0.1" or a.allow_host:
        _err("--profile requires the default loopback address without --allow-host")
        return 2
    from fidetype.typing_ui.profile import select_profile

    try:
        with select_profile(a.profile) as profile:
            return _run(a, live_argv, profile)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        _err(f"cannot start profile page: {exc}")
        return 2


def _run(a, live_argv, profile=None) -> int:
    if live_argv is not None and (a.decisions or a.stream or a.collector is not None or a.p300_demo):
        _err("--live cannot be combined with --decisions, --stream, --collector or --p300-demo")
        return 2
    if a.collector is not None:
        from fidetype.adapters.ws import WSUnavailableError, require_websockets

        if not 1 <= a.collector <= 65535:
            _err("--collector needs a port from 1 to 65535")
            return 2
        try:
            require_websockets()
        except WSUnavailableError as e:
            _err(str(e))
            return 2
    if profile is not None:
        if a.guard:
            raise ValueError("use the guard saved in the selected profile")
        if a.stream:
            a.stream = profile.data_file("streams", a.stream)
            a.guard = profile.guard_file()
        if a.decisions:
            a.decisions = profile.data_file("streams", a.decisions)
        if a.save_feedback:
            a.save_feedback = profile.data_file("feedback", a.save_feedback)
    if a.stream and not a.guard:
        _err("--stream needs --guard (a saved trust guard JSON)")
        return 2
    for p in (a.decisions, a.stream, a.guard):
        if p and not Path(p).is_file():
            _err(f"no such file: {p}")
            return 2
    live = None
    if live_argv is not None:
        from fidetype.live.__main__ import _run_parser

        try:
            live = _run_parser().parse_args(live_argv)
        except SystemExit as e:
            return int(e.code or 0)
        if profile is not None:
            from fidetype.live.__main__ import decisions_path

            if live.guard:
                raise ValueError("use the guard saved in the selected profile")
            live_argv = [*live_argv, "--guard", profile.guard_file()]
            if live.out:
                live.decisions_out = decisions_path(live.out, live.decisions_out) or "none"
            for field in ("path", "out", "decisions_out", "summary"):
                value = getattr(live, field)
                if value and not (field == "decisions_out" and value == "none"):
                    resolved = profile.data_file("streams", str(value))
                    setattr(live, field, resolved)
                    live_argv.extend(["--" + field.replace("_", "-"), resolved])
    from fidetype.typing_ui.server import TypingServer
    from fidetype.typing_ui.session import CheckItems, TypingSession

    source = make_source(a, live_argv)
    checks = None
    if a.check_rate and not getattr(source, "reacts_to_prompts", False) and not a.check_test_override:
        _err("--check-rate needs a source that can react to the sentence: --live with --source lsl or brainflow. "
             "A demo, a replay (--decisions, --stream) or a recording cannot (use --check-test-override for tests)")
        return 2
    if a.check_rate:
        try:
            kw = {}
            if a.check_sentences:
                kw["sentences"] = Path(a.check_sentences).read_text(encoding="utf-8").splitlines()
            checks = CheckItems(rate=a.check_rate, seed=a.check_seed, **kw)
        except (OSError, ValueError) as e:
            _err(f"check items: {e}")
            return 2
        if not a.save_feedback:
            _err("note: check items without --save-feedback are not kept (nothing is written)")

    ranking = None
    if a.rank_offers:
        from fidetype.trust.offer_provider import HostedRanker, LocalRanker, OfferRanking

        if (live is None or live.source == "file" or a.check_rate or not a.offer_controls
                or not (a.offer_endpoint or a.offer_local)):
            _err("--rank-offers needs --live, a provider and --offer-controls, with check items off")
            return 2
        if a.offer_endpoint and not (a.offer_model and a.send_offer_text):
            _err("hosted ranking needs --offer-model and explicit --send-offer-text session consent")
            return 2
        try:
            evidence = json.loads(Path(a.offer_controls).read_text(encoding="utf-8"))
            if not isinstance(evidence, dict):
                raise ValueError("expected a JSON controls object")
            provider = HostedRanker(a.offer_endpoint, a.offer_model) if a.offer_endpoint else LocalRanker(a.offer_local)
            ranking = OfferRanking(provider, evidence)
            ranking.grant(provider_identity=provider.identity, check_free=checks is None,
                          allow_disclosure=a.send_offer_text)
        except (OSError, ValueError, KeyError) as err:
            _err(f"offer ranking setup failed: {err}")
            return 2
    writer = None
    if (a.feedback_key_file is not None or a.feedback_retain_days is not None) and not a.save_feedback:
        _err("feedback encryption and retention require --save-feedback FILE.ftfeedback")
        return 2
    if a.save_feedback:
        from fidetype.typing_ui.feedback import FeedbackWriter
        from fidetype.typing_ui.feedback_store import KEY_ENV, protect_feedback_paths
        import os
        import sqlite3

        try:
            if live is not None and live.out:
                from fidetype.live.__main__ import decisions_path

                protect_feedback_paths(a.save_feedback, a.feedback_key_file or os.environ.get(KEY_ENV),
                                       [live.out, decisions_path(live.out, live.decisions_out)])
            writer = FeedbackWriter(a.save_feedback, key_file=a.feedback_key_file, retention_days=a.feedback_retain_days)
        except (OSError, ValueError, sqlite3.Error) as e:
            _err(f"cannot open the feedback file: {e}")
            return 2
        if live is not None and not live.out:
            writer.warnings.append("Feedback will be saved without decoder scores. To join these labels, start "
                                   "the run with --out my.nts.jsonl after --live.")
    session = TypingSession(feedback=writer, check_items=checks, offer_ranking=ranking)
    try:
        srv = TypingServer(session, source, host=a.host, port=a.port, log=_err if a.verbose else None,
                           allowed_hosts=a.allow_host, check_test_override=a.check_test_override, profile=profile)
    except (OSError, ValueError) as e:
        _err(str(e))
        if writer is not None:
            writer.close()
        return 2
    try:
        launch_url = profile.open_file(srv.url) if profile is not None else srv.url
    except OSError:
        srv.httpd.server_close()
        if writer is not None:
            writer.close()
        raise
    srv.start()
    _err(f"typing page: {launch_url}  (Ctrl+C to stop)")
    if profile is not None:
        _err(f"profile data folder: {profile.directory}")
    if writer is not None:
        _err(f"saving your text and actions to {writer.path} on this computer")
        for w in writer.warnings:
            _err(f"warning: {w}")
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        _err("warning: the page is open to other computers on your network; it has no login")
    if not a.no_browser:
        try:
            webbrowser.open(launch_url)
        except Exception:  # noqa: BLE001 - no browser: the URL is printed above
            pass
    try:
        t0 = time.monotonic()
        while a.duration is None or time.monotonic() - t0 < a.duration:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        srv.stop()
        if writer is not None:
            writer.close()
    if srv.source_error:
        _err(f"the source stopped with an error: {srv.source_error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
