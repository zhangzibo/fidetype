"""Generate the historical writer layouts under a temporary root. No participant inputs."""
import io
import json
import runpy
import sys
from zipfile import ZipFile

import numpy as np
import pytest

torch = pytest.importorskip("torch")
import prepare_cache_v2 as p
from run_cache_v2 import load_bundle


@pytest.fixture
def sources(tmp_path, monkeypatch):
    counts, files = p.inventory()
    root = tmp_path / "source"
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
    names = [r["session"] for r in counts]
    p.write_json(root / p.M4 / "sessions.json", names)
    torch.manual_seed(16)
    cfg = p.LookaheadGRUConfig(n_in=2, hidden=3, layers=1, n_sessions=len(names), la_proj=1)
    model = p.build_torch_model(cfg).eval()
    with torch.no_grad():
        model.day_b[7].fill_(0.75)
        model.day_b[17].fill_(-0.75)
    torch.save(dict(model_config=cfg.to_dict(), model=model.state_dict(), sessions=names,
                    step=30000, train_config={"fast_gru": False}), root / p.BASE)
    texts = {}
    for s in p.SESSIONS:
        arrays, by_part = {}, {}
        name = names[s]
        texts[name] = {}
        for part in p.PARTS:
            n = counts[s]["n_" + part]
            n_known = n - counts[s]["n_" + part + "_oov"]
            arrays[part + "_n"] = np.array(n)
            arrays[part + "_known"] = np.arange(n) < n_known
            by_part[part] = list(range(n))
            texts[name][part] = ["one"] * n
        items = [("train", i) for i in by_part["train"]]
        for i in by_part["val_select"]:
            items.append(("val_select", i))
            if i in by_part["val_eval"]:
                items.append(("val_eval", i))
        rows = []
        for part, i in items:
            if not arrays[part + "_known"][i]:
                continue
            idx = len(rows)
            phase = "A" if idx < 24 else "B" if idx < 69 else "C"
            bins = 14 + idx % 9
            row = dict(id=f"{name}|{part}|{i}", i=i, si=s, idx=idx, part=part, phase=phase,
                       n_bins=bins, shown="base")
            if phase != "B":
                arrays[f"{part}_X{i}"] = np.full((bins, 2), 0.125, dtype=np.float16)
                start = 117 if s == 17 else 69
                if idx >= start and (idx - start) % 2 == 0:
                    row["top1"] = "two one" if idx % 3 else "unknown"
                    texts[name][part][i] = None
                else:
                    arrays[f"{part}_ph{i}"] = np.array([p.VOCAB.index("W")], np.int16)
                    row["truth"] = "one"
            rows.append(json.dumps(row))
        np.savez(root / p.M4 / (name + ".npz"), **arrays)
        (root / p.FROZEN / f"S{s}.jsonl").write_text("\n".join(rows))
    p.write_json(root / p.M4 / "texts.json", texts)
    for role, name in p.policy_files().items():
        (root / name).write_bytes(b"one W\ntwo T\n" if role == "cmudict" else b"fixture")
    pins = {name: p.digest((root / name).read_bytes()) for name in files}
    source = tmp_path / "source.json"
    p.write_json(source, pins)
    # Substitute generated resource identities only. The real CLI uses committed manifests.
    p.write_json(tmp_path / "config.json", {"frozen": {"sha256": {"<bci-data>/" + p.BASE: pins[p.BASE]}}})
    monkeypatch.setattr(p.policy, "CG", tmp_path)
    policy_pin = "a" * 64
    monkeypatch.setattr(p.policy, "_inputs", lambda: (policy_pin, {}, {
        role: pins[name] for role, name in p.policy_files().items()}, {}))
    return root, source, policy_pin, model


def prepare(sources, dest):
    root, source, policy_pin, _ = sources
    return p.prepare(root, dest, source, p.digest(source.read_bytes()), policy_pin)


