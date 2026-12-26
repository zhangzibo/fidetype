"""Generated final logits and a synthetic LM. No model, private inputs or files."""

from dataclasses import replace
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from fidetype.decoders import infer_sentence as sdk  # noqa: E402
from fidetype.eval.metrics import cer  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import readout, release, score, study  # noqa: E402
from tools.ubm_meg.test_release import payload  # noqa: E402
from tools.ubm_meg.test_study import roster  # noqa: E402

adapter = import_module("experiments.2026-12-13-preprint1-lm-share-audit.adapters.sb_meg")


class FakeLM:
    order, smoothing, vocab = 6, "mkn", readout.VOCAB

    def logprobs_vocab(self, context):
        p = np.ones(len(self.vocab))
        p[2] = 20  # favor 'b' over the greedy 'a'
        return np.log(p / p.sum())


@pytest.fixture
def reader(monkeypatch):
    raw = b"synthetic LM"
    assert readout.LM_SHA256 == adapter.LM_SHA256

    def load(stream):
        assert stream.read() == raw
        return FakeLM()

    monkeypatch.setattr(readout.lm.CharNgramLM, "load", staticmethod(load))
    with pytest.raises(ValueError):
        readout.Readout(raw)
    monkeypatch.setattr(readout, "LM_SHA256", sha256(raw).hexdigest())
    return readout.Readout(raw)


@pytest.fixture(scope="module")
def inventory():
    index, blocks = roster()
    # One to three keys, including simultaneous onsets.
    blocks = tuple(replace(b, trials=(*b.trials[:-1], replace(b.trials[-1],
                           key_abs=(2630,) * (1 + i % 3)))) for i, b in enumerate(blocks))
    return release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))


def alias(inventory):
    people = [x.person for x in inventory.scoring("raw").items]
    return max(people, key=people.count)


def inputs(inv, arm, target=None, k=None):
    role = inv.scoring(arm, target=target, k=k)
    people = sorted({x.person for x in inv.fit("train", arm, target=target).items})
    mapping = {p: i for i, p in enumerate(people + ([target] if target else []))}
    segments, refs = payload(role)
    rows, heads = [], []
    for i, s in enumerate(segments):
        n = len(s.key_abs)
        s.key_labels, s.typed_text, s.target_text = (0,) * n, "a" * n, "b"
        rows.append(dict(index=i, subject=mapping[s.participant], subject_id=s.subject,
                         participant=s.participant, typed_text=s.typed_text, target_text=s.target_text,
                         key_time=torch.full((n,), .3), key_label=torch.zeros(n), x=torch.zeros(n, 1, 1)))
        pair = torch.full((2, n, 27), -15.)
        pair[0, :, 0], pair[0, :, 1] = 1., .5
        pair[1, :, 1] = 1.
        pair[1, -1, 2] = i / 100  # distinct digest for equal-length items
        if i == 2:
            pair[1, :2, 26] = 10.  # SDK greedy preserves both leading spaces
        refs[i] = replace(refs[i], sha256=sha256(pair.numpy().tobytes()).hexdigest())
        heads.append(pair)

    batches = []
    for start in range(0, len(rows), 5):
        batch = sdk.collate_sentences(rows[start:start+5][::-1])
        out = {"key_mask": batch["key_mask"].clone()}
        for j, name in enumerate(("key_logits", "logits")):
            out[name] = torch.nn.utils.rnn.pad_sequence([heads[i][j] for i in batch["index"]],
                                                        batch_first=True, padding_value=float("nan"))
        batches.append((batch, out))
    return dict(target=target, k=k, segments=segments[::-1], logit_refs=refs,
                expected=role.receipt(segments, refs), subject_map=mapping, batches=batches)


def test_full_r1_reference(inventory, reader):
    args = inputs(inventory, "raw")
    rows = reader.scores(inventory, "raw", **args)
    assert len(rows) == len(set(rows)) == 320
    ref = adapter.SpanishSyncAdapter(lm=FakeLM())
    for batch, out in args["batches"][:1]:
        for j, i in enumerate(batch["index"]):
            n = int(batch["key_mask"][j].sum())
            for head, name in (("key", "key_logits"), ("sentence", "logits")):
                lp = out[name][j, :n].float().log_softmax(-1)
                greedy = sdk.greedy_text(lp, n)
                if i == 2 and head == "sentence":
                    assert greedy == "  b"
                stream = ref._stream(lp.double().numpy())
                beam, = sdk.beam_hyps([stream], ref.lm, 1.25)
                assert beam == ref._nbest(lp.double().numpy(), "L1")[0]["text"]
                item = inventory.scoring("raw").items[i]
                for mode, text in (("greedy", greedy), ("beam", beam)):
                    assert score.Score(item, None, None, "raw", head, mode, cer("b", text)) in rows
    assert any(r.cer > 1 for r in rows)
    assert rows[0].cer == 1 and rows[1].cer == 0


