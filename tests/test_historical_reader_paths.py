"""Historical reader defaults and replay entry with generated local inputs."""
import ast
import hashlib
import importlib.util
import json
import os
import pickle
import runpy
import shutil
from pathlib import Path, PureWindowsPath
import sys
from types import SimpleNamespace

import pytest

from fidetype.decoders._paths import data_directory


EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
ROUNDED_SUFFIX = "benchmark/submissions/b2t25-published-commit/streams"


def declarations(script, names, **inputs):
    path = EXPERIMENTS / script
    body = []
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            body.append(node)
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            body.append(node)
    scope = dict(Path=Path, hashlib=hashlib, os=os, sys=sys,
                 data_directory=data_directory, **inputs)
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return scope


def test_historical_benchmark_readers(tmp_path, monkeypatch):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    for setting in ("", str(tmp_path / "custom root")):
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
        root = Path(setting) if setting else home / "bci-data"
        check = declarations("2026-11-21-p6-10-overlap-check/retro_check.py", {"SUBS"})
        assert check["SUBS"] == root / "derived/p6-02b-v02-entries/submissions"

        helper = SimpleNamespace(t15_keys=lambda path, sessions, part: (path, sessions, part),
                                 t15_durations=lambda keys: keys)
        analysis = declarations("2026-11-24-p14-63-multi-commit-decision/analyse.py",
                                {"DER", "durations"}, REPO=tmp_path, json=json,
                                load_module=lambda name, path: helper)
        derived = root / "derived"
        sessions = derived / "m4-01-02-lookahead/sessions.json"
        sessions.parent.mkdir(parents=True)
        sessions.write_text('["fixture"]', encoding="utf-8")
        logits = derived / "m4-13/logprobs-m4-13-long0-val_eval.npz"
        assert analysis["durations"]() == (logits, ["fixture"], "val_eval")
        assert helper.DER == derived


@pytest.mark.parametrize("setting", [None, "", "override"])
def test_historical_reader_defaults(tmp_path, monkeypatch, setting):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    root = home / "bci-data"
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    elif setting == "":
        monkeypatch.setenv("FIDETYPE_BCI_DATA", "")
    else:
        root = tmp_path / "configured root"
        monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setattr(sys, "argv", ["summary"])

    drift = declarations("2026-11-16-p5-09-drift-spread/synth.py", {"PILOT", "GATED"})
    assert drift["PILOT"] == root / "derived/f1-e2-pilot/replay/frozen"
    assert drift["GATED"] == root / "derived/f1-e2-pilot-gated/replay/frozen"

    archived = json.loads((EXPERIMENTS / "2026-11-13-m4-06-real-replay/config.json").read_text(encoding="utf-8"))
    explicit_peer = PureWindowsPath("X:/", "Users", "fixture", "bci-data", ROUNDED_SUFFIX)
    replay = declarations("2026-11-13-m4-06-real-replay/run.py", {"rounded_streams_path", "ROUNDED", "DER",
                          "DER_OUT", "STREAMS"}, CONFIG=archived)
    assert replay["DER"] == replay["DER_OUT"] == root / "derived/m4-06-real-replay"
    assert replay["STREAMS"] == replay["DER"] / "streams"
    assert replay["ROUNDED"] == root / ROUNDED_SUFFIX
    for explicit in ("relative/streams", str(tmp_path / "custom"), str(explicit_peer), explicit_peer.as_posix()):
        assert replay["rounded_streams_path"](explicit) == Path(explicit)

    qc = declarations("2026-11-08-m1a-data/summarize_cache.py", {"cache_path", "CACHE"})
    assert qc["CACHE"] == root / "cache/spanishbcbl/v1"
    assert qc["cache_path"](["relative/cache"]) == Path("relative/cache")


