"""Generated releases and CPU-only optimizer checks. No cache, checkpoints or scoring."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import adapt, decoder, fit as f, release  # noqa: E402
from tools.ubm_meg.test_decoder import pooled, source_fold, source_release  # noqa: E402,F401
from tools.ubm_meg.test_release import payload  # noqa: E402


def inputs(inv, target, role, arm):
    args = source_release(inv, target, role, arm)
    args.pop("target")
    return f.Inputs(**args)


def forbidden(*args, **kwargs):
    raise AssertionError("unrelated release, fitting or persistence")


@pytest.mark.parametrize("arm", ["raw", "raw_timing", "ubm", "ubm_timing"])
@pytest.mark.parametrize("held", [False, True])
def test_roles(source_fold, arm, held, monkeypatch):
    inv, target, aliases, _ = source_fold
    target = target if held else None
    monkeypatch.setattr(release.Inventory, "scoring", forbidden)
    train, val = f._datasets(inv, arm, target, *(inputs(inv, target, r, arm) for r in ("train", "val")))
    assert train.subject_map == val.subject_map and len(train.subject_map) == 19 - held
    for role, ds in (("train", train), ("val", val)):
        expected = inv.fit(role, arm, target=target)
        assert ds.scope == expected.scope and ds.items == expected.items
        assert ds.model_config.n_subjects == 19 - held
        if held:
            assert not aliases.intersection(x.subject for x in ds.segments)
        assert (ds.augment is not None) == (role == "train" and arm.startswith("raw"))
        ds.set_epoch(3)
        assert ds[1]["x"].shape == ((2, 306, 50) if arm.startswith("raw") else (2, 1536, 2))
        # Item two has a placeholder digest. No unverified feature can reach a batch.
        with pytest.raises(ValueError):
            ds[2]


def test_reject_mixed_fit_before_optimization(source_fold, monkeypatch):
    inv, target, _, people = source_fold
    tr, va = (inputs(inv, target, r, "ubm") for r in ("train", "val"))
    monkeypatch.setattr(f, "_train", forbidden)
    for who, arm, train, val in [
        (None, "ubm", tr, va), (target, "ubm", va, tr), (target, "ubm_timing", tr, va),
        (target, "ubm", tr, inputs(inv, people[0], "val", "ubm")),
        (target, "ubm", inputs(inv, None, "train", "ubm"), va),
        (target, "ubm", tr, replace(va, expected=tr.expected)),
    ]:
        with pytest.raises(ValueError):
            f.fit(inv, arm=arm, train=train, val=val, target=who)
    tr.segments[-1].participant = target
    for row in tr.segments:
        del row.key_labels
    with pytest.raises(ValueError):
        f.fit(inv, arm="ubm", train=tr, val=va, target=target)


def all_pooled(inv, target, role):
    scope = inv.fit(role, "ubm", target=target)
    rows, refs = payload(scope)
    hashes = {}
    for i, item in enumerate(scope.items):
        if item.ordinal not in hashes:
            hashes[item.ordinal] = sha256(pooled(item, timing=False)).hexdigest()
        refs[i] = replace(refs[i], sha256=hashes[item.ordinal])
    return f.Inputs(tuple(rows[::-1]), tuple(refs), scope.receipt(rows, refs), pooled=pooled)


def test_sdk_typed_validation_weights_people_once(source_fold):
    inv, alias_person, *_ = source_fold
    tr = inputs(inv, None, "train", "ubm")
    va = all_pooled(inv, None, "val")
    role = inv.fit("val", "ubm")
    for row in va.segments:
        wrong = row.participant == alias_person
        row.typed_text = "bb" if wrong else "aa"
        row.key_labels = (int(wrong),) * 2
    va = replace(va, expected=role.receipt(va.segments[::-1], va.features))
    train, val = f._datasets(inv, "ubm", None, tr, va)
    # Tiny one-epoch fixture. Keep the SDK evaluation and both real losses.
    train.items, train.segments = train.items[:2], train.segments[:2]
    cfg = f._recipe()
    cfg["optim"]["epochs"] = 1
    model, reason, epochs, steps, selected, metric, _ = f._train(train, val, cfg)
    assert (reason, epochs, steps, selected) == ("epochs_done", 1, 1, 0)
    errors = {}
    with torch.no_grad():
        for start in range(0, len(val), 32):
            batch, out = decoder.batch_forward(val, range(start, min(start + 32, len(val))), model)
            for j, person in enumerate(batch["participant"]):
                hyp = f.sdk.greedy_text(out["logits"][j], 2)
                errors.setdefault(person, []).append(f.sdk.cer(batch["typed_text"][j], hyp))
    assert len(errors) == 19
    assert metric == pytest.approx(sum(sum(x) / len(x) for x in errors.values()) / 19)


def test_first_step_against_full_r1_and_time_cap(source_fold, monkeypatch):
    inv, target, *_ = source_fold
    tr, va = (all_pooled(inv, target, r) for r in ("train", "val"))
    train, _ = f._datasets(inv, "ubm", target, tr, va)
    monkeypatch.setattr(f.sdk.ActiveTimer, "tick", lambda timer: setattr(timer, "active_s", 18001))
    monkeypatch.setattr(f.sdk, "evaluate", forbidden)
    monkeypatch.setattr(torch, "save", forbidden)
    prior = torch.get_rng_state()
    result = f.fit(inv, arm="ubm", target=target, train=tr, val=va)
    assert torch.equal(prior, torch.get_rng_state())
    assert result.source is None and result.stop_reason == "max_minutes"
    assert (result.steps, result.epochs, result.best_epoch) == (1, 0, -1)

    # Independent first batch, both smoothed CE terms and step 0 of linear warmup.
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(0)
        model = decoder.SentenceContextDecoder(train.model_config)
        opt = torch.optim.AdamW(model.parameters(), lr=.0003 / 300, betas=(.9, .98), weight_decay=.1)
        batch = next(iter(f.sdk.DataLoader(train, batch_sampler=f.sdk.BucketBatchSampler(train.lengths(), 16),
                                          collate_fn=decoder.collate_sentences,
                                          generator=torch.Generator().manual_seed(0))))
        out = model(*f.sdk.to_device(batch, torch.device("cpu")))
        labels = batch["key_labels"].flatten()

        def ce(key):
            return torch.nn.functional.cross_entropy(out[key].reshape(-1, 27), labels,
                                                     label_smoothing=.05, reduction="sum") / len(labels)

        (ce("logits") + .3 * ce("key_logits")).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
        opt.step()
    for name, p in result.model.named_parameters():
        assert torch.equal(p, model.get_parameter(name)) and p.grad is None


@pytest.mark.parametrize("held", [False, True])
def test_plateau_selection_and_handoff(source_fold, held, monkeypatch):
    inv, target, *_ = source_fold
    target = target if held else None
    tr, va = (inputs(inv, target, r, "ubm") for r in ("train", "val"))
    # Keep the full metadata and receipt checks. Exercise two generated rows per epoch.
    datasets = f._datasets

    def small(*args):
        train, val = datasets(*args)
        train.items, train.segments = train.items[:2], train.segments[:2]
        return train, val

    rates, heads = [], []
    step = torch.optim.AdamW.step

    def capture(opt, *args, **kwargs):
        rates.append(opt.param_groups[0]["lr"])
        return step(opt, *args, **kwargs)

    def evaluate(model, val, cfg, device, use_bf16):
        assert val.scope == inv.fit("val", "ubm", target=target).scope
        heads.append(model.head.weight.detach().clone())
        # New raw best at epoch 2, never a smoothed improvement of 0.002.
        metric = {1: .5, 2: .49995, 3: .4995}.get(len(heads), .6)
        return {"val_cer_typed": metric, "val_cer_target": 1 - metric}

    monkeypatch.setattr(f, "_datasets", small)
    monkeypatch.setattr(torch.optim.AdamW, "step", capture)
    monkeypatch.setattr(f.sdk, "evaluate", evaluate)
    result = f.fit(inv, arm="ubm", target=target, train=tr, val=va)
    assert result.stop_reason == "early_stop" and result.lr_reductions == 2
    assert result.epochs == result.steps == 13
    assert rates == pytest.approx([i * 1e-6 * (1 if i <= 7 else .5 if i <= 12 else .25)
                                   for i in range(1, 14)])
    assert (result.best_epoch, result.best) == (2, .4995)
    assert not result.model.training and torch.equal(result.model.head.weight, heads[2])
    assert not torch.equal(heads[2], heads[-1])
    if held:
        assert result.source.model is result.model
        extended, mapping = adapt.adapt(result.source, inv, target=target, arm="ubm", k=0)
        assert mapping == {**result.subject_map, target: 18}
        assert torch.equal(extended.subj_w[:-1], result.model.subj_w)
        heads.clear()
        with torch.autocast("cpu", dtype=torch.bfloat16):
            nested = f.fit(inv, arm="ubm", target=target, train=tr, val=va)
        assert nested.best_epoch == result.best_epoch
        assert nested.source.model is nested.model
        selected = nested.source.model.state_dict()
        for name, tensor in result.source.model.state_dict().items():
            assert torch.equal(selected[name], tensor)
    else:
        assert result.source is None
