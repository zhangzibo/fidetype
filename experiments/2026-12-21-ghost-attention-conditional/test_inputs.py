"""Generated inputs only. Use isolated aliases even when both studies are collected."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


def _module(file):
    spec = importlib.util.spec_from_file_location("_conditional_test_" + file.stem, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inputs = _module(Path(__file__).with_name("inputs.py"))
folds = _module(inputs.PARENT / "scoring.py")._folds


def _row(i):
    go = 720 if i < 53 else 719
    c = dict(go=go, nogo=90, response=735 + (i < 27), probes=15, channels=73 if i < 49 else 80,
             complete=20, excluded_history=go - 20, excluded_tail=0, excluded_outcome=0,
             slow=9, miss=1, timely=10, anticipations=0, multiple=0,
             nonfinite=0, constant_physical=0, constant_bipolar=0)
    return c, np.arange(20) // 2, np.arange(20) % 2, np.full((20, 92), float(i))


@pytest.fixture
def fake(tmp_path, monkeypatch):
    parent = _module(inputs.PARENT / "run.py")
    prior = tmp_path / "published"
    (prior / "results").mkdir(parents=True)
    folder = tmp_path / "private"
    folder.mkdir()
    root = tmp_path / "raw/attlapse/extracted/BIDS"
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(inputs, "PARENT", prior)
    monkeypatch.setattr(inputs, "_modules", lambda: (parent, None, None, folds))
    names = [f"sub-{p}{k:02d}" for p in "PT" for k in range(28)]
    suffixes = ["_events.tsv", "_eeg.json", "_eeg.bdf", "_channels.tsv"]
    paths = {root / (name + s): 0 for name in reversed(names) for s in suffixes}
    rows = [_row(i) for i in range(56)]
    calls = []
    parent.code_hashes = lambda: {"source": "verified"}
    pin = dict(file_count=224, suffixes=suffixes, manifest_sha256="fixture")
    old = dict(provenance=dict(sources_sha256_lf=parent.code_hashes(), manifest_sha256="fixture"),
               data_gate=parent.data_report(rows),
               analysis=dict(eligibility_pass=True, status="scored", rows=1120, prevalence=0.5,
                             eligible=56, eligible_by_prefix={"P": 28, "T": 28}))

    def save():
        (prior / "freeze.json").write_text(json.dumps({"data": pin}), encoding="utf8")
        (prior / "results/aggregate.json").write_text(json.dumps(old), encoding="utf8")

    def verify(path, lock):
        assert path == root and lock == pin
        calls.append("verify")
        return real_verify(path, lock) if "total_bytes" in lock else paths

    def extract(path, recording, features):
        assert calls[0] == "verify"
        i = names.index(path.name.split("_")[0])
        calls.append(i)
        return rows[i]

    save()
    real_verify, real_stamp, checkpoint = parent.verify_inputs, parent.stamp, parent.checkpoint
    parent.verify_inputs, parent.stamp, parent.extract = verify, lambda _: 0, extract
    parent.checkpoint = lambda folder, index, signature, compute: compute()
    return SimpleNamespace(parent=parent, prior=prior, root=root, folder=folder, calls=calls,
                           names=names, paths=paths, rows=rows, old=old, pin=pin, save=save,
                           real_stamp=real_stamp, checkpoint=checkpoint)


def test_manifest_before_resume_and_parent_order(fake, capsys):
    f = fake
    f.parent.checkpoint = f.checkpoint
    ids, segments, y, x, counts, old = inputs.load(f.folder, "one")
    assert old == f.old and counts == f.old["data_gate"]
    assert f.calls == ["verify", *range(56)]
    np.testing.assert_array_equal(ids, np.repeat(f.names, 20))
    for actual, column in zip((segments, y, x), (1, 2, 3)):
        np.testing.assert_array_equal(actual, np.concatenate([r[column] for r in f.rows]))
    f.calls.clear()
    again = inputs.load(f.folder, "one")
    assert f.calls == ["verify"]
    np.testing.assert_array_equal(again[3], x)
    with pytest.raises(ValueError):
        inputs.load(f.folder, "two")
    (f.folder / "part-01.npz").write_bytes((f.folder / "part-00.npz").read_bytes())
    with pytest.raises(ValueError):
        inputs.load(f.folder, "one")
    log = capsys.readouterr()
    assert not log.out and "56/56" in log.err and "sub-" not in log.err and str(f.root) not in log.err
    assert not list(f.prior.rglob("*.npz"))


@pytest.mark.parametrize("slot", [0.75, False, [0], "0"])
def test_reject_inexact_checkpoint_slot(fake, slot):
    fake.parent.checkpoint = fake.checkpoint
    inputs.load(fake.folder, "one")
    path = fake.folder / "part-00.npz"
    with np.load(path, allow_pickle=False) as saved:
        fields = dict(saved)
    np.savez(path, **{**fields, "index": slot})
    with pytest.raises(ValueError):
        inputs.load(fake.folder, "one")


def test_parent_verifier_on_generated_bytes(fake):
    f = fake
    f.root.mkdir(parents=True)
    manifest = hashlib.sha256()
    for path in sorted(f.paths, key=lambda p: p.name):
        path.write_bytes(b"a")
        manifest.update(f"{hashlib.sha256(b'a').hexdigest()}  {path.name}\n".encode())
    f.pin.update(total_bytes=224, manifest_sha256=manifest.hexdigest())
    f.old["provenance"]["manifest_sha256"] = manifest.hexdigest()
    f.save()
    f.parent.stamp = f.real_stamp
    inputs.load(f.folder, "one")
    path.write_bytes(b"b")
    f.calls.clear()
    with pytest.raises(ValueError):
        inputs.load(f.folder, "one")
    assert f.calls == ["verify"]


def test_changed_recording_never_publishes_a_checkpoint(fake):
    f = fake
    f.parent.checkpoint = f.checkpoint
    f.parent.stamp = lambda _: 1
    with pytest.raises(ValueError):
        inputs.load(f.folder, "one")
    assert f.calls == ["verify", 0] and not list(f.folder.iterdir())


def test_parent_checkpoint_folder_rejected(fake):
    folder = fake.root.parents[3] / "derived" / fake.prior.name / "other"
    folder.mkdir(parents=True)
    with pytest.raises(ValueError):
        inputs.load(folder, "one")
    assert not fake.calls


def test_role_balance_and_calibration_classes(fake):
    f = fake
    strata, assignment = folds(np.asarray(f.names))
    with pytest.raises(ValueError, match="split"):
        inputs._roles(strata, np.zeros(56, int), f.rows, f.old["analysis"])
    for i in np.flatnonzero(assignment == 1):
        f.rows[i][2][:] = 0
    f.old["analysis"].update(eligible=48, eligible_by_prefix={"P": 24, "T": 24},
                             prevalence=480 / 1120)
    with pytest.raises(ValueError, match="missing class"):
        inputs._roles(strata, assignment, f.rows, f.old["analysis"])


@pytest.mark.parametrize("bad", ["source", "manifest", "stamp", "late_source", "roster", "sidecar",
                                 "quality", "outcomes", "eligible", "prefix", "order", "range",
                                 "labels", "alignment", "nan", "dtype", "private_error"])
def test_reject_changes_without_paths(fake, bad, capsys):
    f = fake
    c, seg, y, x = f.rows[0]
    if bad == "source":
        f.old["provenance"]["sources_sha256_lf"] = {}
    elif bad == "manifest":
        f.pin["manifest_sha256"] = "changed"
    elif bad == "stamp":
        f.parent.stamp = lambda _: 1
    elif bad == "late_source":
        f.parent.code_hashes = iter([f.parent.code_hashes(), {}]).__next__
    elif bad == "roster":
        for p in list(f.paths):
            if p.name.startswith(f.names[0]):
                f.paths[p.with_name("sub-Z00" + p.name[7:])] = f.paths.pop(p)
    elif bad == "sidecar":
        f.paths.popitem()
    elif bad == "quality":
        f.old["data_gate"]["excluded"]["constant_bipolar"] = 1
    elif bad == "outcomes":
        c.update(slow=10, miss=0)
    elif bad == "eligible":
        f.old["analysis"]["eligible"] -= 1
    elif bad == "prefix":
        f.old["analysis"]["eligible_by_prefix"]["P"] -= 1
    elif bad == "order":
        seg[0] = 3
    elif bad == "range":
        seg[-1] = 15
    elif bad == "labels":
        y[1] = 2
    elif bad == "alignment":
        f.rows[0] = c, seg, y, x[:-1]
    elif bad == "nan":
        x[-1, -1] = np.nan
    elif bad == "dtype":
        f.rows[0] = c, seg, y, x.astype(np.float32)
    else:
        def fail(*args):
            raise OSError(str(f.root))
        f.parent.extract = fail
    f.save()
    with pytest.raises(ValueError, match="^Conditional input verification failed$") as exc:
        inputs.load(f.folder, "one")
    assert exc.value.__suppress_context__ and str(f.root) not in capsys.readouterr().err
    if bad in ("manifest", "source", "roster", "sidecar"):
        assert not any(isinstance(entry, int) for entry in f.calls)
