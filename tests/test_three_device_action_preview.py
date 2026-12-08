"""The browser artifact depends only on the three allowlisted action categories."""

import json
import subprocess
import sys
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "examples/three-device-replay/action_preview.py"


def test_private_fields_never_reach_the_browser(tmp_path):
    log = tmp_path / "private-input.jsonl"
    actions = {"implant": "COMMIT", "wrist": "OFFER", "meg": "ABSTAIN"}
    events = [dict(type="trust_decision", is_final=True, session=alias + "/segment", action=action)
              for alias, action in actions.items()]

    def run(rows, name, source="recorded"):
        log.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        path = tmp_path / name
        result = subprocess.run([sys.executable, "-IB", str(SCRIPT), "--decisions", str(log),
                                 "--source", source, "--out", str(path)], capture_output=True)
        return result.returncode, path

    code, clean = run(events, "clean.html")
    assert code == 0
    private = dict(shown=["private-choice"], text="private-text", stream_id="private-id",
                   path="private-path", subject="private-subject", extra={"nested": "private-detail"})
    code, redacted = run([dict(e, **private) for e in reversed(events)], "sanitized.html")
    assert code == 0 and redacted.read_bytes() == clean.read_bytes()
    html = clean.read_text(encoding="utf-8")
    assert 'const actions = ' + json.dumps(actions) in html
    assert 'const source = "recorded"' in html and "/segment" not in html
    code, generated = run(events, "generated.html", "generated")
    assert code == 0 and 'const source = "generated"' in generated.read_text(encoding="utf-8")
    for rows in (events[:2], [*events, events[0]], [dict(events[0], action="private-value"), *events[1:]],
                 [dict(events[0], session="private-session"), *events[1:]]):
        code, path = run(rows, "invalid.html")
        assert code != 0 and not path.exists()
