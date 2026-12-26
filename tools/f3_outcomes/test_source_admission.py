"""Synthetic metadata and the committed controls module. No cache access."""

from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import pytest

from source_admission import admit, digest


ROOT = Path(__file__).resolve().parents[2] / "experiments"
spec = importlib.util.spec_from_file_location(
    "training_controls", ROOT / "2026-12-17-training-controls/controls.py")
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


@pytest.fixture
def source():
    producer = {
        "prep.py": "37dc2eed21b5df62dfde8234b66d01481d3fdaf23e1005da698c8c8e1a45a5ac",
        "emg2qwerty.py": "b9733bf53c6cc84353f2c73815522a192c9909f657e39b860d7440b26fa88220",
        "config.json": sha256((ROOT / "2026-11-16-p11-01-emg-decoder/config.json")
                              .read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
    }
    users = [f"u{i:03}" for i in range(108)]
    excluded = sorted(sorted(users, key=lambda u: sha256(
        b"fidetype-p11-01-2026-11-16" + u.encode()).digest())[:8])
    train = sorted(set(users) - set(excluded))
    names = [f"s{i:04}" for i in range(1036)]
    rows, files, personal = [], {}, {}
    for u in excluded:
        held = [f"h{u}-{j}" for j in range(8)]
        personal[u] = dict(train=held[:4], val=held[4:6], test=held[6:])
        for s in held:
            rows.append(dict(session=s, user=u, n_samples=64, n_frames=1, n_keys=0,
                             n_prompts=0, dropped_keys=0, seconds=0))
    for i, s in enumerate(names):
        u, n = train[i % 100], 413 + i
        rows.append(dict(session=s, user=u, n_samples=(n - 1) * 20 + 64 + i % 20, n_frames=n,
                         n_keys=3, n_prompts=1, dropped_keys=1, seconds=0.1))
        labels = dict(key_frame=["<i8", [3]], key_tok=["<i2", [3]], prompt_lo=["<i8", [1]],
                      prompt_hi=["<i8", [1]], feat_sum=["<f8", [32, 12]], feat_sq=["<f8", [32, 12]])
        for filename, schema in [(s + ".feat.npy", ["<f2", [n, 32, 12]]), (s + ".lab.npz", labels)]:
            files[filename] = dict(session=s, user=u, role="generic_train", schema=schema,
                                   sha256=sha256(filename.encode()).hexdigest())
    frames = sum(r["n_frames"] for r in rows)
    index = dict(fs=2000, win=64, hop=20, band_edges=[1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 33],
                 log_eps=1e-6, vocab=["<blank>"] + list(map(chr, range(32, 127))) + ["\u232b", "\u23ce"],
                 sessions=rows, totals=dict(sessions=1100, frames=frames, keys=3108,
                                            dropped_keys=1036, bytes=frames * 768 + 1100 * 128))
    splits = dict(rule="see prep.py make_splits; salt fidetype-p11-01-2026-11-16",
                  generic_train=names, test_users=excluded, personal=personal,
                  generic_val=[s for p in personal.values() for s in p["val"]],
                  generic_test=[s for p in personal.values() for s in p["test"]],
                  counts=dict(users=108, generic_train_users=100, generic_train_sessions=1036,
                              personal_train_sessions=32))
    return index, splits, producer, files


def pins(source):
    index, splits, producer, files = source
    return dict(metadata_sha256=digest([producer, index, splits]), descriptors_sha256=digest(files))


def check(source):
    return admit(*source, controls=controls, **pins(source))


def test_full_admission_private_layers_and_public_counts(source):
    index, splits, _, files = source
    layers, report = check(source)
    assert list(layers.items()) == [(s, (i, i + 1)) for i, s in enumerate(splits["generic_train"])]
    assert layers == controls.session_layers(index, splits)
    assert len(files) == 2072 and not any(f.startswith("h") for f in files)
    config = report.pop("source_config_sha256")
    assert len(bytes.fromhex(config)) == 32
    assert json.loads(json.dumps(report)) == dict(users=108, excluded_users=8, train_users=100,
        train_sessions=1036, train_frames=sum(range(413, 1449)), train_keys=3108)


def test_stale_independent_pins_even_with_valid_shapes(source):
    index, splits, producer, files = source
    trusted = pins(source)
    files["s0000.feat.npy"]["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        admit(*source, controls=controls, **trusted)
    trusted = pins(source)
    index["sessions"][-1]["n_samples"] -= 1  # same frame count
    with pytest.raises(ValueError):
        admit(*source, controls=controls, **trusted)


@pytest.mark.parametrize("change", [
    lambda i, s, p: p.update({"prep.py": "0" * 64}),
    lambda i, s, p: p.update({"config.json": "0" * 64}),
    lambda i, s, p: p.pop("emg2qwerty.py"),
    lambda i, s, p: i.update(fs=2000.0),
    lambda i, s, p: i.update(hop=19),
    lambda i, s, p: i.update(win=65),
    lambda i, s, p: i.update(log_eps=1e-5),
    lambda i, s, p: i["band_edges"].reverse(),
    lambda i, s, p: i["vocab"].reverse(),
    lambda i, s, p: i["sessions"][-1].update(n_samples=64),
    lambda i, s, p: i["totals"].update(bytes=i["totals"]["bytes"] - 1),
    lambda i, s, p: i["sessions"][-1].update(n_prompts=True),
    lambda i, s, p: i["sessions"][-1].update(dropped_keys=-1),
    lambda i, s, p: i["sessions"][-1].update(session="s0000"),
    lambda i, s, p: i["sessions"][-1].update(session="S0000"),
    lambda i, s, p: i["sessions"][-1].update(user=s["test_users"][0]),
    lambda i, s, p: i["totals"].update(keys=0),
    lambda i, s, p: s["generic_train"].reverse(),
    lambda i, s, p: s["test_users"].reverse(),
    lambda i, s, p: s["generic_test"].pop(),
    lambda i, s, p: s["personal"][s["test_users"][0]]["train"].append("s0000"),
    lambda i, s, p: s["counts"].update(users=107),
])
def test_invalid_metadata_even_if_pinned(source, change):
    change(*source[:3])
    with pytest.raises(ValueError, match="source admission failed"):
        check(source)


@pytest.mark.parametrize("change", [
    lambda d: d.pop("s0000.feat.npy"),
    lambda d: d.update({"extra.lab.npz": d["s0000.lab.npz"]}),
    lambda d: d["s0000.feat.npy"].update(session="s0001"),
    lambda d: d["s0000.lab.npz"].update(user="other"),
    lambda d: d["s0000.lab.npz"].update(role="personal"),
    lambda d: d["s0000.lab.npz"].update(sha256=""),
    lambda d: d["s0000.feat.npy"].update(schema=["<f4", [413, 32, 12]]),
    lambda d: d["s0000.feat.npy"].update(schema=["<f2", [414, 32, 12]]),
    lambda d: d["s0000.lab.npz"]["schema"].update(key_tok=["<i2", [2]]),
    lambda d: d["s0000.lab.npz"]["schema"].update(key_frame=["<i4", [3]]),
    lambda d: d["s0000.lab.npz"]["schema"].update(prompt_hi=["<i8", [True]]),
    lambda d: d["s0000.lab.npz"]["schema"].pop("prompt_lo"),
    lambda d: d["s0000.lab.npz"]["schema"].update(feat_sum=["<f4", [32, 12]]),
    lambda d: d["s0000.lab.npz"]["schema"].update(feat_sq=["<f8", [12, 32]]),
])
def test_bad_generic_descriptors_even_if_pinned(source, change):
    change(source[-1])
    with pytest.raises(ValueError):
        check(source)


def test_short_training_session_with_consistent_counts(source):
    index, _, _, files = source
    row = index["sessions"][64]
    row.update(n_samples=8284, n_frames=412)
    index["totals"]["frames"] -= 1
    index["totals"]["bytes"] -= 768
    files["s0000.feat.npy"]["schema"][1][0] = 412
    with pytest.raises(ValueError):
        check(source)


def test_reject_excluded_filename_before_inspecting_descriptors(source):
    class Forbidden(dict):
        def items(self):
            raise AssertionError("excluded descriptor inspected")

    _, splits, _, files = source
    trusted = pins(source)
    files[splits["generic_val"][0] + ".feat.npy"] = Forbidden(blocked=True)
    with pytest.raises(ValueError):
        admit(*source, controls=controls, **trusted)
