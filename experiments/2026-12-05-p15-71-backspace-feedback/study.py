"""Read completed local records. Print pooled counts only. Research use only."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path
import string
import sys

import h5py
import numpy as np

from fidetype.adapters import emg2qwerty as emg
from fidetype.benchmark import tracks


ALPHABET = set(string.ascii_letters + " .,'")


class InventoryError(Exception):
    """Messages contain no data values or paths."""


def require(condition, message):
    if not condition:
        raise InventoryError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def physical_words(reference, keys):
    """Return word marks, or the reason a prompt cannot be paired."""
    if not reference.strip() or any(c not in ALPHABET for c in reference):
        return "unsupported_reference"
    words, marks, current = [], [], []
    has_separator = False
    erased = retyped = pending = False
    ended = False
    for key in keys:
        if key in {"Key.shift", "Key.shift_l", "Key.shift_r", "Key.caps_lock"}:
            continue
        c = emg.typed_char(key)
        if c == "\r":
            ended = True
            continue
        if ended or c not in ALPHABET | {"\x08"}:
            return "unsupported_key_or_cursor_edit"
        if c == "\x08":
            if current:
                current.pop()
                erased = pending = True
            elif has_separator:
                return "ambiguous_word_boundary"
        elif c == " ":
            has_separator = True
            if not current and erased:
                return "ambiguous_word_boundary"
            if current:
                words.append("".join(current))
                marks.append((erased, retyped))
            current = []
            erased = retyped = pending = False
        else:
            current.append(c.lower())
            retyped |= pending
            pending = False
    if current:
        words.append("".join(current))
        marks.append((erased, retyped))
    elif erased:
        return "ambiguous_word_boundary"
    if words != reference.lower().split():
        return "physical_copy_differs"
    return marks


def distances(ref, hyp):
    matrix = [list(range(len(hyp) + 1))]
    for i, word in enumerate(ref, 1):
        row = [i]
        prev = matrix[-1]
        for j, other in enumerate(hyp, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (word != other)))
        matrix.append(row)
    return matrix


def word_errors(ref, hyp):
    """A reference position is ambiguous only if optimal paths disagree on correctness."""
    prefix = distances(ref, hyp)
    suffix = distances(ref[::-1], hyp[::-1])
    total = prefix[-1][-1]
    errors = []
    for i, word in enumerate(ref):
        rest = suffix[len(ref) - i - 1]
        possible = set()
        for j in range(len(hyp) + 1):
            if prefix[i][j] + 1 + rest[len(hyp) - j] == total:
                possible.add(True)  # deletion
            if j < len(hyp):
                wrong = word != hyp[j]
                if prefix[i][j] + wrong + rest[len(hyp) - j - 1] == total:
                    possible.add(wrong)
        require(bool(possible), "word alignment failed")
        errors.append(possible.pop() if len(possible) == 1 else None)
    return errors


def paired_windows(root):
    raw = root / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"
    derived = root / "derived"
    splits = read(derived / "p11-01-emg-decoder/splits.json")
    test = {splits["personal"][u]["test"][1] for u in splits["test_users"]}
    cal = {splits["personal"][u]["test"][0] for u in splits["test_users"]}
    fit = set(splits["generic_train"] + splits["generic_val"])
    for part in splits["personal"].values():
        fit.update(part["train"] + part["val"])
    require(not (test & (fit | cal)), "test session overlaps training or calibration")
    track = {u.id: u.split for u in tracks.local_units("emg2qwerty", raw)}
    require(all(track.get(s) == "test" for s in test) and all(track.get(s) == "val" for s in cal),
            "cached sessions disagree with track split")

    rows = read(derived / "p11-09/prompts.json")
    groups = defaultdict(list)
    for row in rows:
        if row["split"] == "test":
            groups[row["session"]].append(row)
        else:
            require(row["split"] == "val" and row["session"] in cal, "unexpected calibration row")
    require(groups.keys() == test, "evaluation session inventory differs")
    decisions = read(derived / "p11-12/decisions-S.json")
    ids = decisions["units"]
    require(decisions["status"] == "guard" and len(ids) == len(set(ids)) == len(decisions["real"]),
            "invalid real decision inventory")
    decoded = dict(zip(ids, decisions["real"]))
    held = [r["unit"] for group in groups.values() for r in group]
    require(len(held) == len(decoded) and set(held) == decoded.keys(), "held-out unit mismatch")
    require(not set(held).intersection(r["unit"] for r in rows if r["split"] == "val"),
            "calibration unit overlap")
    nframes = {r["session"]: r["n_frames"] for r in read(derived / "p11-01-emg-decoder/index.json")["sessions"]}
    paired = []
    for session, group in groups.items():
        with h5py.File(raw / (session + ".hdf5"), "r") as f:
            g = f[emg.GROUP]
            prompts = emg.parse_prompts(g.attrs["prompts"])
            keys = emg.parse_keystrokes(g.attrs["keystrokes"])
            times = g[emg.TIMESERIES].fields("time")
            first, last = float(times[0]), float(times[-1])
        require(all(a.end < b.start for a, b in zip(prompts, prompts[1:])), "overlapping prompt windows")
        # The original adapter kept the first key at a duplicate key-down time.
        selected = [k for i, k in enumerate(keys) if first <= k.start <= last
                    and (i == 0 or k.start > keys[i - 1].start)]
        starts = [k.start for k in selected]
        with np.load(derived / "p11-01-emg-decoder/sessions" / (session + ".lab.npz"), allow_pickle=False) as lab:
            lower, upper = lab["prompt_lo"], lab["prompt_hi"]
        kept = [p for p in prompts if p.end >= first and p.start <= last]
        require(len(kept) == len(lower) == len(upper), "prompt frame inventory differs")
        for row in group:
            k = row["k"]
            pr = kept[k]
            require(pr.index == row["prompt_index"] and 0 <= k < len(kept)
                    and 0 <= lower[k] == row["lo"] < upper[k] == row["hi"] <= nframes[session]
                    and row["end"] == min(row["hi"] + 20, nframes[session]), "decoder window differs")
            require(row["unit"] == f"{tracks.id_hash('emg2qwerty', session)}#{pr.index}",
                    "raw prompt and cached unit differ")
            events = selected[bisect_left(starts, pr.start):bisect_right(starts, pr.end)]
            codes = [emg.key_code(k.key) for k in events if emg.key_class(k.key) is not None]
            require(codes == row["codes"].split(), "keylog differs from cached window")
            top = decoded[row["unit"]]["top1_nogate"]
            require(isinstance(top, str) and pr.text.strip(), "prediction or copy reference missing")
            paired.append((pr.text, [k.key for k in events], top))
    return paired, len(groups)


def study(paired, sessions):
    exclusions = Counter()
    scores = {name: Counter(tp=0, fp=0, tn=0, fn=0, expected_tp=0.0)
              for name in ("backspace", "backspace_then_retype")}
    used = ambiguous = 0
    for reference, keys, decoded in paired:
        marks = physical_words(reference, keys)
        if isinstance(marks, str):
            exclusions[marks] += 1
            continue
        used += 1
        errors = word_errors(reference.lower().split(), decoded.split())
        ambiguous += errors.count(None)
        for col, counts in enumerate(scores.values()):
            seen = wrong = marked = 0
            for flags, error in zip(marks, errors, strict=True):
                if error is None:
                    continue
                seen += 1
                wrong += error
                marked += flags[col]
                if flags[col]:
                    counts["tp" if error else "fp"] += 1
                else:
                    counts["fn" if error else "tn"] += 1
            if seen:
                counts["expected_tp"] += wrong * marked / seen
    for counts in scores.values():
        positives = counts["tp"] + counts["fp"]
        errors = counts["tp"] + counts["fn"]
        counts["precision"] = counts["tp"] / positives if positives else None
        counts["recall"] = counts["tp"] / errors if errors else None
    return {"sessions": sessions, "paired_prompts": len(paired), "eligible_prompts": used,
            "excluded_prompts": dict(exclusions), "ambiguous_reference_words": ambiguous, "counts": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    try:
        print(json.dumps(study(*paired_windows(parser.parse_args().data_root)), indent=2))
    except InventoryError as exc:
        sys.exit(str(exc))
    except (OSError, KeyError, ValueError, IndexError, TypeError):
        sys.exit("Required local input missing, unreadable or incompatible.")
