"""Generated final checkpoint, texts, phonemes, frame archives and public draw entry."""
import itertools
import json
import shutil
import sqlite3
import string
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw_holdout as D


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    root = tmp_path / "derived"
    own, source = root / "t15-calho", root / "m4-01-02-lookahead"
    source.mkdir(parents=True)
    monkeypatch.setattr(D.H, "DERIVED_ROOT", root)
    monkeypatch.setattr(D.trainer, "REGISTERED", (260, 260, 250, 30, 1))
    monkeypatch.setattr(D, "COUNTS", (10, 30, 12))
    names = ("".join(t) for t in itertools.product(string.ascii_lowercase, repeat=3))
    held = list(itertools.islice((w for w in names if D.H.group_u(w) < D.H.Q), 260))
    parts = {"train": held, "val_select": ["select " + c for c in string.ascii_lowercase[:15]] * 2,
             "val_eval": ["test " + c for c in string.ascii_lowercase[:9]] + ["test a"] * 3}
    (source / "sessions.json").write_text('["s"]')
    (source / "texts.json").write_text(json.dumps({"s": parts}))
    arrays = {}
    for p, ts in parts.items():
        arrays[p + "_n"] = len(ts)
        arrays[p + "_known"] = np.ones(len(ts), bool)
        for i in range(len(ts)):
            arrays[f"{p}_X{i}"] = np.zeros((14, 512), np.float16)
            arrays[f"{p}_ph{i}"] = np.array([2])
    np.savez_compressed(source / "s.npz", **arrays)
    assert D.H.main(["write", "--derived", str(source), "--out", str(own), "--tune-labels"]) == 0
    split = D.sha(own / "split.json")
    final = own / "runs" / D.trainer.RUN / "latest.pt"
    final.parent.mkdir(parents=True)
    final.write_bytes(b"generated checkpoint")
    checkpoint = D.sha(final)
    with sqlite3.connect(own / "training-clock.sqlite") as db:
        db.execute("CREATE TABLE checkpoints (digest, run, split, step)")
        db.execute("INSERT INTO checkpoints VALUES (?,?,?,?)", (checkpoint, D.trainer.RUN, split, D.trainer.STEPS))
        db.execute("CREATE TABLE launches (split, outcome)")
        db.execute("INSERT INTO launches VALUES (?, 'done')", (split,))
    monkeypatch.setattr(D, "pipeline_assets", lambda: {"generated": "asset-id"})
    def fitted():
        return dict(checkpoint="holdout", n_tune=250, frame_temperature=1.234, tau=0.04,
                    fluent_logp_per_word=-2.0, llm_weight=1.0, max_variants=16, demote_margin=1.0)
    monkeypatch.setattr(D.F, "fit_tune", fitted)
    assert D.main(["--prepare-fit"]) == 0
    cal = json.loads((own / "split.json").read_bytes())["calibration_holdout"]
    keys = [f"s|{p}|{i}" for p in ("val_select", "val_eval") for i in range(len(parts[p]))]
    folder = own / "draw-inputs"
    receipt = dict(generation="a" * 32, code_sha256=D.archive_code_id(), archives={})
    trial_hashes = {}
    for key in cal + keys:
        _, part, i = key.split("|")
        trial_hashes[key] = D.trial_digest(key, parts[part][int(i)], arrays[f"{part}_ph{i}"], arrays[f"{part}_X{i}"])
    receipt["trials_sha256"] = D.content_sha(trial_hashes)
    base = folder / "archives" / receipt["generation"]
    base.mkdir(parents=True)
    for name, cp, required in (("reference", D.F.D.REFERENCE_SHA256, keys), ("holdout", checkpoint, cal + keys)):
        x = np.zeros((1, len(D.B.VOCAB)), np.float32)
        x[0, 2] = 3 if name == "holdout" else 4
        x -= np.logaddexp.reduce(x, axis=1)
        path = base / (name + ".npz")
        np.savez(path, split_sha256=split, checkpoint_sha256=cp, code_sha256=receipt["code_sha256"],
                 source_sha256=D.content_sha(D.H.tune_source_version(source)), **{k: x for k in required})
        path.with_suffix(".sha256").write_text(D.sha(path))
        receipt["archives"][name] = D.sha(path)
    D.H._write_json(folder / "archives.json", receipt)
    return own