@pytest.mark.parametrize("arm", score.ARMS)
def test_alias_and_budgets(inventory, reader, arm):
    target = alias(inventory)
    for k in study.BUDGETS:
        args = inputs(inventory, arm, target, k)
        assert args["subject_map"][target] == 18
        rows = reader.scores(inventory, arm, **args)
        assert len({r.item.block.npz.split("/")[0] for r in rows}) > 1
        assert all(r.target == r.item.person == target and r.k == k and r.arm == arm for r in rows)
        assert len(rows) == 4 * len(args["segments"])


@pytest.mark.parametrize("change", ["arm", "budget", "fit", "alias", "map", "subject", "duplicate",
                                    "missing", "swap", "digest", "hole", "length", "width", "head"])
def test_corrupt_role(inventory, reader, change):
    target = alias(inventory)
    arm = "ubm"
    args = inputs(inventory, arm, target, 0)
    batch, out = args["batches"][0]
    if change == "arm":
        arm = "ubm_timing"
    elif change == "budget":
        args["k"] = 5
    elif change == "fit":
        role = inventory.fit("val", "ubm", target=target)
        args["expected"] = role.receipt(*payload(role))
        for row in args["segments"]:
            del row.target_text
    elif change == "alias":
        args["segments"][0].subject = "foreign"
    elif change == "map":
        args["subject_map"][target] = 0
    elif change == "subject":
        batch["subjects"][0] = 0
    elif change == "duplicate":
        args["batches"].append((batch, out))
    elif change == "missing":
        args["batches"].pop()
    elif change == "swap":
        out["key_logits"], out["logits"] = out["logits"], out["key_logits"]
    elif change == "digest":
        out["logits"][0, 0, 0] += 1
    elif change == "hole":
        out["key_mask"][0, 0] = batch["key_mask"][0, 0] = False
    elif change == "length":
        out["key_mask"][0, 0] = False
    elif change == "head":
        del out["key_logits"]
    else:
        out["logits"] = out["logits"][:, :, :-1]
    with pytest.raises(ValueError):
        reader.scores(inventory, arm, **args)


@pytest.mark.parametrize("name,value", [("key_logits", float("nan")), ("logits", float("inf"))])
def test_nonfinite_even_with_matching_pin(inventory, reader, name, value):
    target = alias(inventory)
    role = inventory.scoring("raw", target=target, k=0)
    args = inputs(inventory, "raw", target, 0)
    batch, out = args["batches"][0]
    out[name][0, 0, 0] = value
    i, n = batch["index"][0], int(batch["key_mask"][0].sum())
    raw = b"".join(out[h][0, :n].numpy().tobytes() for h in ("key_logits", "logits"))
    refs = args["logit_refs"]
    refs[i] = replace(refs[i], sha256=sha256(raw).hexdigest())
    args["expected"] = role.receipt(args["segments"], refs)
    with pytest.raises(ValueError):
        reader.scores(inventory, "raw", **args)


@pytest.mark.parametrize("split", ["train", "val"])
def test_target_alias_in_source(monkeypatch, inventory, reader, split):
    target = alias(inventory)
    args = inputs(inventory, "raw", target, 10)
    fit = inventory.fit

    def leaked(role, arm, **kw):
        return fit(role, arm) if role == split else fit(role, arm, **kw)

    monkeypatch.setattr(inventory, "fit", leaked)
    with pytest.raises(ValueError):
        reader.scores(inventory, "raw", **args)


@pytest.mark.parametrize("drift", [dict(beam=128), dict(lm_weight=1.), dict(space_rules=False)])
def test_frozen_settings(monkeypatch, reader, inventory, drift):
    monkeypatch.setattr(readout.lm, "RETUNED", {**readout.lm.RETUNED, **drift})
    with pytest.raises(ValueError):
        reader.scores(inventory, "raw", **inputs(inventory, "raw"))
