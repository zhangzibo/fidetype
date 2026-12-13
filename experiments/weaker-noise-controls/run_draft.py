"""Offline draft entry point. All input locations come from one private manifest."""

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory


def _require(ok):
    if not ok:
        raise ValueError("invalid draft inputs")


def _unique(pairs):
    obj = dict(pairs)
    _require(len(pairs) == len(obj))
    return obj


def _json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                      parse_constant=lambda _: _require(False))


def _path(value):
    _require(type(value) is str)
    path = Path(value)
    _require(path.is_absolute() and ".." not in path.parts and not path.as_posix().startswith("//"))
    if os.name == "nt":
        import ctypes
        _require(ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in (2, 3, 6))
    resolved = path.resolve(strict=True)
    _require(not resolved.as_posix().startswith("//"))
    if os.name == "nt":
        _require(ctypes.windll.kernel32.GetDriveTypeW(resolved.anchor) in (2, 3, 6))
    return path


def _roles(mapping, required, optional=()):
    _require(type(mapping) is dict and set(required) <= mapping.keys() <= set(required) | set(optional))
    return {role: _path(value) for role, value in mapping.items()}


def _study_files(name, derived):
    from inputs_v2 import T12, _locations

    if name == "t12":
        directory = derived / T12
        archive, metadata = directory / "logprobs.npz", "logprobs-meta.json"
    else:
        directory, archive = _locations(name, derived)
        metadata = "sessions.json"
    return {directory / metadata, directory / "texts.json", archive}


def _verify(paths, hashes):
    _require(paths == hashes.keys())
    for path in paths:
        source = _path(str(path))
        _require(source.is_file())
        with source.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        _require(digest == hashes[path])


def _nbest(path, digest):
    raw = path.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == digest)
    obj = _json(raw)
    _require(type(obj) is dict and all(re.fullmatch("[0-9a-f]{40}", key) for key in obj))
    # run_study validates every row, including unused and shadowed entries.
    return {bytes.fromhex(key): rows for key, rows in obj.items()}


def _guard_bytes(path, digest):
    try:
        raw = _path(str(path)).read_bytes()
    except (OSError, ValueError):
        return None, "guard loading failed"
    if hashlib.sha256(raw).hexdigest() != digest:
        return None, "guard identity mismatch"
    return raw, None


@contextlib.contextmanager
def _guard_snapshot(name, sources, hashes):
    from guards_v2 import _sources

    # Only verified bytes reach the historical loader. An absent guard's
    # snapshot path stays absent even if a file appears at its original path.
    with TemporaryDirectory() as directory:
        repo = Path(directory) / "repo"
        derived = Path(directory) / "derived"
        copies = _sources(name, repo, derived)
        excluded = {}
        for system, (_, path) in sources.items():
            if path not in hashes:
                excluded[system] = "guard loading failed"
                continue
            raw, failure = _guard_bytes(path, hashes[path])
            if failure:
                excluded[system] = failure
                continue
            target = copies[system][1]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        yield repo, derived, excluded


