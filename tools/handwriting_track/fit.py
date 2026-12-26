"""P14-12 prospective scratch R core. No launcher, checkpoint, selection or data reader.

Caller must independently authenticate the E1 run module (run.py, e1.py and
P11 emgdec.py at f3ad0230), inputs per cuts, and training-only source release.
Registration, review, permissions, queue admission, cumulative resource checks
and isolation of later releases remain external. Use an isolated CPU worker.
"""
from collections.abc import Callable

import numpy as np
from fidetype.adapters.willett_handwriting import ascii_to_text
from fidetype.benchmark import tracks

from . import cuts, prepare, word_lm

_SALT = "fidetype-p15-08-2026-11-19"
_STEPS = 3000


def _check(proceed, completed):
    if proceed(completed) is not True:
        raise InterruptedError("fit stopped or budget unavailable")


def _training(e1, sessions, manifest, train_pins, load_train, proceed):
    rows = cuts.verify(sessions, manifest, train_pins)
    train = {r.h: c for r, c in zip(rows, manifest, strict=True) if r.s == "train"}
    if len(train) != 527:
        raise ValueError("incomplete training roster")
    items, meta = [], []

    def read(h):
        cut = train[h]
        row = cut.trial
        _check(proceed, 0)
        name, index, raw, intended = load_train(h)
        if (type(name) is not str or name != sessions[row.session_index].name
                or type(index) is not int or index != cut.index or type(intended) is not str):
            raise ValueError("wrong training source")
        local = f"{name}|{index}"
        text = ascii_to_text(intended)  # E1 willett_text would discard '#'.
        if (not text.strip() or not set(text).issubset(word_lm.VOCAB[1:])
                or tracks.fingerprint("willett-hw", local, f"{text}|{row.frames}") != row.fp):
            raise ValueError("invalid training target or duration")
        target = e1.encode(text)
        if len(target) + np.count_nonzero(target[1:] == target[:-1]) > row.frames:
            raise ValueError("insufficient CTC frames")
        if type(raw) is not np.ndarray or raw.dtype != np.uint8 or raw.shape != (row.frames, 192):
            raise ValueError("invalid writing matrix")
        # Keep the very bytes that prepare checks, even for a reused loader buffer.
        x = np.frombuffer(raw.tobytes(), np.uint8).reshape(raw.shape)
        items.append((x, target, row.session_index))
        meta.append(dict(session=row.session_index, trial=index, n_write=row.frames))
        return tracks.id_hash("willett-hw", local), x

    stats = prepare.prepare(rows, read)
    pool = e1.budget_subset(meta, range(len(items)), None, _SALT, 0)
    return stats, items, pool


def _step(e1, cfg, model, opt, items, pool, lengths, step):
    import torch

    rng = np.random.default_rng([0, 999999, 0, step])
    gen = torch.Generator().manual_seed(int(rng.integers(2**62)))
    torch.random.default_generator.manual_seed(int(rng.integers(2**62)))
    indices = e1.pack_batch(pool, lengths, cfg.max_frames, rng)
    batch = e1.collate([items[i] for i in indices])
    model.train()
    for group in opt.param_groups:
        group["lr"] = e1.lr_at(step, _STEPS, cfg.lr, cfg.lr_min, cfg.warmup)
    x, sess, sizes, targets, counts = (torch.from_numpy(batch[k]) for k in
                                      ("x", "sess", "lengths", "targets", "target_lengths"))
    x = e1.augment_w(model.normalise(x, sess), sizes, cfg, gen)
    lp = model(x, sess, normalised=True)
    if not torch.isfinite(lp).all():
        raise FloatingPointError("nonfinite decoder output")
    # Keep an infinite loss visible so a failed alignment cannot become a zero update.
    loss = torch.nn.functional.ctc_loss(lp.transpose(0, 1), targets, sizes, counts,
                                        blank=e1.BLANK, reduction="mean", zero_infinity=False)
    if not torch.isfinite(loss) or loss < 0:
        raise FloatingPointError("invalid CTC loss")
    opt.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.clip, error_if_nonfinite=True)
    opt.step()
    for p in model.parameters():
        state = opt.state.get(p)
        if not state or state["step"].item() != step + 1:
            raise RuntimeError("missing AdamW update")
        if not all(torch.isfinite(t).all() for t in (p, state["exp_avg"], state["exp_avg_sq"])):
            raise FloatingPointError("nonfinite AdamW state")
    return loss.item()


def _precision():
    import torch

    if (torch.get_default_device().type != "cpu" or torch.get_default_dtype() != torch.float32
            or torch.is_autocast_enabled("cpu")):
        raise ValueError("expected float32 CPU execution")


def _freeze(e1, model):
    model.zero_grad(set_to_none=True)
    model.eval().requires_grad_(False)

    def infer(raw, session_index):
        if (type(session_index) is not int or not 0 <= session_index < 10
                or type(raw) is not np.ndarray or raw.dtype != np.uint8
                or raw.ndim != 2 or not len(raw) or raw.shape[1] != 192):
            raise ValueError("expected raw writing rows and session index")
        _precision()
        lp = e1.sentence_log_probs(model, raw, session_index, "cpu")
        if lp.dtype != np.float32 or lp.shape != (len(raw), len(word_lm.VOCAB)) or not np.isfinite(lp).all():
            raise ValueError("invalid inference output")
        return lp

    return infer


def fit(sessions, manifest, train_pins, load_train, *, run, proceed: Callable[[int], bool]):
    """Return replay-compatible infer(raw, session_index) only after step 3000.

    Pass the trusted E1 run module. load_train(hash) supplies observed session
    name, original zero-based index, uint8 writing rows and original intended text.
    proceed(completed_steps) must explicitly allow preparation, each read, each
    update and final handoff. Multiple checks can have the same completed count.
    """
    _check(proceed, 0)
    import torch

    e1 = run.e1
    _precision()
    if tuple(e1.VOCAB) != word_lm.VOCAB or e1.BLANK != 0:
        raise ValueError("unexpected E1 vocabulary")
    stats, items, pool = _training(e1, sessions, manifest, train_pins, load_train, proceed)
    lengths = {i: len(item[0]) for i, item in enumerate(items)}
    _check(proceed, 0)
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(0)
        cfg = e1.FTCfg()
        model = e1.XBody(e1.TrunkCfg(), "willett", len(stats.groups))
        model.mean.copy_(torch.from_numpy(stats.mean))
        model.std.copy_(torch.from_numpy(stats.std))
        opt = run.make_optim(model, cfg.weight_decay, cfg.lr)
        for step in range(_STEPS):
            _check(proceed, step)
            _step(e1, cfg, model, opt, items, pool, lengths, step)
        _check(proceed, _STEPS)
        return _freeze(e1, model)
