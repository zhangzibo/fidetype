"""Draft CLI checks with generated private resources in fresh temporary directories."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

import run_draft as cli
import word_decoder_v2 as wd
from study_v2 import run_study
from test_study_v2 import resources
from test_word_decoder_v2 import assets


@pytest.fixture
def bundle(tmp_path, monkeypatch, request):
    # Read only the public registration/settings blobs. The asset fixture replaces
    # the release-file sizes and hashes with those of its generated text assets.
    def public(commit, path):
        return json.loads(subprocess.check_output(["git", "show", f"{commit}:{path}"]))

    monkeypatch.setattr(wd, "_pinned", public)
    files = dict(request.getfixturevalue("assets"))
    del files["word_lm"]
    r = request.getfixturevalue("resources")
    cache = tmp_path / "private-cache"
    # Populate a JSON cache from the generated historical fixture's exact
    # guard-tempered matrices. The CLI must recover the same ordered flags.
    reference = run_study(**r)
    rows = [{"text": "left", "score": -1, "logp_acoustic": -2,
             "char_confidences": [0, .25, .75, 1]},
            {"text": "right", "score": -2, "logp_lm": -.5}]
    cache.write_text(json.dumps({hashlib.sha1(stream.log_probs.tobytes()).hexdigest(): rows
                                 for stream in r["decoder"].streams}))
    repo, derived = r["repo_root"], r["derived_root"]
    scores = {k: r[k + "_scores_db"] for k in ("p5", "p6", "previous")}
    # Independent enumeration of the generated resources in the T15 layout.
    inputs = set(derived.rglob("*")) | set(repo.rglob("guard-*.json"))
    pins = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in inputs | set(files.values()) | set(scores.values()) | {cache} if p.is_file()}
    spec = dict(schema="weaker-noise-draft/1", set_name="t15", repo_root=str(repo),
                derived_root=str(derived), text_assets={k: str(v) for k, v in files.items()},
                nbest={"p5": str(cache)}, scores={k: str(v) for k, v in scores.items()},
                model=None, sha256=pins)
    manifest = tmp_path / "private-manifest"
    manifest.write_text(json.dumps(spec))
    return spec, manifest, tmp_path / "generated-draft", reference


def arguments(manifest, dest):
    return ["--manifest", str(manifest), "--destination", str(dest)]


def test_round_trip(bundle, capsys):
    _, manifest, dest, reference = bundle
    assert cli.main(arguments(manifest, dest)) == 0
    summary = json.loads((dest / "draft-manifest.json").read_bytes())
    assert summary["provenance"] == "draft" and len(summary["systems"]) == 2
    assert summary["failures"] == reference["failures"] and len(summary["files"]) == 8
    assert set(summary["files"]) == {p.name for p in dest.iterdir()} - {"draft-manifest.json"}
    for name in summary["files"]:
        doc = json.loads((dest / name).read_bytes())
        kind = "cards" if name.endswith("signal-card.json") else "outcomes"
        assert doc == reference["systems"][doc["system"]][kind][doc["fluency"]["mode"]]
    assert cli.main(arguments(manifest, dest)) == 2
    assert capsys.readouterr().err == "Draft request failed.\n"


@pytest.mark.parametrize("problem", ["drift", "missing pin", "publication", "unsafe destination", "mask"])
def test_refusal_before_builder(bundle, problem, monkeypatch, capsys):
    spec, manifest, dest, _ = bundle
    if problem == "drift":
        Path(spec["scores"]["p6"]).write_bytes(b"changed")
    elif problem == "missing pin":
        del spec["sha256"][next(p for p in spec["sha256"] if p.endswith("sessions.json"))]
    elif problem == "publication":
        spec["schema"] = "measured"
    elif problem == "unsafe destination":
        dest = Path(spec["repo_root"]) / "published-draft"
    else:
        monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    manifest.write_text(json.dumps(spec))
    monkeypatch.setattr(wd, "build_word_decoder", lambda *a, **k: pytest.fail("loaded decoder"))
    assert cli.main(arguments(manifest, dest)) == 2
    assert not dest.exists() and capsys.readouterr().err == "Draft request failed.\n"


@pytest.mark.parametrize("raw", [b"\x80\x04N.", b'{"bad":[]}', b"[]",
                                 ('{"%s":[],"%s":[]}' % ("ab"*20, "ab"*20)).encode(),
                                 ('{"%s":[{"score":NaN}]}' % ("ab"*20)).encode()])
def test_json_cache_rejects_invalid_bytes(tmp_path, raw):
    cache = tmp_path / "generated"
    cache.write_bytes(raw)
    with pytest.raises(ValueError):
        cli._nbest(cache, hashlib.sha256(raw).hexdigest())


def test_json_cache_binary_keys(tmp_path):
    raw = json.dumps({"ab"*20: [{"score": -1, "text": "generated"}]}).encode()
    cache = tmp_path / "generated"
    cache.write_bytes(raw)
    assert cli._nbest(cache, hashlib.sha256(raw).hexdigest()) == {
        bytes.fromhex("ab"*20): [{"score": -1, "text": "generated"}]}


def test_hashed_invalid_unused_row(bundle, capsys):
    spec, manifest, dest, _ = bundle
    cache = Path(spec["nbest"]["p5"])
    raw = ('{"%s":[{"text":"private-marker","score":1e999}]}' % ("ab" * 20)).encode()
    cache.write_bytes(raw)
    spec["sha256"][str(cache)] = hashlib.sha256(raw).hexdigest()
    manifest.write_text(json.dumps(spec))
    assert cli.main(arguments(manifest, dest)) == 2
    assert not dest.exists() and capsys.readouterr().err == "Draft request failed.\n"


def test_input_changed_after_study(bundle, monkeypatch, capsys):
    import pipeline_v2

    spec, manifest, dest, _ = bundle
    run = pipeline_v2.run_pipeline

    def changed(*args, **kwargs):
        report = run(*args, **kwargs)
        Path(spec["nbest"]["p5"]).write_bytes(b"changed")
        return report

    monkeypatch.setattr(pipeline_v2, "run_pipeline", changed)
    assert cli.main(arguments(manifest, dest)) == 2
    assert not dest.exists() and capsys.readouterr().err == "Draft request failed.\n"


@pytest.mark.parametrize("case", ["missing", "missing pinned", "wrong digest", "late file",
                                  "changed after replay", "wrong digest and changed historical card"])
def test_guard_failure_preserves_siblings(bundle, monkeypatch, case):
    import pipeline_v2
    import output_v2

    spec, manifest, dest, reference = bundle
    system = "p15-06-B1_rescore_G" if case == "missing" else "p15-05-B0_rescore"
    suffix = "guard-B1_rescore_G.json" if case == "missing" else "guard-t15-B0_rescore.json"
    path = Path(next(key for key in spec["sha256"] if key.endswith(suffix)))
    unavailable = case in ("missing", "missing pinned", "late file")
    if unavailable:
        raw = path.read_bytes()
        path.unlink()
        if case != "missing pinned":
            del spec["sha256"][str(path)]
        if case == "late file":
            builder = wd.build_word_decoder

            def appeared(*args, **kwargs):
                path.write_bytes(raw)
                return builder(*args, **kwargs)

            monkeypatch.setattr(wd, "build_word_decoder", appeared)
    elif case in ("wrong digest", "wrong digest and changed historical card"):
        spec["sha256"][str(path)] = "0" * 64
        if case == "wrong digest and changed historical card":
            card, = Path(spec["repo_root"]).rglob(f"*--{system}--llm.signal-card.json")
            card.write_bytes(b"generated-private-marker")
    else:
        run = pipeline_v2.run_pipeline

        def changed(*args, **kwargs):
            report = run(*args, **kwargs)
            path.write_bytes(b"changed")
            return report

        monkeypatch.setattr(pipeline_v2, "run_pipeline", changed)
    expected = reference
    expected["systems"].pop(system, None)
    expected["failures"][system] = "guard loading failed" if unavailable else "guard identity mismatch"
    if case == "wrong digest and changed historical card":
        expected["failures"][system] = "historical source unavailable or mismatched"
    received = []
    writer = output_v2.write_draft

    def checked(name, report, *, destination):
        received.append(report)
        return writer(name, report, destination=destination)

    monkeypatch.setattr(output_v2, "write_draft", checked)
    manifest.write_text(json.dumps(spec))
    assert cli.main(arguments(manifest, dest)) == 0 and received == [expected]
    summary = json.loads((dest / "draft-manifest.json").read_bytes())
    assert summary["failures"] == expected["failures"]
    assert summary["systems"] == sorted(expected["systems"])


@pytest.mark.parametrize("case", ["unregistered model", "registered fixture", "unpinned present guard"])
def test_input_identity_before_decoder(bundle, monkeypatch, case):
    import fluency_v2

    spec, manifest, dest, _ = bundle
    if case == "unpinned present guard":
        del spec["sha256"][next(p for p in spec["sha256"] if p.endswith("guard-B1_rescore_G.json"))]
    else:
        model = manifest.with_name("generated-model")
        model.write_bytes(b"fixture")
        digest = hashlib.sha256(model.read_bytes()).hexdigest()
        spec["model"] = str(model)
        spec["sha256"][str(model)] = digest
        if case == "registered fixture":
            monkeypatch.setattr(fluency_v2, "MODEL_SHA256", digest)
    manifest.write_text(json.dumps(spec))
    if case == "registered fixture":
        assert cli.main(arguments(manifest, dest)) == 0
    else:
        monkeypatch.setattr(wd, "build_word_decoder", lambda *a, **k: pytest.fail("loaded decoder"))
        assert cli.main(arguments(manifest, dest)) == 2 and not dest.exists()


def test_isolated_script_rejects_unknown_option(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-B", cli.__file__,
                             *arguments(tmp_path / "private-marker", tmp_path / "target-draft"),
                             "--publish"], capture_output=True)
    assert result.returncode == 2 and result.stdout == b""
    assert result.stderr.splitlines() == [b"Draft request failed."]