@pytest.mark.parametrize("setting", [None, "", "relative [root]", "~/custom root", "absolute"])
def test_offer_recheck_paths(tmp_path, monkeypatch, setting):
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(tmp_path / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)

    folder = "2026-11-21-p5-31-offer-control"
    kt = declarations(f"{folder}/recheck_kt.py", {"PRE", "DATA"})
    assert kt["PRE"] == root / "pretrained/kt-semg-lda"
    assert kt["DATA"] == root / "raw/kt-semg"
    script = f"{folder}/recheck_willett.py"
    assert declarations(script, {"DER"})["DER"] == root / "derived"

    # Evaluate only the cache default against a private mapping, never the native priority call.
    tree = ast.parse((EXPERIMENTS / script).read_bytes())
    default, = [node for node in tree.body if isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and ast.unparse(node.value.func) == "os.environ.setdefault"]
    code = compile(ast.Module(body=[default], type_ignores=[]), script, "exec")
    key = "FIDETYPE_PRETRAINED_DIR"
    for env in ({}, {key: ""}, {key: "explicit cache"}):
        expected = env.get(key, str(root / "pretrained"))
        exec(code, {"os": SimpleNamespace(environ=env), "data_directory": data_directory})
        assert env == {key: expected}


@pytest.mark.parametrize("setting", [None, "", "relative [root]", "~/custom root", "absolute"])
def test_lm_beam_and_sanity_paths(tmp_path, monkeypatch, setting):
    """Check shared inputs and local outputs without running the builder or either analysis."""
    monkeypatch.chdir(tmp_path)
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(tmp_path / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)

    checkout = tmp_path / "generated checkout" / "experiments"
    beam = "2026-11-08-lm-beam/"
    build = declarations(beam + "build_lms.py", {"DATA", "CORPORA", "OUT", "LOGS", "SIDECARS"})
    sim = beam + "run_sim_benchmark.py"
    benchmark = declarations(sim, {"LM_DIR", "HERE", "OUT"}, __file__=str(checkout / sim))
    run = "2026-11-08-m1-sanity/run.py"
    sanity = declarations(run, {"CACHE", "RAW_ROOT", "OUT"}, __file__=str(checkout / run))
    assert build["DATA"] == root
    assert build["CORPORA"] == root / "corpora/tatoeba"
    assert build["OUT"] == benchmark["LM_DIR"] == root / "lm"
    assert build["SIDECARS"] == sanity["CACHE"] == root / "cache/spanishbcbl/v1"
    assert sanity["RAW_ROOT"] == root / "SpanishBCBL"
    assert build["LOGS"] == sanity["RAW_ROOT"] / "MEG/logs"
    assert benchmark["OUT"] == (checkout / sim).parent / "results"
    assert sanity["OUT"] == (checkout / run).parent / "results"
    assert not root.exists() and not checkout.exists()


@pytest.mark.parametrize("setting", [None, "", "configured root", "~/custom root"])
def test_m1c_summary_paths(tmp_path, monkeypatch, setting):
    import argparse

    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)
    parse = declarations("2026-11-08-m1c-decoder-aux/summarize.py", {"summary_args"},
                         argparse=argparse)["summary_args"]
    names = ["generated-a", "generated-b"]
    assert parse(names) == (root / "runs", root / "streams", names)
    for explicit in (tmp_path / "custom root", Path("relative root")):
        args = [names[0], "--data-root", str(explicit), names[1]]
        assert parse(args) == (explicit / "runs", explicit / "streams", names)


