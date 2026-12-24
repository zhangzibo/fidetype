"""Generated snapshots only. Reuse the comparator's independent ordered fixture."""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reproduce as r
from test_compare_top1_v2 import inputs, digest


@pytest.fixture(autouse=True)
def generated(monkeypatch):
    def metadata(key):
        obj = json.loads((r.REPO / key).read_bytes())
        if key == r.audit.TABLE:
            for i, entry in enumerate(obj["sessions"]):
                entry["session"] = f"generated-{i}"
        return obj

    def save(path, **arrays):
        for k, a in arrays.items():
            if "_X" in k:
                arrays[k] = np.full((18, 512), int(k.split("_X")[1]) + 1, np.float16)
        np.savez_compressed(path, **arrays)

    monkeypatch.setattr(r.audit, "committed", metadata)
    monkeypatch.setattr(np, "savez", save)


@pytest.fixture
def case(inputs, monkeypatch):
    selected, original, _, _ = inputs
    rebuilt = selected.parent / "rebuilt"
    rebuilt.mkdir()
    files = {}
    for path in (selected / r.audit.M4).iterdir():
        data = path.read_bytes()
        (rebuilt / path.name).write_bytes(data)
        files[path.name] = digest(data)
    manifest = selected.parent / "rebuild.json"
    manifest.write_text(json.dumps(files), encoding="utf-8")
    dest = selected.parent / "new"
    seen = []

    def forward(items, signal):
        s = items[0]["si"]
        assert len(items) == r.audit.PHASE_C[s]
        start = 117 if s == 17 else 69
        for j, item in enumerate(items, 69):
            assert item["idx"] == j and not item["ph"].size
            x = signal(item)
            assert x.shape == (18, 512)
            assert bool(x.any()) == (j >= start and (j - start) % 2 == 0)
            yield np.full((2, 41), j, np.float32)

    def view(lp):
        j = int(lp[0, 0])
        seen.append(j)
        return {"top1": "two one" if j % 3 else "unknown"}

    monkeypatch.setattr(r, "_decoder", lambda *args: (forward, view))
    return [rebuilt, manifest, digest(manifest.read_bytes()), selected, "fake", dest], seen


def test_round_trip_and_suffix_drift(case, inputs):
    args, seen = case
    dest = args[-1]
    pin = r.reproduce(*args)
    assert len(seen) == 400
    receipt = dest / "manifest.json"
    assert pin == digest(receipt.read_bytes())
    assert json.loads(receipt.read_bytes())["basis"] == "reproduced"
    selected, original = inputs[:2]

    def compare():
        return r.audit.compare(selected, original, digest(original.read_bytes()), dest, receipt, pin)

    totals = compare()
    assert totals["source_rows"] == 1327 and totals["training_rows"] == 400
    assert totals["byte_matches"] == 0
    assert all(n == 0 for k, n in totals.items() if k.endswith("differences"))
    path = selected / r.audit.FROZEN / "S17.jsonl"
    rows = list(map(json.loads, path.read_bytes().splitlines()))
    rows[119]["top1"] = "two"
    path.write_bytes(b"\n".join(json.dumps(row).encode() for row in rows))
    pins = json.loads(original.read_bytes())
    pins[r.audit.FROZEN + "/S17.jsonl"] = digest(path.read_bytes())
    original.write_text(json.dumps(pins), encoding="utf-8")
    assert compare()["text_differences"] == 1


@pytest.mark.parametrize("problem", ["stale", "late", "extra", "exists", "nested", "short", "nan"])
def test_no_publish(case, monkeypatch, problem):
    args, _ = case
    rebuilt, manifest = args[:2]
    if problem == "stale":
        args[2] = "0" * 64
    elif problem == "late":
        (rebuilt / "generated-26.npz").write_bytes(b"changed")
    elif problem == "extra":
        pins = json.loads(manifest.read_bytes())
        pins["selected.jsonl"] = "0" * 64
        manifest.write_text(json.dumps(pins), encoding="utf-8")
        args[2] = digest(manifest.read_bytes())
    elif problem == "exists":
        args[-1].write_bytes(b"keep")
    elif problem == "nested":
        args[-1] = rebuilt / "new"
    else:
        def forward(items, signal):
            return [] if problem == "short" else [np.full((2, 41), np.nan)] * len(items)
        monkeypatch.setattr(r, "_decoder", lambda *a: (forward, None))
    with pytest.raises(ValueError):
        r.reproduce(*args)
    if problem == "exists":
        assert args[-1].read_bytes() == b"keep"
    else:
        assert not args[-1].exists()


