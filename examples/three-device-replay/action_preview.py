"""Make a private action-only preview of a three-device Collector replay.

    python -I examples/three-device-replay/action_preview.py --decisions /private/collector/decisions.jsonl --source recorded --out /private/preview.html

Use --source generated for a fixture. Open the new HTML file in a local
browser and choose Record video. Save the resulting WebM in private storage.
The browser receives only the three action categories and a source label.
"""

import argparse
import json
from pathlib import Path


SESSIONS = {"implant/segment": "implant", "wrist/segment": "wrist", "meg/segment": "meg"}
ACTIONS = ("COMMIT", "OFFER", "ABSTAIN")


def read_actions(path):
    actions = {}
    with path.open(encoding="utf-8") as log:
        for line in log:
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict) or event.get("type") != "trust_decision" or event.get("is_final") is not True:
                raise ValueError("expected a final Collector decision for each input")
            session = event.get("session")
            if not isinstance(session, str) or session not in SESSIONS:
                raise ValueError("unexpected replay session")
            alias = SESSIONS[session]
            action = event.get("action")
            if alias in actions or action not in ACTIONS:
                raise ValueError("duplicate session or unsupported action")
            actions[alias] = action
    if set(actions) != set(SESSIONS.values()):
        raise ValueError("all three device decisions are required")
    return {alias: actions[alias] for alias in SESSIONS.values()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--source", choices=["recorded", "generated"], required=True,
                        help="origin of the inputs, supplied by the person who ran the replay")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.out.parent.resolve() / args.out.name
    if out.suffix.lower() != ".html" or out.is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("choose a new private HTML file outside the checkout")
    try:
        actions = read_actions(args.decisions)
    except (ValueError, OSError):
        parser.error("expected a readable three-device final decision log")
    template = Path(__file__).with_name("action_preview.html").read_text(encoding="utf-8")
    page = template.replace("__REPLAY_ACTIONS__", json.dumps(actions)).replace("__REPLAY_SOURCE__", args.source)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
