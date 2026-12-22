"""Read only pinned original recordings. No derived data or participant output."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from types import SimpleNamespace

import numpy as np
from scipy.io import loadmat

from layout_search import Invalid, require, integrity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def study_a():
    from fidetype.adapters import bigp3bci, edf

    for module in (bigp3bci, edf):
        integrity(Path(module.__file__).resolve() == ROOT / "src/fidetype/adapters" / Path(module.__file__).name)
    path = HERE.with_name("2026-12-21-ghost-confirm-p300") / "run.py"
    spec = importlib.util.spec_from_file_location("_layout_study_a", path)
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    return edf.read_edf, bigp3bci.run_from_signals, parent.slots


def stamp(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns, st.st_ino


def inventory(root, source):
    """Hash all files, including final files, without decoding final blocks."""
    task = source["task"]
    inventory = json.loads((ROOT / source["inventory"]).read_bytes())
    if task == 0:
        records = [r for r in inventory["datasets"][2]["checksums"]["files"] if r["file"].endswith(".mat")]
    else:
        records = inventory["files"]
    require(len(records) == source["files"])
    base = (root / source["raw"]).resolve()
    require(base.is_relative_to(root.resolve()))
    paths, hashes, sessions, people = set(), set(), {}, {}
    for r in records:
        rel = Path(r["name" if task else "file"])
        path = (base / rel).resolve()
        require(not rel.is_absolute() and path.is_relative_to(base) and path not in paths)
        if task:
            study, who, session, phase, paradigm, _ = rel.parts[-6:]
            number = int(rel.stem[-2:])
            require(study == "StudyA" and paradigm == "RC" and rel.suffix == ".edf"
                    and sessions.setdefault(who, session) == session
                    and phase == ("Train" if number <= 5 else "Test"))
        else:
            match = re.fullmatch(r"Subject(0[1-6])_s([12])\.mat", rel.as_posix())
            require(match is not None)
            who, number = map(int, match.groups())
        files = people.setdefault(who, {})
        before = stamp(path)
        require(before[0] == r["bytes"] and number not in files and r["sha256"] not in hashes)
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == r["sha256"])
        require(stamp(path) == before)
        hashes.add(r["sha256"])
        paths.add(path)
        files[number] = (path, before)
    require(len(people) == source["people"])
    expected = set(range(1, 11 if task else 3))
    require(all(set(files) == expected for files in people.values()))
    return [people[who] for who in sorted(people)]


def unchanged(files):
    integrity(all(stamp(p) == before for group in files for p, before in group.values()))


def montage(labels, common, task):
    names = [s.removeprefix("EEG_").upper() for s in labels]
    require(len(names) == len(set(names)) == (32 if task else 64))
    require(all(re.fullmatch("[A-Z]{1,3}[0-9]{0,2}", s) for s in names))
    order = list(common) + ([] if task else ["FCz", "C1", "C2"])
    extra = sorted(set(names) - {s.upper() for s in order})
    require(len(extra) == (0 if task else 29))
    order.extend(extra)
    return order, [names.index(s.upper()) for s in order]


def integers(a):
    x = np.atleast_1d(a)
    require(x.ndim == 1 and x.dtype.kind in "iuf" and np.isfinite(x).all()
            and (x == np.floor(x)).all() and np.all(np.abs(x) < 2**53))
    return x.astype(np.int64)


def errp(raw, person, session):
    h = raw.header
    require(h.Subject == person + 1 and h.Session == session and h.SampleRate == 512)
    labels = list(h.Label)
    if labels[-1:] == ["Status"]:
        labels.pop()
    pos, code = integers(h.EVENT.POS), integers(h.EVENT.TYP)
    require(pos.shape == code.shape and np.all((pos >= 1) & (pos <= len(raw.eeg))))
    take = np.isin(code, [5, 6, 9, 10])
    return raw.eeg, labels, pos[take] - 1, np.isin(code[take], [6, 9])


def p300(block, decode, slots):
    signal, names, fs = block["signal"], block["labels"], block["sample_rate"]
    require(abs(fs - 256) <= .001 and len(set(names)) == len(names) and np.isfinite(signal).all())
    require(all(u == "uV" for n, u in zip(names, block["units"], strict=True) if n.startswith("EEG_")))
    coords = [tuple(map(int, m.groups())) for n in names if not n.startswith("EEG_")
              and (m := re.fullmatch(r".+_(\d+)_(\d+)", n))]
    require(sorted(coords) == [(r, c) for r in range(1, 10) for c in range(1, 9)])
    for key in ("StimulusBegin", "StimulusType"):
        require(np.isin(signal[:, names.index(key)], (0, 1)).all())
    r = decode(signal, names, fs)
    slots(r)
    phase = np.rint(signal[:, names.index("PhaseInSequence")]) == 2
    periods = np.flatnonzero(np.diff(np.r_[False, phase, False])).reshape(-1, 2)
    targets = np.rint(signal[:, names.index("CurrentTarget")])
    for (a, b), target in zip(periods, r.trial_target, strict=True):
        require(np.isin(targets[a:b], (0, target + 1)).all())
    return r.eeg, r.channel_names, r.flash_samples, r.flash_is_target


def checked(raw, common, task, session, number):
    data, labels, on, y = raw
    sites, ix = montage(labels, common, task)
    require(data.ndim == 2 and data.shape[1] == len(ix) and np.isfinite(data).all())
    require(len(on) > 0 and on.ndim == 1 and y.shape == on.shape and y.dtype == bool
            and on[0] >= 0 and on[-1] < len(data) and np.all(np.diff(on) > 0))
    keep = on + (205 if task else 410) <= len(data)
    require(keep.any() and (not task or keep.all()))
    x = np.ascontiguousarray(data.T[ix], dtype=np.float64)
    return SimpleNamespace(sites=sites, x=x, on=on[keep], y=y[keep], dropped=y[~keep],
                           session=session, number=number, fingerprint=hashlib.sha256(x).hexdigest())


def _recordings(files, common, task, person, final):
    """Yield only development blocks until the caller explicitly selects final."""
    if task == 0:
        sessions = (1, 2) if final else (1,)
        for session in sessions:
            path, before = files[session]
            integrity(stamp(path) == before)
            runs = loadmat(path, variable_names=["run"], squeeze_me=True, struct_as_record=False)["run"]
            require(stamp(path) == before and np.shape(runs) == (10,))
            for i, raw in enumerate(runs, 1):
                yield checked(errp(raw, person, session), common, task, session, i)
            del runs
    else:
        read, decode, slots = study_a()
        for i in range(1, 11 if final else 6):
            path, before = files[i]
            integrity(stamp(path) == before)
            raw = p300(read(path), decode, slots)
            integrity(stamp(path) == before)
            yield checked(raw, common, task, 1, i)


def recordings(files, common, task, person, final):
    """Keep malformed reader input local to the affected task."""
    try:
        yield from _recordings(files, common, task, person, final)
    except (KeyError, TypeError, AttributeError, IndexError, ValueError) as exc:
        raise Invalid("recording gate failed") from exc
