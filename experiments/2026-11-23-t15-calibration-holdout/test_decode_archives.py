"""Generated two-session final checkpoint and historical cache through the draw reader."""
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decode_archives as A
from test_draw_holdout import prepared


@pytest.fixture
def bank(prepared, monkeypatch):
    torch = pytest.importorskip("torch")
    monkeypatch.syspath_prepend(str(A.HERE.parent / "2026-11-23-e2-self-teaching-t15"))
    import e2
    root = prepared.parent
    src = root / "m4-01-02-lookahead"
    parts = json.loads((src / "texts.json").read_bytes())["s"]
    days = ["z", "a"]
    (src / "sessions.json").write_text(json.dumps(days))
    texts = {s: {p: words[j::2] for p, words in parts.items()} for j, s in enumerate(days)}
    (src / "texts.json").write_text(json.dumps(texts))
    arrays = {}
    for day in days:
        arrays[day] = {}
        for p, words in texts[day].items():
            arrays[day].update({p + "_n": len(words), p + "_known": np.ones(len(words), bool)})
        np.savez(src / (day + ".npz"), **arrays[day])
    monkeypatch.setattr(A.trainer, "REGISTERED", (260, 260, 250, 30, 2))
    args = ["write", "--derived", str(src), "--out", str(prepared)]
    assert A.H.main(args) == 0
    held, select, evaluation = A.draw.draw_partitions(src, prepared, A.draw.sha(prepared / "split.json"))
    values, lengths = {}, {}
    for key, day, _ in held + select + evaluation:
        _, part, i = key.split("|")
        value = (int(i) % 7) / 8
        bins = 14 + 4 * (int(i) % 3)
        arrays[day][f"{part}_X{i}"] = np.full((bins, 512), value, np.float16)
        arrays[day][f"{part}_ph{i}"] = np.array([2], np.int16)
        values[key] = 2 + days.index(day) + value
        lengths[key] = (bins - 14) // 4 + 1
    # No tune or kept-training feature members exist.
    for day in days:
        np.savez_compressed(src / (day + ".npz"), **arrays[day])
    assert A.H.main([*args, "--tune-labels"]) == 0
    split = A.draw.sha(prepared / "split.json")
    config = e2.T.model_config(len(days)).to_dict()
    checkpoints = dict(sessions=days, model_config=config, step=A.trainer.STEPS)
    final = prepared / "runs" / A.trainer.RUN / "latest.pt"
    ref = root.parent / "runs" / "m4-13-long0" / "best.pt"
    ref.parent.mkdir(parents=True)
    torch.save(dict(checkpoints, model={"bias": 2}), final)
    torch.save(dict(checkpoints, model={"bias": 9}), ref)
    monkeypatch.setattr(A.D, "REFERENCE_SHA256", A.draw.sha(ref))
    with sqlite3.connect(prepared / "training-clock.sqlite") as db:
        db.execute("INSERT INTO launches VALUES (?, 'done')", (split,))
        db.execute("INSERT INTO checkpoints VALUES (?,?,?,?)",
                   (A.draw.sha(final), A.trainer.RUN, split, A.trainer.STEPS))
    calls = []
    class Decoder(torch.nn.Module):
        def load_state_dict(self, params):
            self.bias = params["bias"]
            calls.append(self.bias)

        def forward(self, x, sessions, la, lens):
            assert not self.training and not torch.is_grad_enabled() and x.device.type == "cpu" and la == 0
            y = torch.zeros((len(x), int(self.n_frames(lens).max()), 41))
            y[:, :, 2] = (self.bias + sessions + x[:, 0, 0])[:, None]
            return y

        def n_frames(self, lens):
            return (lens - 14) // 4 + 1
    monkeypatch.setattr(e2, "build_torch_model", lambda cfg: Decoder())
    for part, rows, directory in (("val_select", select, "trust-reruns-m4-13"), ("val_eval", evaluation, "m4-13")):
        target = root / directory
        target.mkdir()
        hist = {}
        for key, _, _ in reversed(rows):
            x = np.zeros((lengths[key], 41), np.float32)
            x[:, 2] = values[key] + 3
            hist[key + "|L0"] = x - np.logaddexp.reduce(x, axis=1, keepdims=True)
        np.savez(target / f"logprobs-m4-13-long0-{part}.npz", **hist)
        meta = dict(run="m4-13-long0", step=A.trainer.STEPS, part=part, checkpoint_sha256=A.D.REFERENCE_SHA256,
                    model_config=config, lookahead_bins=[0], n_items=len(rows))
        (target / f"decode-m4-13-long0-{part}.json").write_text(json.dumps(meta))
    assert A.draw.main(["--prepare-fit"]) == 0
    return prepared, values, lengths, calls


