"""Admit only registered emg2qwerty training sessions to the local key replay."""
from collections import Counter
from collections.abc import Callable
from contextlib import contextmanager
import time

from fidetype.adapters import emg2qwerty as sdk
from fidetype.benchmark import tracks

from . import key_sessions as keys
from .decoder import require

TRACK = "emg2qwerty"
DIGEST = "26cd638d6222281e9936b246cee372928aec6002efdf3319c6a6bec1a066459f"


def _training():
    split = tracks.load_split(TRACK)
    require(split["version"] == "0.2" and split["digest"] == DIGEST and not tracks.check_split(split))
    return {r["h"]: r for r in split["entries"] if r["u"] == "session" and r["s"] == "train"}


def capacity():
    """Upper bounds from public split membership alone, without opening a session."""
    counts = Counter(r["g"] for r in _training().values())
    return dict(training_sessions=counts.total(), profiles=len(counts),
                setup_plus_one=sum(n >= 2 for n in counts.values()),
                setup_plus_two=sum(n >= 3 for n in counts.values()),
                later_sessions=sum(n - 1 for n in counts.values()))


def replay_training(roster: keys.Roster, metadata: tuple[sdk.MetadataRow, ...],
                    open_session: Callable[[int], sdk.Session]) -> dict:
    """Verify the planned sessions before any opener call. Never derive the plan from outcomes."""
    try:
        start = time.process_time()
        train = _training()
        require(type(roster) is keys.Roster and type(metadata) is tuple)
        group = tracks.group_hash(TRACK, roster.profile)
        expected = []
        for name, row in zip(roster.names, metadata, strict=True):
            require(type(row) is sdk.MetadataRow and row.user == roster.profile and row.session == name)
            require(all(type(n) is int and n >= 0 for n in (row.num_keystrokes, row.num_prompts)))
            entry = train[tracks.id_hash(TRACK, name)]
            require(entry["g"] == group)
            expected.append(entry)
        split_cpu = time.process_time() - start

        @contextmanager
        def checked(day):
            with open_session(day) as session:
                row = metadata[day]
                require(type(session) is sdk.Session and session.name == row.session and session.user == row.user)
                size = session._f.id.get_filesize()
                payload = f"{size}|{row.num_keystrokes}|{row.num_prompts}"
                unit = tracks.LocalUnit("session", session.name, session.user, payload, "train")
                require(unit.entry(TRACK) == expected[day])
                yield session

        result = keys.replay(roster, checked)
        return dict(result, split_version="0.2", split_role="train", split_check_cpu_s=split_cpu)
    except Exception:
        pass
    raise ValueError("incomplete training session replay")