@pytest.mark.parametrize("setting", [None, "", "relative [root]", "~/custom root", "absolute"])
def test_historical_stream_analysis_paths(tmp_path, monkeypatch, setting):
    """Only evaluate assignments, before either analysis can open data or write results."""
    monkeypatch.chdir(tmp_path)
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    if setting == "absolute":
        setting = str(tmp_path / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)

    check = "2026-11-09-m1-15-sentence-context/ewpm_check.py"
    for args, run, output in [([], "r1", "ewpm"), (["r2"], "r2", "ewpm"),
                              (["full-r1", "custom output"], "full-r1", "custom output")]:
        monkeypatch.setattr(sys, "argv", [check, *args])
        paths = declarations(check, {"RUN", "OUTDIR", "ROOT"})
        assert paths["ROOT"] == root / "streams" / f"m1-15-sentence-context-{run}"
        assert paths["OUTDIR"] == output

    analysis = "2026-11-11-m1-09-async-full/analysis/analyse.py"
    source = tmp_path / "checkout" / "experiments" / analysis
    paths = declarations(analysis, {"S", "CACHE", "OUT"}, __file__=str(source))
    assert paths["S"] == root / "streams"
    assert paths["CACHE"] == root / "cache/spanishbcbl/v1"
    assert paths["OUT"] == source.parent
    assert not root.exists()


@pytest.mark.parametrize("script", ["analyse.py", "extra.py", "leak.py"])
@pytest.mark.parametrize("setting", [None, "", "configured [root]", "~/custom root", "explicit"])
def test_sentence_context_reader_paths(tmp_path, monkeypatch, script, setting):
    """Evaluate only path declarations. The historical scripts run their analyses at module scope."""
    import argparse
    import glob

    monkeypatch.chdir(tmp_path)
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    argv = [script]
    root = home / "bci-data"
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    elif setting == "explicit":
        monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path / "ignored"))
        root = Path("explicit [root]")
        argv.extend(["--data-root", str(root)])
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
        if setting:
            root = home / "custom root" if setting.startswith("~") else Path(setting)
    monkeypatch.setattr(sys, "argv", argv)

    relative = "2026-11-09-m1-15-sentence-context/analysis/" + script
    checkout = tmp_path / "generated checkout"
    source = checkout / "experiments" / relative
    names = {"data_root", "_OUT", "_SRC", "_DATA", "_CACHE_GLOB", "_STREAMS", "_BLOCKLIST", "_CORPUS"}
    paths = declarations(relative, names, __file__=str(source), __name__="__main__", argparse=argparse, glob=glob)
    assert paths["_OUT"] == source.parent
    assert paths["_SRC"] == checkout / "src"
    assert paths["_DATA"] == root
    assert paths["data_root"](["--data-root", str(tmp_path / "absolute")]) == tmp_path / "absolute"

    cache = root / "cache/spanishbcbl/v1"
    for folder in ("S01", "other"):
        (cache / folder).mkdir(parents=True)
        (cache / folder / "block.json").touch()
    assert list(map(Path, glob.glob(paths["_CACHE_GLOB"]))) == [cache / "S01/block.json"]
    if script == "leak.py":
        assert paths["_BLOCKLIST"] == root / "lm/spanishbcbl_blocklist.txt"
        assert paths["_CORPUS"] == root / "corpora/tatoeba/spa_sentences.tsv.bz2"
    else:
        assert paths["_STREAMS"] == root / "streams"


