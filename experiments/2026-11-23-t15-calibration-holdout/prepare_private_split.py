"""In-memory split candidate. The caller supplies a separately authenticated receipt pin."""

import hashlib
import json
import os
import re

import holdout as H


PARTS = ("train", "val_select")


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def _document(raw, pin, fields):
    if type(raw) is not bytes or not isinstance(pin, str) or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("input digest mismatch")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_object)
    _fields(doc, fields)
    return doc


def _fields(obj, fields):
    if not isinstance(obj, dict) or obj.keys() != set(fields):
        raise ValueError("unexpected projection or receipt fields")


def _stamp(value):
    if not isinstance(value, list) or len(value) != 5 or any(type(n) is not int for n in value):
        raise ValueError("invalid registered file stamp")


def _items(projection, version):
    if not isinstance(version, list) or len(version) != 3:
        raise ValueError("invalid source version")
    _stamp(version[0])
    _stamp(version[1])
    roster = version[2]
    sessions = projection["sessions"]
    if not isinstance(sessions, list) or not sessions or not isinstance(roster, list) or len(sessions) != len(roster):
        raise ValueError("incomplete session roster")
    seen = set()
    parts = {part: [] for part in PARTS}
    for session, bound in zip(sessions, roster):
        _fields(session, ("name", *PARTS))
        name = session["name"]
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", name)
                or name in seen or not isinstance(bound, list) or len(bound) != 2 or bound[0] != name):
            raise ValueError("invalid or misordered session binding")
        seen.add(name)
        _stamp(bound[1])
        for part in PARTS:
            row = session[part]
            _fields(row, ("count", "known", "texts"))
            n, known, texts = row["count"], row["known"], row["texts"]
            if (type(n) is not int or n < 0 or not isinstance(known, list) or not isinstance(texts, list)
                    or len(known) != n or len(texts) != n):
                raise ValueError("unaligned partition")
            for i, (flag, text) in enumerate(zip(known, texts)):
                if type(flag) is not bool or not isinstance(text, str) or (flag and not H.normalize_text(text)):
                    raise ValueError("invalid known flag or text")
                if flag:
                    parts[part].append((f"{name}|{part}|{i}", name, text))
    return parts["train"], parts["val_select"]


def _writer_bytes(value):
    # holdout._write_json uses json.dump(indent=0) on a native-newline UTF-8 text file.
    return json.dumps(value, indent=0).replace("\n", os.linesep).encode("utf-8")


def candidate(projection_bytes, receipt_bytes, *, attested_receipt_sha256):
    """Return the two prospective file bodies. No filesystem or source-reader interface."""
    receipt = _document(receipt_bytes, attested_receipt_sha256, ("schema", "source_version", "projection_sha256"))
    if receipt["schema"] != "t15-split-projection-receipt/1":
        raise ValueError("unknown receipt schema")
    projection = _document(projection_bytes, receipt["projection_sha256"], ("schema", "sessions"))
    if projection["schema"] != "t15-split-projection/1":
        raise ValueError("unknown projection schema")
    version = receipt["source_version"]
    train, vs = _items(projection, version)
    held = H.assign(train)
    tune, cal = H.split_tune_groups([row for row in train if row[0] in held], exclude=frozenset(H.pool_groups(vs)))
    rule = H._split_counts(train, held, tune, cal, H.Q, H.N_TUNE, H.SALT)
    rule.update(tune_rule=5, val_select_labelled=len(vs), calibration_pool=len(cal) + len(vs))
    split = _writer_bytes(dict(rule=rule, tune=tune, calibration_holdout=cal, holdout=sorted(held)))
    signature = hashlib.sha256(split).hexdigest()
    allowed = set(tune)
    labels = {key: text for key, _, text in train if key in allowed}
    references = dict(split_sha256=signature, texts=labels,
                      source_labels_sha256=H.tune_label_digest(version, signature, labels))
    return {"split.json": split, "tune-labels.json": _writer_bytes(references)}
