"""In-memory weaker-noise integration for one registered decoder input."""

import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

if __name__ != "_pipeline_bootstrap":
    import admission
    import cards_v2
    import replay_v2
    import score_levels
    from fidetype.benchmark import hallucination as hb

_LOADED_BLOBS = None


def load_verified_pipeline():
    """Load the six implementation modules from captured source in a fresh process."""
    folder = Path(__file__).resolve().parent
    paths = {name: folder / f"{name}.py" for name in
             ("pipeline_v2", "admission", "cards_v2", "replay_v2", "score_levels")}
    paths["fidetype.benchmark.hallucination"] = folder.parents[1] / "src/fidetype/benchmark/hallucination.py"
    if paths.keys() & sys.modules.keys():
        raise ValueError("verified loading requires a fresh interpreter")
    loaded = {}

    class SourceLoader(importlib.machinery.SourceFileLoader):
        def get_code(self, fullname):
            raw = paths[fullname].read_bytes()
            code = self.source_to_code(raw, self.path)
            loaded[paths[fullname].stem] = _blob(raw.replace(b"\r\n", b"\n"))
            return code

    class Finder:
        def find_spec(self, fullname, path, target=None):
            if fullname in paths:
                filename = str(paths[fullname])
                return importlib.util.spec_from_file_location(
                    fullname, filename, loader=SourceLoader(fullname, filename))

    finder = Finder()
    sys.meta_path.insert(0, finder)
    try:
        module = importlib.import_module("pipeline_v2")
    finally:
        sys.meta_path.remove(finder)
    if len(loaded) != len(paths):
        raise ValueError("incomplete implementation identity")
    module._LOADED_BLOBS = loaded
    return module


def _blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def _tree_blob(commit, path):
    result = subprocess.run(["git", "rev-parse", "--verify", f"{commit}:{path}"],
                            cwd=admission.ROOT, capture_output=True)
    if result.returncode:
        raise ValueError("source blob unavailable")
    return result.stdout.decode("ascii").strip()


def _source(commit, path):
    data = admission._pinned_bytes(commit, path)
    oid = _tree_blob(commit, path)
    if _blob(data) != oid:
        raise ValueError("pinned source blob differs")
    working = (admission.ROOT / path).read_bytes()
    if working != data and working.replace(b"\r\n", b"\n") != data:
        raise ValueError("historical checkout differs")
    return data, oid, hashlib.sha256(working).digest()


def _implementation(commit):
    modules = [Path(__file__), *(Path(m.__file__) for m in (admission, cards_v2, replay_v2, score_levels, hb))]
    blobs = {}
    if commit is not None and not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("expected full implementation commit")
    if commit is not None and _LOADED_BLOBS is None:
        raise ValueError("source commit requires verified loading")
    if commit is not None:
        kind = subprocess.run(["git", "cat-file", "-t", commit], cwd=admission.ROOT, capture_output=True)
        if kind.returncode or kind.stdout.strip() != b"commit":
            raise ValueError("implementation commit unavailable")
    for file in modules:
        try:
            oid = _blob(file.read_bytes().replace(b"\r\n", b"\n"))
        except OSError:
            raise ValueError("implementation source unavailable") from None
        if commit is not None:
            path = file.resolve().relative_to(admission.ROOT.resolve()).as_posix()
            if oid != _tree_blob(commit, path):
                raise ValueError("implementation differs from source commit")
        blobs[file.stem] = oid
    if _LOADED_BLOBS is not None and blobs != _LOADED_BLOBS:
        raise ValueError("loaded implementation differs from checkout")
    return blobs


def _history(dataset, system):
    docs, cards, blobs, snapshots = {}, {}, {}, {}
    for mode, suffix in zip(cards_v2.MODES, ("llm", "conservative"), strict=True):
        stem = f"{admission.RESULTS}/{dataset}--{system.replace('@', '-at-')}--{suffix}"
        blobs[mode] = {}
        for kind, target in (("outcomes", docs), ("card", cards)):
            path = f"{stem}.signal-{kind}.json"
            data, oid, snapshots[path] = _source(admission.HISTORY, path)
            target[mode] = json.loads(data)
            blobs[mode][kind] = oid
    return docs, cards, blobs, snapshots