@pytest.mark.parametrize("setting", [None, "", "relative [root]", "~/custom root", "absolute"])
def test_paper1_analysis_paths(tmp_path, monkeypatch, setting):
    """Evaluate declarations only, without importing analyses or creating their caches."""
    import inspect

    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(tmp_path)
    if setting == "absolute":
        setting = str(tmp_path / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)

    r1 = "2026-11-12-paper1-r1-analyses/"
    r3 = "2026-11-12-paper1-r3-analyses/"
    r4 = "2026-11-12-paper1-r4-analyses/"
    common = declarations(r1 + "common.py", {"CACHE", "meg_ctx"})
    assert common["CACHE"] == root / "cache/paper1-r1"
    meg = inspect.signature(common["meg_ctx"])
    assert meg.parameters["root"].default == str(root / "streams/m1-09-r4b-full-medium")
    assert meg.bind(root="custom streams").arguments["root"] == "custom streams"
    assert declarations(r1 + "leakage/run.py", {"LM"})["LM"] == root / "lm"
    user = declarations(r1 + "user-model/run.py", {"LM", "CORPUS"})
    assert user["LM"] == root / "lm"
    assert user["CORPUS"] == root / "corpora/tatoeba"

    streams = declarations(r3 + "meg-seeds/run.py", {"STREAMS"})["STREAMS"]
    assert streams == {i: str(root / "streams" / ("m1-09-r4b-full-medium" + suffix))
                       for i, suffix in enumerate(("", "-s1", "-s2"))}
    cache3 = declarations(r3 + "common3.py", {"CACHE3"})["CACHE3"]
    assert cache3 == root / "cache/paper1-r3"
    caches = declarations(r4 + "common4.py", {"CACHE4", "TAB3", "TAB4"}, K=SimpleNamespace(CACHE3=cache3))
    assert caches["CACHE4"] == root / "cache/paper1-r4"
    assert caches["TAB3"] == cache3 / "splits"
    assert caches["TAB4"] == caches["CACHE4"] / "splits"
    tables = declarations(r4 + "split-tables/run.py", {"TAB"}, Q=SimpleNamespace(CACHE4=caches["CACHE4"]))
    assert tables["TAB"] == caches["TAB4"]
    assert not root.exists()


@pytest.mark.parametrize("setting", [None, "", "relative [root]", "~/custom root", "absolute"])
def test_audit_intent_and_cache_paths(tmp_path, monkeypatch, setting):
    """Evaluate only path assignments. None of these scripts needs to run."""
    home = tmp_path / "generated home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.chdir(tmp_path)
    if setting == "absolute":
        setting = str(tmp_path / "configured root")
    if setting is None:
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)
    else:
        monkeypatch.setenv("FIDETYPE_BCI_DATA", setting)
    root = home / "bci-data"
    if setting:
        root = home / "custom root" if setting.startswith("~") else Path(setting)

    t15 = "2026-11-17-t15-split-audit/"
    shared = {"DATA_ROOT", "PKL", "H5", "OUT"}
    audit = declarations(t15 + "audit.py", shared | {"DER", "R4_SPLITS"})
    match = declarations(t15 + "match.py", shared)
    assert audit["PKL"] == match["PKL"] == root / "brain-to-text-25/t15_copyTask.pkl"
    assert audit["H5"] == match["H5"] == root / "brain-to-text-25/neural/extracted/hdf5_data_final"
    assert audit["DER"] == root / "derived"
    assert audit["OUT"] == match["OUT"] == root / "derived/t15-split-audit"
    assert audit["R4_SPLITS"] == root / "cache/paper1-r4/splits-b2t-200.json"

    intent = declarations("2026-11-13-p12-intent-events/eval_intents.py",
                          {"DATA_ROOT", "CACHE", "RUNS", "CTRL"})
    assert intent["CACHE"] == root / "cache/toronto-semg/v1"
    assert intent["RUNS"] == root / "runs/emg-toronto"
    assert intent["CTRL"] == root / "runs/p12-intent"
    scan = declarations("2026-11-13-m2-18-empty-commits/scan_caches.py", {"DATA_ROOT", "CACHES"})
    assert scan["CACHES"] == [root / "cache/paper1-r3", root / "cache/paper1-r4"]
    assert not root.exists()


