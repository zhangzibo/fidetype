"""In-memory T12 S7 calibration and FB grid. No admission, loader, trainer or CLI.

After independent admission and stage2.layout, pass rows[7] and the ordered
base outputs from a fresh tuning_state copy. Supply the reviewed word_route(resources)
and v2 first-pronunciation CMU mapping. fit_day must clone the same base per
call, fit only row 7, and return a private predictor (key -> cropped native
log probabilities), or None for a broken fit. No tuning model is returned.
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import math
import os
import re
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from types import FunctionType, SimpleNamespace
from uuid import uuid4

import numpy as np

from fidetype.adapters import b2t25 as B
from fidetype.eval.metrics import edit_distance
from fidetype.lm import CharNgramLM, ctc_prefix_beam_search
from fidetype.lm.phoneme_words import PhonemeWordDecoder, PronLexicon, unigram_logprobs
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.adaptive import FeedbackUser, GuardedUpdateLoop
from fidetype.trust.dropin import TrustGuard, _decode_fn_for, calibrate
from fidetype.trust.provenance import ProvenanceLedger
from fidetype.trust.update_hooks import TrustGuardUpdater

if __package__:
    from . import stage2 as s
else:
    import stage2 as s


def _definitions(source, names, **ns):
    # As in static_policy_v2, skip runner setup and never import a trainer.
    tree = ast.parse(source)
    tree.body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    exec(compile(tree, "pinned-inference", "exec"), ns)
    return SimpleNamespace(**{name: ns[name] for name in names})


def _reference():
    return _definitions(s._source("e2.py"), {"norm", "NBestTap", "guard_out", "copy_guard",
                                             "make_loop", "lam_init_of"},
                        math=math, np=np, TrustGuard=TrustGuard, GuardedUpdateLoop=GuardedUpdateLoop)


def _blob(path):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "cat-file", "blob", f"{s.SNAPSHOT}:{path}"],
        cwd=s.ROOT, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
    )


def _word_decoder(resources):
    release = json.loads(_blob("src/fidetype/pretrained/manifests/t15-m4-13.json"))
    pins = {r["name"]: r["sha256"] for r in release["files"] if r["role"] == "text"}
    resources = dict(resources)
    s.require(resources.keys() == pins.keys(), "word resources missing or unexpected")
    for name, raw in resources.items():
        s.require(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == pins[name], "word resource drift")
    cmu, counts, lm = (resources[k] for k in ("cmudict.dict", "eng_tatoeba_word_counts.json",
                                             "eng_tatoeba_6gram_mkn.npz"))

    # Scope open to a private copy of the SDK parser. Never reopen a checked
    # resource by path or call the historical cache writer on a missing file.
    parser = PronLexicon.from_cmudict.__func__

    def open_cmu(*args, **kwargs):
        return io.StringIO(cmu.decode("utf-8", errors="replace"))

    read = FunctionType(parser.__code__, dict(parser.__globals__, open=open_cmu), argdefs=parser.__defaults__)
    lex = read(PronLexicon, None, B.phonemes_to_symbols, keep=lambda w: re.fullmatch(r"[a-z']+", w) is not None)
    root = "experiments/2026-11-10-b2t25-trust/"
    cfg = json.loads(_blob(root + "config.json"))
    with io.BytesIO(lm) as stream:
        beam = _definitions(_blob(root + "run.py"), {"Decoders"}, np=np, CONFIG={**cfg, "char_lm": stream},
                            build_lexicon=lambda: lex, word_counts=lambda: Counter(json.loads(counts)),
                            unigram_logprobs=unigram_logprobs, CharNgramLM=CharNgramLM,
                            PhonemeWordDecoder=PhonemeWordDecoder, ctc_prefix_beam_search=ctc_prefix_beam_search)
        return beam.Decoders([], dict(lm_weight=1, edit_penalty=12, word_bonus=3))


def word_route(resources: dict[str, bytes]):
    """Supply the three immutable text assets keyed by released basename after admission."""
    dec = _word_decoder(resources)
    kw = dec.wkw
    s.require((kw["lm_weight"], kw["edit_penalty"], kw["word_bonus"]) == (1, 12, 3),
              "wrong word route")
    source = _blob("experiments/2026-11-16-p14-03-replay-validation/run.py")
    replay = _definitions(source, {"make_decode_fn"}, B=B, np=np, hashlib=hashlib, math=math,
                          NeuralTextStream=NeuralTextStream)
    return replay.make_decode_fn(dec)


@dataclass(frozen=True, repr=False)
class Trial:
    key: s.Item
    bins: int
    words: str
    phones: tuple[int, ...]
    lp: np.ndarray


def _checked(lp, bins):
    s.require(type(bins) is int and bins >= 32 and isinstance(lp, np.ndarray)
              and lp.shape == ((bins - 32) // 4 + 1, 41) and lp.dtype.kind == "f"
              and np.isfinite(lp).all()
              and np.allclose(np.logaddexp.reduce(lp.astype(float), axis=1), 0, atol=1e-5),
              "invalid v2 log probabilities")
    return lp


def tuning_state(base, torch):
    """Extend verified seven-day v2 weights for a fresh eight-day model.load_state_dict."""
    w, b = base["day_W"], base["day_b"]
    s.require(w.shape == (7, 512, 512) and b.shape == (7, 512), "unexpected base day rows")
    return {**base, "day_W": torch.cat((w, w[6:7])), "day_b": torch.cat((b, b[6:7]))}


def native_batch(model, x, sessions, bins, torch):
    """Padded v2 batch in, one unpadded log-probability matrix per trial out."""
    # The frozen collator returns device tensors. Preserve types so floats
    # and booleans fail validation without truncation to sample counts.
    if hasattr(bins, "tolist"):
        bins = bins.tolist()
    s.require(isinstance(bins, (list, tuple)) and not model.training and x.ndim == 3 and x.shape[2] == 512
              and len(bins) == len(x) == len(sessions) and len(bins) > 0 and all(d == 7 for d in sessions)
              and all(type(n) is int and 32 <= n <= x.shape[1] for n in bins), "v2 batch")
    with torch.inference_mode():
        lp = model(x, sessions).log_softmax(-1).cpu().numpy()
    s.require(lp.shape == (len(bins), (x.shape[1] - 32) // 4 + 1, 41), "v2 output")
    return tuple(_checked(a[:(n - 32) // 4 + 1].copy(), n) for a, n in zip(lp, bins, strict=True))


def _phones(text, cmu):
    ids = []
    for word in text.split():
        if not cmu.get(word):
            return ()
        if ids:
            ids.append(1)
        ids.extend(B.VOCAB.index(p) for p in cmu[word])
    return tuple(ids)


def _screen(loop, out):
    return (out["action"] == "commit" and bool(out["top1"]) and math.isfinite(out["score"])
            and out["score"] >= loop.aci.threshold
            and loop.gate_violation(out["top1"], out["risk"], need_risk=True) is None)


@dataclass(frozen=True, repr=False)
class ScreenReceipt:
    """Private S7 evidence. Each flag belongs to the key at the same index."""
    keys: tuple[s.Item, ...]
    flags: tuple[bool, ...]


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _weights(model, *, replay=False):
    """Hash the seven frozen rows and all other weights. Check the fresh replay extension."""
    from torch import nn

    # State dictionaries omit module settings. Generated fixtures reduce the
    # input and hidden widths, which are bound by the tensor shapes below.
    hidden = model.out.in_features
    s.require(all(m.training is False for m in model.modules()), "expected recursive evaluation mode")
    s.require((model.patch, model.stride) == (32, 4) and type(model.grus) is nn.ModuleList
              and len(model.grus) == 5 and type(model.drop) is nn.Dropout and model.drop.p == .4
              and not model.drop.inplace and type(model.out) is nn.Linear and model.out.out_features == 41
              and model.n_in == model.day_b.shape[1]
              and all(type(g) is nn.GRU and g.mode == "GRU" and g.batch_first is True
                      and not g.bidirectional and g.bias and g.num_layers == 1 and g.dropout == 0
                      and g.input_size == (hidden if i else model.n_in * model.patch)
                      and g.hidden_size == hidden for i, g in enumerate(model.grus)),
              "changed frozen architecture")
    state = model.state_dict()
    h = hashlib.sha256(_digest((model.patch, model.stride, len(model.grus), model.drop.p)).encode())
    s.require({"day_W", "day_b"} <= state.keys(), "missing base layers")
    for name, tensor in sorted(state.items()):
        a = tensor.detach().numpy()
        s.require(np.isfinite(a).all(), "nonfinite base")
        if name in ("day_W", "day_b"):
            s.require(len(a) == (24 if replay else 7), "wrong base layers")
            if replay:
                empty = np.eye(a.shape[-1], dtype=a.dtype) if name == "day_W" else 0
                s.require(np.array_equal(a[8], a[6]) and np.all(a[7] == empty)
                          and np.all(a[9:] == empty), "wrong replay extension")
            a = a[:7]
        h.update(_digest((name, a.dtype.str, a.shape)).encode())
        h.update(np.ascontiguousarray(a))
    return h.hexdigest()


def _captures(fn, constructor):
    """Only inspect the SDK's own nested functions. Fail closed on wrapper changes."""
    s.require(type(fn) is FunctionType and any(fn.__code__ is c for c in constructor.__code__.co_consts),
              "unrecognized SDK guard route")
    return dict(zip(fn.__code__.co_freevars, (c.cell_contents for c in fn.__closure__ or ()), strict=True))


