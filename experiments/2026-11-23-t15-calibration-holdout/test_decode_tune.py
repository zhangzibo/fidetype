"""Generated tune inputs through the split writer and the CPU decoder entry."""
import hashlib
import itertools
import json
import shutil
import sqlite3
import string
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decode_tune as D


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    root = tmp_path / "derived"
    source = root / "m4-01-02-lookahead"
    own = root / "t15-calho"
    source.mkdir(parents=True)
    days = ["second", "first"]
    (source / "sessions.json").write_text(json.dumps(days))
    # Use distinct sentence groups and the real hash rule to reach the registered
    # tune/held counts. No evaluation data exists anywhere in this fixture.
    groups = ("word " + "".join(w) for w in itertools.product(string.ascii_lowercase, repeat=3))
    words = list(itertools.islice((w for w in groups if D.H.group_u(w) < D.H.Q), 2216))
    texts = {s: {"train": words[j::2], "val_select": ["monitor"]} for j, s in enumerate(days)}
    (source / "texts.json").write_text(json.dumps(texts))
    for s in days:
        np.savez(source / f"{s}.npz", train_n=1108, train_known=np.ones(1108, bool),
                 val_select_n=1, val_select_known=np.ones(1, bool))
    monkeypatch.setattr(D.H, "DERIVED_ROOT", root)
    args = ["write", "--derived", str(source), "--out", str(own)]
    assert D.H.main(args) == 0
    split_path = own / "split.json"
    original = split_path.read_bytes()
    assert not (own / "tune-labels.json").exists()
    split = json.loads(original)
    chosen = [next(k for k in split["tune"] if k.startswith(s + "|")) for s in reversed(days)]
    for s in days:
        arrays = dict(train_n=1108, train_known=np.ones(1108, bool),
                      val_select_n=1, val_select_known=np.ones(1, bool))
        for key in split["tune"]:
            session, _, i = key.split("|")
            if session == s:
                j = chosen.index(key) if key in chosen else -1
                arrays["train_X" + i] = np.full((18 + 4*j, 512), j+1, np.float16)
                arrays["train_ph" + i] = np.array([2+j], np.int16)
        np.savez_compressed(source / f"{s}.npz", **arrays)
    assert D.H.main([*args, "--tune-labels"]) == 0
    assert split_path.read_bytes() == original
    labels = json.loads((own / "tune-labels.json").read_bytes())["texts"]
    assert set(labels) == set(split["tune"]) and len(labels) == 250
    return own, split, chosen, labels


def test_tune_pipeline_input_order(prepared, monkeypatch, capsys):
    _, _, keys, labels = prepared
    calls = []
    def decode(root, sessions, items, checkpoint, signature):
        assert checkpoint == "reference"
        calls.append([it["si"] for it in items])
        assert sessions == ["second", "first"]
        assert [it["features"][0, 0] for it in items] == [1, 2]
        assert [it["ph"].tolist() for it in items] == [[2], [3]]
        return [np.full((n, 41), -np.log(41), np.float32) for n in (2, 3)]
    monkeypatch.setattr(D, "decode_logprobs", decode)
    xs, ts, ph = D.tune_inputs(keys, checkpoint="reference")
    assert [len(x) for x in xs] == [2, 3]
    assert ts == [labels[k] for k in keys]
    assert ph == [D.B.phonemes_to_symbols([D.B.VOCAB[i]]) for i in (2, 3)]
    assert D.main(["--keys", *keys]) == 0
    assert calls == [[1, 0], [1, 0]]
    assert capsys.readouterr().out.endswith("tune pipeline inputs: 2 trials, 5 frames\n")


def test_reject_batch_before_features_or_decoder(prepared, monkeypatch):
    own, split, keys, _ = prepared
    monkeypatch.setattr(np, "load", lambda *a, **kw: pytest.fail("opened trial archive"))
    monkeypatch.setattr(D, "decode_logprobs", lambda *a: pytest.fail("opened decoder"))
    for bad in [split["calibration_holdout"][0], "first|val_eval|0", keys[0]]:
        with pytest.raises(ValueError):
            D.tune_inputs([keys[0], bad], checkpoint="reference")
    path = own / "split.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        D.tune_inputs(keys, checkpoint="reference")