def test_draw_schedule_and_resume(prepared, monkeypatch):
    seen = []
    controls = [dict(name=n, n=300, n_commit=0, allowed=15, passed=True) for n in ("uniform", "shuffled")]
    @contextmanager
    def pipeline(own, values):
        pipe = SimpleNamespace(frame_T=values["frame_temperature"])
        def run(arm, x, lang_x):
            assert arm == {"rescore": True, "rewrite": None, "ground": True}
            return lang_x is not None
        pipe.run = run
        yield pipe, lambda x, temp: x / temp
    monkeypatch.setattr(D, "pipeline", pipeline)

    def calibrate(xs, texts, **kw):
        arm, num = kw["name"].split("-")[-2:]
        k = int(num)
        seen.append((arm, k))
        assert kw["seed"] == D.H.draw_seed(arm, k)
        assert len(xs) == (40 if arm == "A" else 30)
        assert len(kw["stream_texts"]) == len(xs)
        assert kw["groups"] == [D.H.normalize_text(t) for t in texts]
        assert texts[-30:] == ["select " + c for c in string.ascii_lowercase[:15]] * 2
        assert (kw["alpha"], kw["delta"], kw["confidence"], kw["confidence_l2"],
                kw["commit_unit"], kw["null_trials"]) == (.05, .1, "learned", 1, "sentence", 300)
        assert xs[0][0, 2] - xs[0][0, 0] == pytest.approx(4 if arm == "R" else 3)
        if k == 2:
            c = D.trust.dropin.ControlResult("uniform", "generated", 300, 16, 15)
            raise D.trust.NullControlError("generated", [c])
        sheet = dict(alpha=.05, delta=.1, n_ltt=30, controls=controls, feasible=k != 5,
                     commit_threshold=.5 if k != 5 else 1.01)
        def decide(x, utterance_id):
            _, part, i = utterance_id.split("|")
            swapped = kw["decode_fn"](x)
            cm = part == "val_eval" and not swapped and k != 4
            text = ("wrong extra words" if k == 3 else "test " + "abcdefghiaaa"[int(i)]) if cm else None
            return SimpleNamespace(action="commit" if cm else "withhold", text=text, complete=True)
        return SimpleNamespace(config=SimpleNamespace(frame_temperature=D.REF["frame_temperature"] if arm=="R" else 1.234),
                               audit_log=[], sheet=SimpleNamespace(to_dict=lambda: sheet), decide=decide)
    monkeypatch.setattr(D.trust, "calibrate", calibrate)
    assert D.main([]) == 0
    assert seen == [(arm, k) for arm in "ABR" for k in range(1, 121)]
    path, = (prepared / "draws").glob("*/summary.json")
    result = json.loads(path.read_bytes())
    a, interval = result["A"], result["A"]["primary"]
    assert interval["adopted_headline"] and interval["n_draws"] == 120 and interval["B"] == 2000
    assert interval["reading_cost"]["model"] == "aac-gaze-v1"
    assert interval["statuses"] == {"above-alpha": 1, "vacuous": 1, "not-certified": 1,
                                    "certified": 116, "refused": 1}
    assert all(r["value"] == 0 for r in interval["draws"][1:5])
    assert interval["draws"][0]["value"] == pytest.approx(120 / (.28 + .5 + .6))
    assert a["null_pass"] == 119 and a["above_alpha"] == 1 and a["mean_wrong_rate"] == pytest.approx(1/120)
    assert a["draws"][0]["swapped"]["swapped_unsupported_commits"] == 0
    assert a["draws"][0]["pool_wrong_rate"] == {"train": 0, "val_select": 0}
    assert result["greedy_per"] == 0
    original = path.read_bytes()
    assert D.main([]) == 0 and len(seen) == 360 and path.read_bytes() == original
    first = path.parent / "A-1.json"
    changed = json.loads(first.read_bytes())
    changed["record"]["score"]["correct"][0] = False
    D.H._write_json(first, changed)
    with pytest.raises(ValueError, match="saved draw"):
        D.main([])


@pytest.mark.parametrize("change", ["edit-fit", "reference-fit", "checkpoint", "split", "assets", "archive",
                                    "misbound-archive", "misbound-source", "tune-labels"])