def test_frozen_model_route_and_resource_pins(tmp_path, monkeypatch):
    from fidetype.decoders import lookahead_gru as gru

    paths = dict(guard=r.GUARD, cmudict=r.audit.LEXICON, char_lm="lm/" + r.policy.TEXT["char_lm"],
                 word_counts_cache="lm/" + r.policy.TEXT["word_counts_cache"])
    fixed = {}
    for k in [*paths.values(), r.BASE]:
        p = tmp_path / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(k.encode())
        fixed[k] = digest(k.encode())
    pins = {role: fixed[k] for role, k in paths.items()}
    monkeypatch.setattr(r.policy, "_inputs", lambda: ("route", {}, pins, {}))

    def runtime(source, settings, files):
        assert {k: digest(p.read_bytes()) for k, p in files.items()} == pins
        return "full-view", None

    monkeypatch.setattr(r.policy, "_runtime", runtime)
    names = list(range(45))
    copies = []

    def load(data, *, weights_only, map_location):
        assert data.read() == r.BASE.encode() and weights_only and map_location == "cpu"
        return dict(sessions=names, step=30000, train_config={"fast_gru": False}, model_config={}, model={})

    torch = SimpleNamespace(get_num_threads=lambda: 1, no_grad=nullcontext, load=load)
    monkeypatch.setitem(sys.modules, "torch", torch)
    day = [SimpleNamespace(copy_=lambda src, i=i: copies.append((i, src))) for i in names]
    model = SimpleNamespace(day_W=day, day_b=day, load_state_dict=lambda state, strict: None)
    monkeypatch.setattr(gru, "build_torch_model", lambda cfg: SimpleNamespace(eval=lambda: model))
    monkeypatch.setattr(r, "_inference", lambda torch: lambda m, items, signal, dev: (m, dev))
    forward, view = r._decoder(tmp_path, "route", fixed, names)
    assert view == "full-view" and forward([], None) == (model, "cpu")
    assert copies == [(s, day[7]) for s in r.audit.PHASE_C for _ in range(2)]
    with pytest.raises(ValueError):
        r._decoder(tmp_path, "wrong", fixed, names)
    (tmp_path / r.BASE).write_bytes(b"changed")
    with pytest.raises(ValueError):
        r._decoder(tmp_path, "route", fixed, names)


def test_registered_log_probs_and_collate():
    class Tensor(np.ndarray):
        def to(self, dev):
            assert dev == "cpu"
            return self

        def log_softmax(self, axis):
            return self

        def float(self):
            return self

        def cpu(self):
            return self

        def numpy(self):
            return np.asarray(self)

    torch = SimpleNamespace(no_grad=lambda: lambda fn: fn, from_numpy=lambda a: a.view(Tensor),
                            tensor=lambda a, device: np.asarray(a), cat=lambda a: np.concatenate(a).view(Tensor))
    batches = []

    class Model:
        def eval(self):
            pass

        def __call__(self, x, sessions, lookahead, lens):
            assert lookahead == 0 and (sessions == 17).all()
            batches.append(x.shape)
            return np.broadcast_to(x[:, :1, :1], (len(x), 60, 41)).view(Tensor)

        def n_frames(self, lens):
            return (lens - 14) // 4 + 1

    items = [dict(si=17, n_bins=n, ph=np.empty(0, np.int64), j=j) for j, n in enumerate([101] + [18] * 16)]
    output = r._inference(torch)(Model(), items, lambda it: np.full((it["n_bins"], 512), it["j"]), "cpu")
    assert batches == [(16, 100, 512), (1, 200, 512)]
    assert [a[0, 0] for a in output] == list(range(17))
    assert [len(a) for a in output] == [22] + [2] * 16