@dataclass(frozen=True, repr=False, eq=False, slots=True)
class RegisteredRoute:
    """Register the independently authenticated callable once, before tuning.

    Retain this object separately from the selection. A new registration
    always gets a new identity, even for the same callable.
    """
    decode: Callable
    identity: str = field(init=False, default_factory=lambda: uuid4().hex)
    tap_type: type = field(init=False, default_factory=lambda: _reference().NBestTap)

    def check(self, guard):
        tap = guard._user_decode
        s.require(type(guard) is TrustGuard and guard._layer is not None
                  and type(tap) is self.tap_type and tap.inner is self.decode,
                  "changed replay inputs or guard route")
        # The SDK captures its decoder at construction. Reassigning the
        # public-facing tap later does not replace that captured callable.
        for layer in (guard._layer, guard._nocommit_layer):
            if layer is not None:
                s.require(layer.incremental is None, "incremental decoder overrides registered guard route")
                capture = _captures(layer.decode_fn, TrustGuard.__init__)
                inner = _captures(capture.get("decode"), _decode_fn_for)
                s.require(capture.get("self") is guard and inner.get("user_fn") is tap,
                          "changed effective guard route")


@dataclass(frozen=True, repr=False)
class Selection:
    """Private S7 result. Retain pin() independently with the reviewed aggregate."""
    grid: str
    model: str
    guard: str
    inputs: str
    trials: str
    route_id: str

    def pin(self, *, base, assets, status, metrics):
        return _digest(("t12-s7-v2", self.route_id, self.grid, self.model, self.guard, self.inputs, self.trials,
                        base, assets, status, metrics))


