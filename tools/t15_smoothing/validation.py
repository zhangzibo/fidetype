"""In-memory centered val_select observer. No checkpoint I/O or trainer import.

M4-13 train.py:452 calls evaluate(model, va, dev, la) and expects a dict.
A future adapter must bind the verified val_select inputs to one Capture,
require la == 0 and call capture.observe(cpu_model, state["step"], retain=retain)
at each completed validation step. Map the returned selection.Point to
{"per": point.per, "loss": point.loss} for the trainer. This observer requires
stationary CPU float32 state. Parity with live-device validation is unverified.

An independent checkpoint producer must implement retain(point, improved).
Before the next update, preserve a best.pt-format artifact for every point,
including nonwinners. Coordinate with lines 460-464 so strict improvements
publish those exact bytes as best.pt without a second serialization. Return
(file_sha256, binding(retained_state, point, file_sha256)). Independently
re-hash the final best.pt for capture.finish(best_sha256=...). The caller
verifies code, input joins, artifact provenance, custody and authorization.
"""
from dataclasses import replace
from hashlib import sha256
import math

import numpy as np
from fidetype.eval.metrics import edit_distance
from fidetype.pretrained.lmreadout import greedy_tokens

from . import checkpoint, paired, scoring, selection
from .comparison import RADIUS, require


def manifest(validation, val_select):
    """Pin independently using selection.Validation and trainer.preflight's val_select rows."""
    return selection._digest(["P14-27-val_select-v1", validation, val_select])


def _state(state, identity):
    return checkpoint.binding(dict(model=state, scope="centered-val_select"),
                              winner=None, selection_sha256=identity)


def binding(state, point, file_sha256):
    """Producer binds the retained state and exact file hash to the provisional point."""
    return selection._digest([_state(state, point.val_select_sha256), point, file_sha256])


def _batches(rows):
    # M4-13 batches(items, 32, None, 86400): stable sort WITHIN each chunk.
    for start in range(0, len(rows), 640):
        batch = []
        for row in sorted(rows[start:start + 640], key=lambda r: len(r[1])):
            padded = math.ceil(len(row[1]) / 100) * 100
            if batch and (len(batch) == 32 or (len(batch) + 1) * padded > 86400):
                yield batch
                batch = []
            batch.append(row)
        yield batch


def _measure(model, rows):
    import torch

    edits = phones = 0
    loss = 0.
    for batch in _batches(rows):
        days, features, targets, pins = zip(*batch)
        lens = torch.tensor(list(map(len, features)), dtype=torch.long)
        size = math.ceil(int(lens.max()) / 100) * 100
        x = np.zeros((len(batch), size, model.cfg.n_in), np.float32)
        for i, (a, y, pin) in enumerate(zip(features, targets, pins)):
            digest = sha256(a)
            digest.update(y)
            require(digest.hexdigest() == pin and np.isfinite(a).all())
            x[i, :len(a)] = a
        logits = model(torch.from_numpy(x), torch.tensor(days), 0, lens)
        require(logits.dtype == torch.float32 and logits.shape ==
                (len(batch), model.cfg.n_steps(size), model.cfg.n_out))
        lp = logits.log_softmax(-1)
        fl = model.n_frames(lens)
        require(torch.isfinite(lp).all() and fl.dtype == torch.long
                and fl.tolist() == [model.cfg.n_steps(len(a)) for a in features])
        value = torch.nn.functional.ctc_loss(
            lp.transpose(0, 1), torch.from_numpy(np.concatenate(targets)), fl.cpu(),
            torch.tensor(list(map(len, targets))).cpu(), blank=0, reduction="sum", zero_infinity=True)
        loss += float(value)
        require(math.isfinite(loss) and loss >= 0)
        for y, matrix, length in zip(targets, lp.numpy(), fl.tolist()):
            edits += edit_distance(y.tolist(), greedy_tokens(matrix[:length]))
            phones += len(y)
    return edits, phones, loss / len(rows)