_ARTIFACT_ERRORS = (ValueError, TypeError, KeyError, OSError, IndexError, AttributeError)


def _shared_sources(shared, set_name):
    try:
        split, summary = [_source(*key) for key in shared]
        return split, summary, json.loads(summary[0])[set_name]["systems"]
    except MemoryError:
        raise
    except Exception:
        pass
    raise ValueError("shared historical source unavailable or mismatched")


def run_pipeline(set_name, trial_ids, signals, truths, guards, llm_scores, *, source_commit=None):
    """Return draft artifacts and fixed failure reasons, keyed by registered system."""
    dataset, decoder, n = admission.SETS[set_name]
    _, roster = cards_v2.ROSTER[dataset, decoder]
    if set(guards) - set(roster):
        raise ValueError("unregistered guard name")
    sources = _implementation(source_commit)
    shared = [(admission.REGISTRATION, f"{admission.SPLITS}/{dataset}.json"),
              (admission.HISTORY, f"{admission.RESULTS}/results.json")]
    split, summary, entries = _shared_sources(shared, set_name)
    split_hash = hashlib.sha256(split[0]).hexdigest()
    history, ready, failures, artifacts = {}, {}, {}, {}
    guard_ids = {}
    for system in roster:
        try:
            history[system] = _history(dataset, system)
        except _ARTIFACT_ERRORS:
            failures[system] = "historical source unavailable or mismatched"
            continue
        if system not in guards:
            failures[system] = "missing guard"
            continue
        try:
            guard = guards[system]
            expected_id = entries[system]["guard_config_id"]
            if guard.config_id != expected_id or entries[system]["status"] != "ok":
                raise ValueError
            ready[system] = guard
            guard_ids[system] = expected_id
        except MemoryError:
            raise
        except Exception:
            failures[system] = "guard identity mismatch"

    if ready:
        records, failed = replay_v2.replay_systems(signals, truths, ready, n=n)
        for system, event in failed.items():
            failures[system] = event.reason
        for system, rows in records.items():
            old, published, blobs, _ = history[system]
            try:
                snapshot = admission.admit_replay(set_name, system, guard_ids[system],
                                                  trial_ids, signals, truths, rows, llm_scores)
                if snapshot.split_digest != split_hash:
                    raise ValueError
            except _ARTIFACT_ERRORS:
                failures[system] = "replay admission failed"
                continue
            try:
                cards = cards_v2.render_cards(snapshot, old, published, source_commit=source_commit or "0" * 40,
                                              outcome_blobs={m: b["outcomes"] for m, b in blobs.items()})
                outcomes = snapshot.outcomes()
                for mode, card in cards.items():
                    meta = card["meta"]
                    if source_commit is None:
                        del meta["source_commit"]
                    meta.update(provenance="draft", source_card_blob=blobs[mode]["card"], split_blob=split[1])
                    if _LOADED_BLOBS is not None:
                        meta["implementation_blobs"] = dict(_LOADED_BLOBS)
                    doc = outcomes[mode]
                    doc["meta"] = {k: v for k, v in meta.items()
                                   if k not in ("source_card_blob", "source_outcome_blob")}
                    doc["meta"]["historical_blobs"] = {m: dict(pair) for m, pair in blobs.items()}
                    doc["fluency"] = dict(card["fluency"])
                artifacts[system] = {"cards": cards, "outcomes": outcomes}
            except _ARTIFACT_ERRORS:
                failures[system] = "historical card verification failed"

    for system, (_, _, _, snapshots) in history.items():
        try:
            for path, before in snapshots.items():
                if _source(admission.HISTORY, path)[2] != before:
                    raise ValueError
        except _ARTIFACT_ERRORS:
            artifacts.pop(system, None)
            failures[system] = "historical source changed"
    if _shared_sources(shared, set_name)[:2] != (split, summary):
        raise ValueError("shared historical source changed")
    if _implementation(source_commit) != sources:
        raise ValueError("implementation changed")
    return {"provenance": "draft", "systems": artifacts, "failures": failures}