def test_publish_both_then_open_through_draw_entry(bank, monkeypatch):
    own, values, lengths, calls = bank
    assert A.main() == 0 and calls == [2]
    folder = own / "draw-inputs"
    base, receipt = A.draw.archive_generation(folder)
    hold, select, evaluation, decoded, fit, _ = A.draw.load_inputs(own.parent)
    for name, rows in (("holdout", hold + select + evaluation), ("reference", select + evaluation)):
        path = base / (name + ".npz")
        assert receipt["archives"][name] == path.with_suffix(".sha256").read_text().strip() == A.draw.sha(path)
        with np.load(path, allow_pickle=False) as z:
            assert [k for k in z.files if "|" in k] == [r.key for r in rows]
            assert z["checkpoint_sha256"].item() == (fit["checkpoint_sha256"] if name == "holdout" else A.D.REFERENCE_SHA256)
        for r in rows:
            x = decoded[name][r.key]
            assert x.shape == (lengths[r.key], 41)
            assert x[:, 2] - x[:, 0] == pytest.approx(values[r.key] + (3 if name == "reference" else 0))
    assert receipt["reference_inputs"]["val_eval"]["archive_sha256"] == A.draw.sha(
        own.parent / "m4-13" / "logprobs-m4-13-long0-val_eval.npz")
    publish = A.H._write_json
    def switching(path, value):
        if path.name == "archives.json":
            # A reader during a replacement still sees the complete prior pair.
            assert A.draw.archive_generation(folder)[0] == base
            assert set(A.draw.load_inputs(own.parent)[3]) == {"holdout", "reference"}
        return publish(path, value)
    monkeypatch.setattr(A.H, "_write_json", switching)
    assert A.main() == 0
    newer, _ = A.draw.archive_generation(folder)
    assert newer != base and (base / "reference.npz").is_file()


@pytest.mark.parametrize("fault", ["partial", "bad-reference", "source-change", "wrong-final-digest"])
def test_interruption_preserves_published_pair(bank, monkeypatch, fault):
    own, *_ = bank
    assert A.main() == 0
    folder = own / "draw-inputs"
    manifest = (folder / "archives.json").read_bytes()
    generation, receipt = A.draw.archive_generation(folder)
    before = set((folder / "archives").iterdir())
    original = A.reference_frames
    if fault == "partial":
        def stop(*args):
            raise InterruptedError("between archive publications")
        monkeypatch.setattr(A, "reference_frames", stop)
    elif fault == "bad-reference":
        path = own.parent / "m4-13" / "decode-m4-13-long0-val_eval.json"
        path.write_text(json.dumps(dict(json.loads(path.read_bytes()), checkpoint_sha256="wrong weights")))
    elif fault == "source-change":
        def change(*args):
            result = original(*args)
            with (own.parent / "m4-01-02-lookahead" / "sessions.json").open("ab") as f:
                f.write(b" ")
            return result
        monkeypatch.setattr(A, "reference_frames", change)
    else:
        original_binding = A.draw.final_binding
        monkeypatch.setattr(A.draw, "final_binding", lambda root: (original_binding(root)[0], "wrong digest"))
    with pytest.raises((ValueError, InterruptedError)):
        A.main()
    assert (folder / "archives.json").read_bytes() == manifest
    assert all(A.draw.sha(generation / (name + ".npz")) == h for name, h in receipt["archives"].items())
    assert set((folder / "archives").iterdir()) == before


def test_consumer_rejects_stale_archive_code(bank, monkeypatch):
    own, *_ = bank
    assert A.main() == 0
    monkeypatch.setattr(A.draw, "archive_code_id", lambda: "changed")
    with pytest.raises(ValueError, match="decode generation"):
        A.draw.load_inputs(own.parent)


def test_split_replaced_after_verification(bank, monkeypatch):
    own, *_ = bank
    assert A.main() == 0
    verify = A.trainer.verified_split

    def swap(source, path):
        result = verify(source, path)
        changed = json.loads(path.read_bytes())
        changed["calibration_holdout"].reverse()
        A.H._write_json(path, changed)
        return result

    monkeypatch.setattr(A.trainer, "verified_split", swap)
    with pytest.raises(ValueError, match="split changed"):
        A.draw.load_inputs(own.parent)


def test_selected_source_bytes_bound_even_if_stat_identity_matches(bank, monkeypatch):
    own, *_ = bank
    assert A.main() == 0
    source = own.parent / "m4-01-02-lookahead"
    snapshot = A.H.tune_source_version(source)
    monkeypatch.setattr(A.H, "tune_source_version", lambda path: snapshot)
    path = source / "z.npz"
    with np.load(path, allow_pickle=False) as z:
        items = dict(z)
    items["val_eval_X0"][0, 1] = 7
    np.savez_compressed(path, **items)
    with pytest.raises(ValueError, match="trial content"):
        A.draw.load_inputs(own.parent)


def test_training_gate_precedes_evaluation_arrays(bank, monkeypatch):
    own, *_ = bank
    with sqlite3.connect(own / "training-clock.sqlite") as db:
        db.execute("UPDATE launches SET outcome='paused'")
    monkeypatch.setattr(A.draw, "draw_partitions", lambda *args: pytest.fail("read evaluation partitions"))
    with pytest.raises(ValueError, match="completed final"):
        A.main()