def test_full_tune_set_reaches_pipeline_without_pool_trials(prepared, monkeypatch, capsys):
    own, split, _, labels = prepared
    source = own.parent / "m4-01-02-lookahead"
    days = json.loads((source / "sessions.json").read_text())
    original_read = Path.read_text
    def read(path, *args, **kwargs):
        assert path.name != "texts.json", "the decoder opened broad text metadata"
        return original_read(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", read)
    def decode(root, sessions, items, checkpoint, signature):
        assert len(items) == len(split["tune"]) == 250
        assert [r["si"] for r in items] == [days.index(k.split("|")[0]) for k in split["tune"]]
        return [np.full((D.LookaheadGRUConfig().n_steps(r["n_bins"]), 41), -np.log(41), np.float32)
                for r in items]
    monkeypatch.setattr(D, "decode_logprobs", decode)
    assert D.main([]) == 0
    assert capsys.readouterr().out.endswith("tune pipeline inputs: 250 trials, 253 frames\n")


def test_reject_misaligned_sources(prepared, monkeypatch, tmp_path):
    own, split, keys, _ = prepared
    source = own.parent / "m4-01-02-lookahead"
    alt = tmp_path / "other"
    shutil.copytree(source, alt)
    key = keys[0]
    day, _, i = key.split("|")
    j = next(int(k.split("|")[2]) for k in split["tune"] if k != key and k.startswith(day + "|"))
    rows = json.loads((alt / "texts.json").read_text())
    words = rows[day]["train"]
    words[int(i)], words[j] = words[j], words[int(i)]
    (alt / "texts.json").write_text(json.dumps(rows))
    # The legacy split-only command still accepts an alternate source. Even a
    # byte-identical split must not permit projecting labels from that source.
    args = ["write", "--derived", str(alt), "--out", str(own)]
    before = (own / "split.json").read_bytes()
    sidecar = (own / "tune-labels.json").read_bytes()
    assert D.H.main(args) == 0 and (own / "split.json").read_bytes() == before
    assert D.H.main([*args, "--tune-labels"]) == 2
    assert (own / "tune-labels.json").read_bytes() == sidecar
    monkeypatch.setattr(D, "decode_logprobs", lambda *args: pytest.fail("opened decoder"))
    # A source edit after preparation invalidates the old projection.
    (source / "texts.json").write_text(json.dumps(rows, indent=1))
    with pytest.raises(ValueError, match="tune references"):
        D.tune_inputs([key], checkpoint="reference")


def test_reject_edited_projection(prepared, monkeypatch):
    own, split, keys, _ = prepared
    path = own / "tune-labels.json"
    original = path.read_bytes()
    monkeypatch.setattr(D, "decode_logprobs", lambda *args: pytest.fail("opened decoder"))
    for k in (keys[0], split["calibration_holdout"][0]):
        doc = json.loads(original)
        doc["texts"][k] = "changed"
        path.write_text(json.dumps(doc))
        with pytest.raises(ValueError, match="tune references"):
            D.tune_inputs(keys, checkpoint="reference")


def test_frozen_batch_route_with_cpu_decoder_stub(prepared, monkeypatch):
    torch = pytest.importorskip("torch")
    monkeypatch.syspath_prepend(str(D.HERE.parent / "2026-11-23-e2-self-teaching-t15"))
    import e2
    import train_holdout as trainer

    own, _, keys, _ = prepared
    sessions = ["second", "first"]
    cfg = e2.T.model_config(len(sessions))
    ck = {"sessions": sessions, "model_config": cfg.to_dict(), "model": {"tag": "reference"}}
    ref = own.parent.parent / "runs" / "m4-13-long0" / "best.pt"
    ref.parent.mkdir(parents=True)
    torch.save(ck, ref)
    monkeypatch.setattr(D, "REFERENCE_SHA256", hashlib.sha256(ref.read_bytes()).hexdigest())
    loaded = []

    class DecoderStub(torch.nn.Module):
        def load_state_dict(self, weights):
            loaded.append(weights["tag"])

        def forward(self, x, days, lookahead, lengths):
            assert x.device.type == "cpu" and not self.training and not torch.is_grad_enabled()
            assert lookahead == 0 and x.shape[2] == 512
            assert days.tolist() == [1, 0] and lengths.tolist() == [18, 22]
            return torch.zeros((2, 3, 41))

        def n_frames(self, lengths):
            return (lengths - cfg.patch) // cfg.stride + 1

    monkeypatch.setattr(e2, "build_torch_model", lambda _: DecoderStub())
    assert D.main(["--keys", *keys]) == 0 and loaded == ["reference"]
    signature = hashlib.sha256((own / "split.json").read_bytes()).hexdigest()
    final = own / "runs" / trainer.RUN / "latest.pt"
    final.parent.mkdir(parents=True)
    torch.save({**ck, "model": {"tag": "final"}}, final)
    with sqlite3.connect(own / "training-clock.sqlite") as db:
        db.execute("CREATE TABLE launches (split TEXT, outcome TEXT)")
        db.execute("CREATE TABLE checkpoints (digest TEXT, run TEXT, split TEXT, step INTEGER)")
        db.execute("INSERT INTO launches VALUES (?, 'paused')", (signature,))
        db.execute("INSERT INTO checkpoints VALUES (?,?,?,?)",
                   (hashlib.sha256(final.read_bytes()).hexdigest(), trainer.RUN, signature, trainer.STEPS))
    with pytest.raises(ValueError, match="has not completed"):
        D.tune_inputs(keys, checkpoint="holdout")
    with sqlite3.connect(own / "training-clock.sqlite") as db:
        db.execute("UPDATE launches SET outcome='done'")
    assert len(D.tune_inputs(keys, checkpoint="holdout")[0]) == 2
    assert loaded == ["reference", "final"]
    (own.parent / "m4-01-02-lookahead" / "sessions.json").write_text(json.dumps(sessions[::-1]))
    with pytest.raises(ValueError, match="tune references"):
        D.tune_inputs(keys, checkpoint="holdout")
    assert loaded == ["reference", "final"]