def test_replay_entry_cache_isolation(tmp_path, monkeypatch):
    replay = tmp_path / "experiments/2026-11-13-m4-06-real-replay"
    common = replay.parent / "2026-11-12-paper1-r1-analyses"
    for directory, name in ((replay, "run.py"), (common, "common.py")):
        directory.mkdir(parents=True)
        shutil.copyfile(EXPERIMENTS / directory.name / name, directory / name)
    # run.py loads the shared publication helper (22be0b11), which loads the atomic replace helper.
    shutil.copyfile(EXPERIMENTS / "_publication.py", replay.parent / "_publication.py")
    atomic = tmp_path / "src/fidetype/utils/atomic.py"
    atomic.parent.mkdir(parents=True)
    shutil.copyfile(EXPERIMENTS.parent / "src/fidetype/utils/atomic.py", atomic)
    explicit = PureWindowsPath("D:/", "Users", "fixture", "bci-data", ROUNDED_SUFFIX).as_posix()
    (replay / "config.json").write_text(json.dumps({"rounded_streams": explicit}), encoding="utf-8")
    root = tmp_path / "data"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setitem(sys.modules, "common", None)
    del sys.modules["common"]  # Import the scratch copy and restore prior state at teardown.
    # Protect the host even if import-time mkdir or stale cache reads return.
    mkdir = Path.mkdir
    read_bytes = Path.read_bytes

    def local_mkdir(path, *args, **kwargs):
        assert path == tmp_path or tmp_path in path.parents
        return mkdir(path, *args, **kwargs)

    def local_bytes(path):
        assert tmp_path in path.parents
        return read_bytes(path)

    monkeypatch.setattr(Path, "mkdir", local_mkdir)
    monkeypatch.setattr(Path, "read_bytes", local_bytes)
    out = tmp_path / "generated-output"
    script = replay / "run.py"
    monkeypatch.setattr(sys, "argv", [str(script), "tables", "--out", str(out)])
    # The real tables entry reaches its first generated input without constructing a decoder.
    with pytest.raises(FileNotFoundError) as error:
        runpy.run_path(str(script), run_name="__main__")
    assert Path(error.value.filename) == out / "fit.json"
    shared = root / "cache/paper1-r1"
    assert not shared.exists()

    spec = importlib.util.spec_from_file_location("generated_replay", script)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    assert reader.ROUNDED == Path(explicit)
    filename = "decode-b2t-words-main.pkl"
    private = root / "derived/m4-06-real-replay/cache"
    for directory, marker in ((shared, "foreign"), (private, "expected")):
        directory.mkdir(parents=True)
        (directory / filename).write_bytes(pickle.dumps({marker: 1}))

    # Replace only the data/decoder backend. Keep b2t_ctx and DiskCachedDecoder real.
    fake = SimpleNamespace(
        load_json=lambda name: {"speech_rate_125k": {"chars_per_min": 20}} if name == "prep.json"
        else {"best": dict(lm_weight=1, edit_penalty=1, word_bonus=1)},
        load_trials=lambda: [], split=lambda trials: ([], []),
        Decoders=lambda *_: SimpleNamespace(words_fn=lambda stream: None),
        CONFIG={"gaze_chars_per_min": 20},
    )
    monkeypatch.setattr(reader.C, "load_module", lambda *_: fake)
    observed = []
    monkeypatch.setattr(reader, "stage_fit", lambda ctx: observed.append(ctx.cd))
    reader.main(["fit", "--out", str(out)])
    reader.init_replay_worker()
    for cache in [*observed, reader._W["ctx"].cached[0]]:
        assert cache.path == private / filename
        assert cache.d == {"expected": 1}
    assert len(observed) == 1

    # An entry computed before another writer damaged the cache must stay pending.
    cache = observed[0]
    cache(SimpleNamespace(log_probs=[[0.0]], meta={}))
    damaged = b"!"
    path = private / filename
    path.write_bytes(damaged)
    with pytest.raises(pickle.UnpicklingError):
        cache.save()
    assert path.read_bytes() == damaged
    assert cache.new == 1

    monkeypatch.setattr(reader, "stage_fit", lambda ctx: pytest.fail("fit started with a damaged cache"))
    with pytest.raises(pickle.UnpicklingError):
        reader.main(["fit", "--out", str(out)])
    with pytest.raises(pickle.UnpicklingError):
        reader.init_replay_worker()
    assert path.read_bytes() == damaged

    # Historical callers using the shared cache can still recover from a bad entry file.
    (shared / filename).write_bytes(damaged)
    assert reader.C.b2t_ctx().cached[0].d == {}