def test_refuse_stale_inputs_before_calibration(prepared, monkeypatch, change):
    folder = prepared / "draw-inputs"
    if change in ("edit-fit", "reference-fit"):
        fit = json.loads((folder / "fit.json").read_bytes())
        if change == "reference-fit":
            fit["checkpoint"] = "reference"
        else:
            fit["tau"] = 2
        digest = D.H._write_json(folder / "fit.json", fit)
        if change == "reference-fit":
            receipt = json.loads((folder / "fit-receipt.json").read_bytes())
            D.H._write_json(folder / "fit-receipt.json", dict(receipt, fit_sha256=digest))
    elif change == "checkpoint":
        (prepared / "runs" / D.trainer.RUN / "latest.pt").write_bytes(b"early")
    elif change == "split":
        with (prepared / "split.json").open("ab") as out:
            out.write(b" ")
    elif change == "archive":
        base, _ = D.archive_generation(folder)
        with (base / "reference.npz").open("ab") as out:
            out.write(b"changed")
    elif change.startswith("misbound"):
        base, receipt = D.archive_generation(folder)
        path = base / "reference.npz"
        with np.load(path, allow_pickle=False) as z:
            arrays = dict(z)
        arrays["checkpoint_sha256" if change == "misbound-archive" else "source_sha256"] = "wrong snapshot"
        np.savez(path, **arrays)
        path.with_suffix(".sha256").write_text(D.sha(path))
        receipt["archives"]["reference"] = D.sha(path)
        D.H._write_json(folder / "archives.json", receipt)
    elif change == "tune-labels":
        with (prepared / "tune-labels.json").open("ab") as out:
            out.write(b" ")
    else:
        monkeypatch.setattr(D, "pipeline_assets", lambda: {"generated": "changed"})
    monkeypatch.setattr(D.trust, "calibrate", lambda *a, **kw: pytest.fail("started calibration"))
    with pytest.raises(ValueError):
        D.main([])
    assert not (prepared / "draws").exists()


def test_one_native_grouped_calibration(prepared):
    _, pool, evaluation, frames, fit, _ = D.load_inputs(prepared.parent)
    calls = 0
    def generated(arm, x, lang_x=None):
        nonlocal calls
        calls += 1
        assert lang_x is None and arm["ground"] and arm["rescore"]
        return [dict(text="select a", score=-1.), dict(text="select b", score=-2.)]
    pipe = SimpleNamespace(frame_T=fit["frame_temperature"], run=generated)
    record = D.draw("B", 1, pool, evaluation, frames["holdout"], pipe, None)
    assert calls >= 600
    assert record["seed"] == D.H.draw_seed("B", 1) and record["ltt_groups"] < record["part_sizes"][-1]
    assert {c["name"]: c["n"] for c in record["controls"]} == {"uniform": 300, "shuffled": 300}
    assert not record["score"].get("refused") and len(record["score"]["committed"]) == len(evaluation)


def test_cluster_interval_and_wrong_commit_time():
    # The rare sentence has one wrong four-word commit. On the fixed trials
    # it is exactly at alpha, so the benchmark credits this draw.
    rows = [D.Trial(str(i), "one" if i < 19 else "two", "a", 50) for i in range(20)]
    score = dict(committed=[True]*20, correct=[True]*19 + [False], committed_words=[1]*19 + [4],
                 guarantee=dict(method="ltt", alpha=.05, delta=.1, n_cal=300))
    a = D.summarize([dict(score=score)] * 120, rows)
    expected = 60 * 19 / (20 + 19*.8 + .5 + 4*.3 + D.CorrectionRule().penalty(3))
    assert a["primary"]["value"] == pytest.approx(expected)
    assert a["sentence_cluster_interval"] == pytest.approx([0, 60 / 1.8])
    assert a["primary"]["interval"][0] > 0


def test_source_identity_refuses_stale_fit_and_isolates_resume(prepared, tmp_path, monkeypatch):
    package = Path(D.fidetype.__file__).parent
    mirror = tmp_path / "copy" / "fidetype"
    for name in ("__init__.py", "trust/calibration.py", "trust/dropin.py", "trust/grounding.py"):
        target = mirror / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package / name, target)
    monkeypatch.setattr(D.fidetype, "__file__", str(mirror / "__init__.py"))
    assert D.main(["--prepare-fit"]) == 0
    signature = D.load_inputs(prepared.parent)[-1]
    relocated = tmp_path / "relocated" / "fidetype"
    shutil.copytree(mirror, relocated)
    monkeypatch.setattr(D.fidetype, "__file__", str(relocated / "__init__.py"))
    frame_fit = relocated / "trust/calibration.py"
    frame_fit.write_bytes(frame_fit.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert D.load_inputs(prepared.parent)[-1] == signature
    # Changing only an implementation file (or adding a local module) must
    # invalidate the old fit. Refitting identical numbers must not recover an
    # old draw: its directory must be different even when fit.json is identical.
    for name in ("trust/calibration.py", "trust/grounding.py", "trust/dropin.py", "local_dependency.py"):
        old = prepared / "draws" / signature
        old.mkdir(parents=True)
        (old / "A-1.json").write_text("old record")
        with (relocated / name).open("ab") as out:
            out.write(b"\n# generated source revision\n")
        with pytest.raises(ValueError, match="stale fit"):
            D.main([])
        assert D.main(["--prepare-fit"]) == 0
        updated = D.load_inputs(prepared.parent)[-1]
        assert updated != signature and not (prepared / "draws" / updated).exists()
        signature = updated
