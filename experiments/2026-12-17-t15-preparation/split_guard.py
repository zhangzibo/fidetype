"""In-memory train/val_select boundary for the original T15 prep.py JSON layout."""

import importlib.util
import json
import re
from copy import deepcopy
from pathlib import Path

_WRITER = Path(__file__).resolve().parents[1] / "2026-11-23-t15-calibration-holdout/holdout.py"
_spec = importlib.util.spec_from_file_location("registered_calho", _WRITER)
H = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(H)

ALLOWED = ("train", "val_select")
# prep.py uses json.dumps with ensure_ascii=True. Match spans without unescaping.
_STRING = re.compile(rb'"(?:[ !#-\[\]-~]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*+"')
_SPACE = re.compile(rb"[ \t\r\n]*")


def check(ok):
    if not ok:
        raise ValueError("invalid or inconsistent split metadata")


class Scanner:
    def __init__(self, raw):
        self.raw = raw
        self.pos = 0

    def take(self, token):
        self.pos = _SPACE.match(self.raw, self.pos).end()
        if self.raw.startswith(token, self.pos):
            self.pos += len(token)
            return True
        return False

    def string(self, decode):
        self.pos = _SPACE.match(self.raw, self.pos).end()
        match = _STRING.match(self.raw, self.pos)
        check(match is not None)
        self.pos = match.end()
        if decode:
            return json.loads(match.group())

    def members(self):
        check(self.take(b"{"))
        seen = set()
        while True:
            name = self.string(True)
            check(name not in seen and self.take(b":"))
            seen.add(name)
            yield name
            if self.take(b"}"):
                return
            check(self.take(b","))

    def words(self, mask):
        check(self.take(b"["))
        i = 0
        if not self.take(b"]"):
            while True:
                if mask is not None:
                    check(i < len(mask))
                keep = mask is not None and mask[i]
                word = self.string(keep)
                if keep:
                    check(H.normalize_text(word))
                    yield i, word
                i += 1
                if self.take(b"]"):
                    break
                check(self.take(b","))
        check(mask is None or i == len(mask))


def guarded_parts(source_version, read_text_bytes, read_mask):
    """Callbacks supply original stamps, canonical JSON bytes and (int, list[bool]).

    Return the two registered load_parts lists only after a stable second stamp.
    No path access to data, projection receipt, output writer or smoke permission.
    """
    version = deepcopy(source_version())
    check(isinstance(version, list) and len(version) == 3 and isinstance(version[2], list))
    check(all(isinstance(pair, list) and len(pair) == 2 for pair in version[2]))
    for stamp in [*version[:2], *(pair[1] for pair in version[2])]:
        check(isinstance(stamp, list) and len(stamp) == 5 and all(type(v) is int for v in stamp))
    roster = [name for name, _ in version[2]]
    check(roster and all(isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", s)
                         for s in roster))
    check(len(set(s.casefold() for s in roster)) == len(roster))
    scanner = Scanner(read_text_bytes())
    sessions = {}
    for name in scanner.members():
        check(name in roster)
        parts = sessions[name] = {}
        for part in scanner.members():
            check(part in (*ALLOWED, "val_eval", "test"))
            mask = None
            if part in ALLOWED:
                n, mask = read_mask(name, part)
                check(type(n) is int and isinstance(mask, list) and len(mask) == n
                      and all(type(v) is bool for v in mask))
            parts[part] = [(f"{name}|{part}|{i}", name, word) for i, word in scanner.words(mask)]
        check(all(p in parts for p in ALLOWED))
    check(scanner.take(b"") and scanner.pos == len(scanner.raw))
    check(set(sessions) == set(roster) and source_version() == version)
    return {p: [row for s in roster for row in sessions[s][p]] for p in ALLOWED}