def test_reproduces_bundle_and_s7_features(sources, tmp_path):
    dest = tmp_path / "first"
    pin = prepare(sources, dest)
    assert prepare(sources, tmp_path / "second") == pin
    assert (dest / "preparation.json").read_bytes() == (tmp_path / "second/preparation.json").read_bytes()
    manifest, roster, (weight, bias), trials = load_bundle(dest, pin)
    assert manifest["policy_sha256"] == sources[2]
    assert sum(map(len, roster.values())) == 1327
    assert {k: len(v) for k, v in trials.items()} == dict(check=216, training=400, evaluation=396)
    assert set(row.reference_words for row in trials["evaluation"].values()) == {("one",)}
    assert {tuple(row.phones or []) for row in trials["training"].values()} == {
        (), (p.VOCAB.index("T"), p.VOCAB.index("SIL"), p.VOCAB.index("W"))}
    model = sources[3]
    assert torch.equal(weight, model.out.weight) and torch.equal(bias, model.out.bias)
    # Independent single-item forward with S7. The item has 14 bins and exactly one valid frame.
    row = trials["check"][roster[17][0]["id"]]
    with torch.no_grad():
        expected = model(torch.full((1, 14, 2), 0.125), torch.tensor([7]), 0)[0]
        other = model(torch.full((1, 14, 2), 0.125), torch.tensor([17]), 0)[0]
        actual = row.features @ weight.T + bias
    assert actual.shape == (1, 41) and torch.allclose(actual, expected, atol=4e-4)
    assert not torch.allclose(actual, other, atol=4e-4)


@pytest.mark.parametrize("fault", ["model", "replay", "reference", "seed", "resource"])
def test_drift_refuses_publication(sources, tmp_path, monkeypatch, fault):
    root, source, _, _ = sources
    pins = p.parse(source.read_bytes())
    if fault == "seed":
        monkeypatch.setattr(p, "SEED_MAPPING", "0" * 64)
    elif fault == "model":
        pins[p.BASE] = "0" * 64
    elif fault == "resource":
        (root / p.policy_files()["guard"]).write_bytes(b"wrong")
    else:
        name = p.FROZEN + "/S26.jsonl"
        rows = [json.loads(line) for line in (root / name).read_bytes().splitlines()]
        idx = -1 if fault == "replay" else 70
        rows[idx]["id" if fault == "replay" else "truth"] = "different"
        data = "\n".join(map(json.dumps, rows)).encode()
        (root / name).write_bytes(data)
        pins[name] = p.digest(data)
    p.write_json(source, pins)
    dest = tmp_path / "bad"
    with pytest.raises(ValueError):
        prepare(sources, dest)
    assert not dest.exists()


def replace_s17_member(sources, member, payload):
    root, source, _, _ = sources
    name = f"{p.M4}/{p.inventory()[0][17]['session']}.npz"
    path = root / name
    with ZipFile(io.BytesIO(path.read_bytes())) as old, ZipFile(path, "w") as new:
        assert member + ".npy" in old.namelist()
        for entry in old.namelist():
            new.writestr(entry, payload if entry == member + ".npy" else old.read(entry))
    pins = p.parse(source.read_bytes())
    pins[name] = p.digest(path.read_bytes())
    p.write_json(source, pins)


@pytest.mark.parametrize("position", [0, 69], ids=["local-check", "shared-bank"])
def test_same_length_phone_substitution(sources, tmp_path, position):
    row = json.loads((sources[0] / p.FROZEN / "S17.jsonl").read_bytes().splitlines()[position])
    data = io.BytesIO()
    np.save(data, np.array([p.VOCAB.index("T")], np.int16))
    replace_s17_member(sources, f"{row['part']}_ph{row['i']}", data.getvalue())
    dest = tmp_path / "bad"
    with pytest.raises(ValueError, match="reference phone drift"):
        prepare(sources, dest)
    assert not dest.exists()


@pytest.mark.parametrize("member", ["train_n", "train_known", "train_ph0", "train_X0"])
def test_nonarray_member_script_exit(sources, tmp_path, monkeypatch, capsys, member):
    root, source, pin, _ = sources
    replace_s17_member(sources, member, b"private malformed bytes")
    dest = tmp_path / "bad"
    with pytest.raises(ValueError, match="expected an array archive member"):
        prepare(sources, dest)
    monkeypatch.setattr(sys, "argv", [p.__file__, str(root), str(dest), str(source),
                        "--source-sha256", p.digest(source.read_bytes()), "--policy-sha256", pin])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(p.__file__, run_name="__main__")
    assert exit_info.value.code == 2 and not dest.exists()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "Preparation failed. Check private inputs and source identities.\n"
