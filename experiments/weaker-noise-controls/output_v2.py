"""Serialize one run_study draft to a fresh local directory. No measured output mode."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat

import admission
import cards_v2
import pipeline_v2
from score_levels import LEVELS, _flags


_REASONS = {
    "guard loading failed", "missing guard", "guard identity mismatch",
    "guard evaluation failed", "invalid guard decision", "replay admission failed",
    "historical source unavailable or mismatched", "historical card verification failed",
    "historical source changed",
}


def _require(condition):
    if not condition:
        raise ValueError("invalid draft report")


def _json(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _system_files(dataset, decoder, n, system, entry, summary, split, artifacts):
    modes = cards_v2.MODES
    _require(set(artifacts) == {"outcomes", "cards"})
    docs, cards = artifacts["outcomes"], artifacts["cards"]
    _require(set(docs) == set(cards) == set(modes) and entry["status"] == "ok")
    old, published, blobs, _ = pipeline_v2._history(dataset, system)
    split_digest = hashlib.sha256(split[0]).hexdigest()
    signal_digest = docs[modes[0]]["meta"]["signal_digest"]
    _require(re.fullmatch("[0-9a-f]{64}", signal_digest))
    meta = {
        "decoder": decoder, "guard_config_id": entry["guard_config_id"], "seed": 0,
        "historical_registration": admission.REGISTRATION, "historical_commit": admission.HISTORY,
        "historical_implementation": "01ff0ffca3e7c7d0d2d4a97bae7ca1deaf6d3e76",
        "split_digest": split_digest, "split_blob": split[1], "signal_digest": signal_digest,
        "historical_signal_digest": summary["signal_digest"], "provenance": "draft",
    }
    if pipeline_v2._LOADED_BLOBS is not None:
        meta["implementation_blobs"] = pipeline_v2._implementation(None)
    checked = {}
    for mode in modes:
        doc = docs[mode]
        tracks = doc["tracks"]
        _require(set(tracks) == {*cards_v2.OLD_TRACKS, *LEVELS})
        for track in tracks:
            _, _, fluent = _flags(doc, track, n)
            if track in LEVELS:
                _require(set(tracks[track]) == {"n", "committed", "unsupported", "fluent"})
                if mode == "conservative":
                    # _flags permits 0 or 1 only on unsupported commits.
                    _require("0" not in fluent)
            else:
                _require(_json(tracks[track]) == _json(old[mode]["tracks"][track]))
        fluency = {"mode": mode}
        if mode == "llm-table":
            fluency["threshold_logp_per_word"] = summary["fluent_threshold"]
        expected = dict(schema="fidetype.halluc.signal-outcomes/0.2", protocol=cards_v2.PROTOCOL,
                        dataset=dataset, system=system, meta={**meta, "historical_blobs": blobs},
                        tracks=tracks, fluency=fluency)
        _require(_json(doc) == _json(expected))
        # The renderer compares the original scorer settings before emitting the compact fluency field.
        checked[mode] = {**expected, "fluency": old[mode]["fluency"]}

    snapshot = admission.AdmittedReplay(_json(checked).encode(), n, split_digest, summary["signal_digest"])
    expected_cards = cards_v2.render_cards(snapshot, old, published, source_commit="0" * 40,
                                            outcome_blobs={m: blobs[m]["outcomes"] for m in modes})
    files = {}
    for mode in modes:
        expected = expected_cards[mode]
        expected["meta"] = {**meta, "source_outcome_blob": blobs[mode]["outcomes"],
                            "source_card_blob": blobs[mode]["card"]}
        _require(_json(cards[mode]) == _json(expected))
        stem = f"{dataset}--{system.replace('@', '-at-')}--{mode}.draft"
        files[stem + ".signal-card.json"] = _json(expected)
        files[stem + ".signal-outcomes.json"] = _json(docs[mode])
    return files, signal_digest


def _bundle(set_name, report):
    dataset, decoder, n = admission.SETS[set_name]
    expected_n, roster = cards_v2.ROSTER[dataset, decoder]
    _require(expected_n == n and set(report) == {"provenance", "systems", "failures"})
    systems, failures = report["systems"], report["failures"]
    _require(type(systems) is dict and type(failures) is dict and report["provenance"] == "draft")
    _require(not (systems.keys() & failures.keys()) and systems.keys() | failures.keys() == set(roster))
    _require(all(reason in _REASONS for reason in failures.values()))
    split = pipeline_v2._source(admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json")
    history = pipeline_v2._source(admission.HISTORY, f"{admission.RESULTS}/results.json")
    summary = json.loads(history[0])[set_name]
    _require((summary["dataset"], summary["decoder"], summary["n"]) == (dataset, decoder, n))
    _require(set(summary["systems"]) == set(roster))
    files = {}
    digests = set()
    for system in roster:
        if system in systems:
            rows, digest = _system_files(dataset, decoder, n, system, summary["systems"][system],
                                         summary, split, systems[system])
            files.update(rows)
            digests.add(digest)
    _require(len(digests) <= 1)
    files["draft-manifest.json"] = _json(dict(
        provenance="draft", protocol=cards_v2.PROTOCOL, set_name=set_name, dataset=dataset,
        decoder=decoder, n=n, seed=0, noise_levels=[0.05, 0.10, 0.25, 0.50, 0.75],
        split_blob=split[1], historical_summary_blob=history[1], systems=sorted(systems),
        failures=failures, files=sorted(files)))
    return files


def _destination(destination):
    path = Path(destination)
    if (not path.is_absolute() or path.as_posix().startswith("//") or ".." in path.parts
            or not re.fullmatch(r"[A-Za-z0-9_-]+-draft", path.name)
            or any(part.casefold() == "signal-v0.2" for part in path.parts)):
        raise ValueError("expected a fresh absolute local draft directory")
    if os.name == "nt":
        import ctypes
        if any(part.endswith((".", " ")) for part in path.parts):
            raise ValueError("expected direct Windows directory names")
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
            raise ValueError("expected a local drive")
    for parent in path.parents:
        info = parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("expected existing direct local directories")
    parent = path.parent.resolve(strict=True)
    if any(part.casefold() == "signal-v0.2" for part in parent.parts):
        raise ValueError("expected a draft outside the reserved results directory")
    if parent.is_relative_to(admission.ROOT.resolve()) or path.resolve().is_relative_to(admission.ROOT.resolve()):
        raise ValueError("expected a scratch destination outside the checkout")
    return path


def write_draft(set_name, report, *, destination):
    """Write a validated report. A manifest written last marks a complete draft bundle."""
    path = _destination(destination)
    try:
        # Detach all caller-owned containers before validating or writing any file.
        files = _bundle(set_name, json.loads(_json(report)))
    except (ValueError, LookupError, TypeError, OverflowError, RecursionError, OSError):
        pass
    else:
        path.mkdir(mode=0o700)
        for name, data in files.items():
            with (path / name).open("xb") as target:
                target.write((data + "\n").encode("utf-8"))
        return path
    raise ValueError("invalid draft report or historical evidence")
