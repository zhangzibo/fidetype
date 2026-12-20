"""Replay a few public Brain-to-Text '24 attempts on this computer."""
from __future__ import annotations

import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler
import json
import math
import os
from pathlib import Path
import secrets
from socketserver import TCPServer
import sys


def _visible(result):
    """Only a complete commit or the guard's offered alternatives can supply words."""
    from fidetype.commits import is_full_commit

    event = result.event
    if event["type"] != "trust_decision" or event["is_final"] is not True:
        raise ValueError("expected a final decision")
    if result.action == "withhold" and event["action"] == "ABSTAIN":
        return "ABSTAIN", []
    if result.action == "commit" and event["action"] == "COMMIT":
        if result.complete is not True or not is_full_commit(event):
            raise ValueError("expected a whole utterance")
        texts = [result.text]
        action = "COMMIT"
    elif result.action == "offer" and event["action"] in ("OFFER", "OFFER_WORDS", "ASK"):
        texts = result.choices
        action = "OFFER"
    else:
        raise ValueError("unexpected guard action")
    if not isinstance(texts, (list, tuple)) or not texts or any(
            not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("missing display text")
    phrases = [text.split() for text in texts]
    if action == "COMMIT":
        for count in (result.n_words_committed, event["n_words_committed"],
                      event.get("n_words_top1", len(phrases[0]))):
            if type(count) is not int or count != len(phrases[0]):
                raise ValueError("unexpected commit extent")
    return action, phrases


def prepare(replay, limit):
    import numpy as np

    model = replay.model
    # The benchmark guard captures candidates for timing. Use its identical
    # packaged policy and calibrated readout without retaining that audit copy.
    guard = model.guard(decode_fn=replay.readout, audit_text=False)
    if guard.config_id != replay.guard.config_id:
        raise ValueError("guard mismatch")
    bin_s = float(model.manifest.input["bin_s"])
    if not math.isfinite(bin_s) or bin_s <= 0:
        raise ValueError("invalid bin duration")
    items = next(replay.sessions())
    if not 1 <= limit <= min(len(items), 8):
        raise ValueError("invalid replay size")

    def decide(x, session):
        stream = model.decode_array(x, session=session)
        return _visible(model.decide(stream, guard=guard))

    attempts = []
    for item in items[:limit]:
        if not len(item.x) or not np.isfinite(item.x).all():
            raise ValueError("invalid signal")
        zeros = np.zeros_like(item.x)
        action, phrases = decide(item.x, item.session)
        control, alternatives = decide(zeros, item.session)
        # Compare exact whitespace-delimited words, never reference text.
        choices = []
        for phrase in phrases:
            choices.append([
                {"word": word, "match": any(i < len(alt) and alt[i] == word
                                             for alt in alternatives) if alternatives else None}
                for i, word in enumerate(phrase)
            ])
        attempts.append({"seconds": len(zeros) * bin_s, "action": action,
                         "control": control, "choices": choices})
    return attempts


def _document(attempts, nonce):
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = json.dumps(attempts, ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    return template.replace("{{nonce}}", nonce).replace("{{attempts}}", payload).encode("utf-8")


def server(attempts):
    """One unguessable route on a numeric loopback address. No request logs."""
    route = "/" + secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(24)
    page = _document(attempts, nonce)

    class Page(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *args):
            pass

        def do_GET(self):
            if (self.headers.get_all("Host") != [host] or self.path != route
                    or self.headers.get("Sec-Fetch-Site") == "cross-site"):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(page)

    # A numeric TCP listener avoids the HTTPServer host name lookup.
    listener = TCPServer(("127.0.0.1", 0), Page)
    host = f"127.0.0.1:{listener.server_address[1]}"
    return listener, f"http://{host}{route}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--data-root", type=Path, help="local folder containing raw and pretrained")
    parser.add_argument("--limit", type=int, choices=range(1, 9), default=3)
    parser.add_argument("--check", action="store_true", help="report counts only, without opening a port")
    args = parser.parse_args(argv)
    os.environ.update(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
                      OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    root = Path(args.data_root or os.environ.get("FIDETYPE_BCI_DATA") or "~/bci-data").expanduser()
    if str(root).replace("\\", "/").startswith("//"):
        parser.error("use a local data folder")
    os.environ["FIDETYPE_PRETRAINED_DIR"] = str(root / "pretrained")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from paired_t12 import load_replay

        attempts = prepare(load_replay(root), args.limit)
        if args.check:
            _document(attempts, "check")
            print(json.dumps({key: Counter(row[key] for row in attempts) for key in ("action", "control")}))
            return
        listener, url = server(attempts)
        with listener:
            print(f"Open this private link locally. Stop with Ctrl+C.\n{url}", flush=True)
            listener.serve_forever()
    except KeyboardInterrupt:
        return
    except Exception as exc:
        parser.exit(1, f"Replay failed ({type(exc).__name__}). Check the local recording and verified assets.\n")


if __name__ == "__main__":
    main()