def _run(manifest, destination):
    from admission import ROOT, SETS
    from output_v2 import _destination, write_draft
    from decoder_v2 import FrozenDecoderPipeline
    from fluency_v2 import FrozenFluency, MODEL_SHA256
    from guards_v2 import _sources, build_guards
    from inputs_v2 import load_inputs
    from nbest_v2 import prepare_nbest_caches
    from pipeline_v2 import run_pipeline
    from word_decoder_v2 import build_word_decoder

    dest = _destination(destination)
    _require(not os.path.lexists(dest))
    source = _path(manifest)
    _require(source.is_file())
    spec = _json(source.read_bytes())
    _require(type(spec) is dict and spec.keys() == {
        "schema", "set_name", "repo_root", "derived_root", "text_assets", "nbest",
        "scores", "model", "sha256"})
    _require(spec["schema"] == "weaker-noise-draft/1" and spec["set_name"] in SETS)
    name = spec["set_name"]
    repo, derived = _path(spec["repo_root"]), _path(spec["derived_root"])
    _require(repo.resolve() == ROOT.resolve() and derived.is_dir())
    roles = {"lexicon", "word_counts", "char_lm"}
    if name == "t12":
        roles.add("word_lm")
    assets = _roles(spec["text_assets"], roles)
    caches = _roles(spec["nbest"], {"p5"}, {"p6", "previous"})
    scores = _roles(spec["scores"], {"p5", "p6"}, {"previous"})
    model = None if spec["model"] is None else _path(spec["model"])
    private = set(assets.values()) | set(caches.values()) | set(scores.values())
    if model is not None:
        private.add(model)
    pins = spec["sha256"]
    _require(type(pins) is dict and all(type(v) is str and re.fullmatch("[0-9a-f]{64}", v)
                                        for v in pins.values()))
    hashes = {Path(key): digest for key, digest in pins.items()}
    _require(len(hashes) == len(pins))
    if model is not None:
        _require(hashes.get(model) == MODEL_SHA256)
    sources = _sources(name, repo, derived)
    guard_paths = {path for _, path in sources.values()}
    shared = private | _study_files(name, derived)
    _require(not shared & guard_paths and hashes.keys() <= shared | guard_paths)
    _require(all(not os.path.lexists(path) for path in guard_paths - hashes.keys()))
    shared_hashes = {path: hashes[path] for path in shared}
    _verify(shared, shared_hashes)
    decoded = {role: _nbest(path, hashes[path]) for role, path in caches.items()}
    checked = prepare_nbest_caches(decoded["p5"], p6_cache=decoded.get("p6"), previous=decoded.get("previous"))
    held = load_inputs(name, derived_root=derived)
    scorer = FrozenFluency.from_databases(scores["p5"], scores["p6"], previous=scores.get("previous"),
                                         model_path=model)
    with _guard_snapshot(name, sources, hashes) as (guard_repo, guard_derived, excluded):
        setup = build_word_decoder(name, files=assets)
        pipe = FrozenDecoderPipeline(name, **setup, scorer=scorer, **checked)
        guards, failures = build_guards(name, pipe, repo_root=guard_repo, derived_root=guard_derived)
        failures.update(excluded)
    report = run_pipeline(name, held.trial_ids, held.signals, held.truths, guards, scorer.table)
    _verify(private | _study_files(name, derived), shared_hashes)
    for system in guards:
        path = sources[system][1]
        _, reason = _guard_bytes(path, hashes[path])
        if reason:
            failures[system] = reason
            report["systems"].pop(system, None)
    for system, reason in failures.items():
        if report["failures"].get(system) in (None, "missing guard"):
            report["failures"][system] = reason
    write_draft(name, report, destination=dest)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid draft arguments")


def main(argv=None):
    parser = _Parser(prog="run_draft", allow_abbrev=False)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--destination", required=True)
    try:
        args = parser.parse_args(argv)
        _require(all(os.environ.get(key) == value for key, value in (
            ("OMP_NUM_THREADS", "1"), ("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"))))
        with contextlib.ExitStack() as stack:
            # A partial Git checkout must fail locally if a pinned blob is absent.
            for key, value in (("GIT_NO_LAZY_FETCH", "1"), ("GIT_ALLOW_PROTOCOL", "")):
                if key in os.environ:
                    stack.callback(os.environ.__setitem__, key, os.environ[key])
                else:
                    stack.callback(os.environ.pop, key, None)
                os.environ[key] = value
            quiet = stack.enter_context(open(os.devnull, "w"))
            # Mute native backends and child processes as well as Python streams.
            for fd in (1, 2):
                saved = os.dup(fd)
                stack.callback(os.close, saved)
                stack.callback(os.dup2, saved, fd)
                os.dup2(quiet.fileno(), fd)
            stack.enter_context(contextlib.redirect_stdout(quiet))
            stack.enter_context(contextlib.redirect_stderr(quiet))
            _run(args.manifest, args.destination)
    except Exception:
        print("Draft request failed.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