def _inputs(row, receipt, cmu):
    return _digest((s.fingerprint((row,)), receipt.keys, receipt.flags, cmu))


def _trials(trials):
    return _digest([(t.key, t.bins, t.words, t.phones, t.lp.dtype.str, t.lp.shape,
                     hashlib.sha256(np.ascontiguousarray(t.lp)).hexdigest()) for t in trials])


def tune(row, trials, cmu, decode, fit_day, *, screen_sink: Callable[[ScreenReceipt], None] | None = None,
         base=None, route=None, selection_sink: Callable[[Selection], None] | None = None):
    """Return start guard and paired aggregate grid.

    A calibration refusal emits nothing. A completed screen goes to the private
    sink once, even below the floor. Check keys against the eligible roster
    before supplying flags and the roster count to outcome.evaluate. For Batch,
    supply the frozen seven-day model and independent RegisteredRoute. Only a
    completed paired grid emits a private selection. Neither sink grants admission.
    """
    s.require((base is None) == (route is None) == (selection_sink is None),
              "expected base, route and selection sink together")
    if selection_sink is not None:
        s.require(type(route) is RegisteredRoute and route.decode is decode and callable(decode),
                  "wrong registered route")
        model = _weights(base)
    ref = _reference()
    cfg = json.loads(s._source("config.json"))
    keys = s.items(7, row)
    s.require(len(keys) >= 70 and len(set(keys)) == len(keys)
              and tuple(t.key for t in trials) == keys, "incomplete or reordered S7")
    for t in trials:
        s.require(t.words and t.words == ref.norm(t.words) and t.phones
                  and all(type(i) is int and 1 <= i <= 40 for i in t.phones)
                  and _phones(t.words, cmu) == t.phones, "S7 reference mismatch")
        _checked(t.lp, t.bins)
    if selection_sink is not None:
        trial_id = _trials(trials)
    tap = (route.tap_type if route is not None else ref.NBestTap)(decode)
    start = calibrate([t.lp for t in trials], [t.words for t in trials],
                      stream_texts=[B.phonemes_to_symbols([B.VOCAB[i] for i in t.phones]) for t in trials],
                      vocab=list(B.SYMBOL_VOCAB), blank=0, frame_period=0.08, input_scale="log_probs",
                      modality="intracortical", decoder_name="p15-03-e2-t12", name="t12-start-guard",
                      alpha=0.05, delta=0.1, seed=0, null_trials=300, offer_control="warn", decode_fn=tap)
    if route is not None:
        route.check(start)
    initial = ref.lam_init_of(start)
    screen = ref.make_loop(cfg, None, "screen", initial)
    flags = tuple(_screen(screen, ref.guard_out(start, tap, t.lp, 5)) for t in trials)
    receipt = ScreenReceipt(keys, flags)
    if selection_sink is not None:
        inputs, guard = _inputs(row, receipt, cmu), _digest(start.to_dict())
    if screen_sink is not None:
        screen_sink(receipt)
    s.pre_replay(flags, len(keys))
    cells, summary = {}, []
    for lr in s.LR:
        loop = ref.make_loop(cfg, ProvenanceLedger(), f"t12-grid-{lr}", initial)
        up = TrustGuardUpdater(ref.copy_guard(start), loop, null_trials=100, seed=11, champion_version="base")
        user = FeedbackUser(**cfg["users"]["U1"])

        def offer(j):
            t = trials[j]
            out = ref.guard_out(up.guard, tap, t.lp, 5)
            fb = user.respond_offer(out["offered"], t.words, np.random.default_rng([0, 1, 7, j]))
            return out["offered"], fb

        labels = {}
        for j, t in enumerate(trials[:24]):
            _, fb = offer(j)
            ph = _phones(fb.label or "", cmu)
            if ph and (t.bins - 3 - 32) // 4 + 1 >= len(ph):
                labels[t.key] = ph
        trained = set(labels)
        s.check_fit(7, "day", trained, keys, set(), set(keys[24:69]))
        predict = fit_day(labels, lr=lr, steps=100, seed=(0, 7, 0, 1)) if labels else None
        broken = bool(trained) and predict is None

        def challenger(t):
            return _checked(predict(t.key), t.bins) if predict is not None else t.lp

        truths, rejected = [], []
        for j in range(24, 69):
            offered, fb = offer(j)
            truths.append(trials[j].words if fb.truth_known else None)
            rejected.append(None if fb.truth_known else offered)
        check = trials[24:69]
        champion = [t.lp for t in check]
        common = dict(check_ids=keys[24:69], session="S7", check_rejected=rejected)
        if broken:
            loop.start_session("S7")
            loop.new_version("day", trained)
            loop.reject_proposal("nonfinite fit")
            accepted = False
        else:
            accepted = up.propose(ref.copy_guard(start), [challenger(t) for t in check], truths,
                                  champion_inputs=champion, trained_on=trained, version="day", **common).accepted
        if not accepted:
            up.propose(ref.copy_guard(start), champion, truths, version="recalibration", **common)

        scores = {}
        for j, t in enumerate(trials[69:], 69):
            lp = challenger(t) if accepted else t.lp
            out = ref.guard_out(up.guard, tap, lp, 5)
            hyp = out["top1"]
            scores[j] = edit_distance(t.words.split(), hyp.split()), len(t.words.split())
            decision = loop.decide(out["score"], text_ok=bool(hyp), text=hyp or None, guard_risk=out["risk"])
            rng = np.random.default_rng([0, 1, 7, j])
            fb = (user.respond_commit(hyp, t.words, rng) if decision.commit
                  else user.respond_offer(out["offered"], t.words, rng))
            loop.observe(decision, fb.observed_commit_loss if decision.commit else None)
        del predict  # release this challenger before the next independent fit
        cells[lr] = scores
        summary.append(dict(lr=lr, accepted=bool(accepted), broken=broken, labels=len(trained),
                            edits=sum(e for e, _ in scores.values()), words=sum(n for _, n in scores.values())))
    lr, steps = s.choose_grid(cells, len(keys))
    grid = dict(lr=lr, nightly_steps=steps, start_commits=sum(flags), by_lr=summary)
    if selection_sink is not None:
        s.require(_weights(base) == model and _trials(trials) == trial_id and _inputs(row, receipt, cmu) == inputs
                  and _digest(start.to_dict()) == guard and start._user_decode.inner is decode,
                  "changed S7 inputs")
        route.check(start)
        selection_sink(Selection(_digest(grid), model, guard, inputs, trial_id, route.identity))
    return start, grid