class Capture:
    """One ordered validation curve. Supply unpadded float16 features and scoring.References."""

    def __init__(self, validation, *, val_select, features, references, expected_sha256):
        require(type(validation) is selection.Validation and paired._is_digest(expected_sha256)
                and type(val_select) is type(validation.units) is tuple and len(val_select) == 722
                and manifest(validation, val_select) == expected_sha256
                and len(set(validation.units)) == 722 and all(map(paired._is_digest, validation.units)))
        trials, rows = [], []
        previous = (-1, -1)
        for unit, meta, x, ref in zip(validation.units, val_select, features, references, strict=True):
            require(type(meta) is tuple and len(meta) == 5 and all(map(paired._integer, meta[:4])))
            day, index, bins, n, pin = meta
            require(previous < (day, index) and day < 45 and paired._is_digest(pin))
            previous = day, index
            require(type(x) is np.ndarray and x.dtype == np.float16 and x.flags.c_contiguous
                    and x.shape == (bins, checkpoint._CFG.n_in) and bins >= checkpoint._CFG.patch)
            require(type(ref) is scoring.Reference and ref.unit == unit and type(ref.session) is int
                    and ref.session == day and type(ref.phones) is tuple and len(ref.phones) == n > 0
                    and type(ref.words) is str
                    and all(type(j) is int and 0 < j < checkpoint._CFG.n_out for j in ref.phones))
            text = scoring.b.normalize_words(ref.words)
            require(text)
            trials.append(paired.Trial(unit, ref.digest(), n, len(text.split()), len(text), bins))
            rows.append((day, x, np.array(ref.phones, dtype=np.int64), pin))
        require(selection._digest(trials) == validation.references_sha256
                and type(validation.phones) is int and sum(t.phones for t in trials) == validation.phones)
        self._validation = validation
        self._rows = rows
        self._points = []

    def observe(self, model, step, *, retain):
        """Call once after each scheduled update. A failed observation invalidates this capture."""
        import torch

        points = self._points
        self._points = None
        try:
            require(type(step) is int and step == selection.STEPS[len(points)] and callable(retain))
            require(model.cfg == checkpoint._CFG and not hasattr(model, "kern"))
            offsets = np.arange(-RADIUS, RADIUS + 1, dtype=np.float64)
            kernel = np.exp(-.5 * (offsets / model.cfg.smooth_sd) ** 2)
            require(torch.equal(model.offline_centered_kernel, torch.tensor(kernel / kernel.sum(), dtype=torch.float32)))
            identity = self._validation.digest()
            before = _state(model.state_dict(), identity)
            modes = [(module, module.training) for module in model.modules()]
            try:
                model.eval()
                with torch.no_grad(), torch.autocast("cpu", enabled=False):
                    edits, phones, loss = _measure(model, self._rows)
            finally:
                for module, training in modes:
                    module.training = training
            require(phones == self._validation.phones)
            point = selection.Point("centered", step, 0, identity, len(self._rows), phones,
                                    edits, edits / phones, loss, None)
            improved = all(edits < p.edits for p in points)
            file_pin, state_pin = retain(point, improved)
            require(paired._is_digest(file_pin) and all(p.checkpoint_sha256 != file_pin for p in points)
                    and paired._is_digest(state_pin) and state_pin == selection._digest([before, point, file_pin])
                    and _state(model.state_dict(), identity) == before)
            point = replace(point, checkpoint_sha256=file_pin)
            self._points = points + [point]
            return point
        except Exception:
            pass
        raise ValueError("centered validation failed")

    def finish(self, *, best_sha256):
        """Return only a complete selection.Evidence.centered curve, with the first minimum verified."""
        require(self._points is not None and len(self._points) == len(selection.STEPS)
                and paired._is_digest(best_sha256)
                and min(self._points, key=lambda p: p.edits).checkpoint_sha256 == best_sha256)
        return tuple(self._points)
