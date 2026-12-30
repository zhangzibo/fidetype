"""Private, fresh-run M4-13 centered CPU adapter. No I/O or live-device parity.

Use evaluate(model, va, dev, la) at train.py:452. Replace the entire
strict-improvement block at 460-464 with update_best(ev), passing the
returned dict before save_latest or another update. Call both once per
validation, including ties. Stop on error.

The trusted producer retain(payload, provisional_point) preserves one exact
best.pt-format artifact per step, without publishing best. It returns the
file SHA256 and validation.binding from its independently retained tensors.
publish(step, file_sha256, previous_best_sha256) must atomically promote
those same bytes once against the previous best (initially None), returning
the file SHA256 only on verified success. Independently read back all 20
ordered hashes and the final best for finish. No retry after uncertainty.
Caller owns trainer preflight, source/session and role authentication,
exclusive access, storage, crash reconciliation and execution approval.
"""
from copy import deepcopy
from dataclasses import replace

import numpy as np

from . import checkpoint, paired, selection, validation
from .comparison import require


class Adapter:
    def __init__(self, model, va, state, *, sessions, train_config, validation_set,
                 val_select, references, expected_sha256, retain, publish):
        """Bind the actual T.load_part list and trainer state to a fresh Capture."""
        try:
            require(type(state) is dict and type(va) is list and type(sessions) in (tuple, list)
                    and len(sessions) == 45 and all(type(s) is str and s for s in sessions)
                    and len(set(sessions)) == 45 and callable(retain) and callable(publish))
            self._model, self._va, self._state = model, va, state
            self._sessions, self._order, self._tc = sessions, tuple(sessions), train_config
            self._retain, self._publish = retain, publish
            self._best = None
            self._check_state(state["step"])
            require(type(references) is tuple and type(val_select) is tuple)
            for row, meta, ref in zip(va, val_select, references, strict=True):
                require(type(row) is tuple and len(row) == 4)
                day, _, y, key = row
                require(type(day) is int and day == meta[0] and type(key) is str
                        and key == f"{sessions[day]}|val_select|{meta[1]}")
                require(type(y) is np.ndarray and y.dtype == np.int64 and y.ndim == 1
                        and tuple(y.tolist()) == ref.phones)
            self._rows = tuple(va)
            self._checks = tuple((m[2], r.phones) for m, r in zip(val_select, references))
            self._capture = validation.Capture(validation_set, val_select=val_select,
                                               features=tuple(row[1] for row in va), references=references,
                                               expected_sha256=expected_sha256)
            self._phase = "ready"
            return
        except Exception:
            pass
        raise ValueError("invalid centered validation setup")

    def _check_state(self, step):
        state = self._state
        require(tuple(self._sessions) == self._order and type(state["step"]) is int and state["step"] == step
                and type(state["best_step"]) is int and type(state["best_per"]) is float
                and state["best_step"] == (self._best.step if self._best else -1)
                and state["best_per"] == (self._best.per if self._best else float("inf"))
                and type(self._tc) is dict and selection._digest(self._tc) == checkpoint._TRAIN)

    def _record(self, point, improved):
        self._check_state(point.step)
        require(improved is (point.per < self._state["best_per"]))
        payload = dict(model=deepcopy(self._model.state_dict()), sessions=list(self._sessions),
                       model_config=self._model.cfg.to_dict(), train_config=deepcopy(self._tc),
                       which="dedicated_0", step=point.step, epoch=None, val_per={"0": point.per})
        pin, self._binding = self._retain(payload, point)
        return pin, self._binding

    def evaluate(self, model, va, dev, la):
        phase, self._phase = self._phase, "stopped"
        try:
            require(phase == "ready" and model is self._model and va is self._va
                    and type(dev) is str and dev == "cpu" and type(la) is int and la == 0)
            for row, original, (bins, phones) in zip(va, self._rows, self._checks, strict=True):
                require(row is original and row[1].dtype == np.float16 and row[1].flags.c_contiguous
                        and row[1].shape == (bins, checkpoint._CFG.n_in)
                        and row[2].dtype == np.int64 and tuple(row[2].tolist()) == phones)
            step = self._state["step"]
            self._check_state(step)
            point = self._capture.observe(model, step, retain=self._record)
            self._check_state(step)
            self._pending, self._phase = point, "pending"
            self._result = {"per": point.per, "loss": point.loss}
            return self._result
        except Exception:
            pass
        raise ValueError("centered validation refused")

    def _check_pending(self, p):
        self._check_state(p.step)
        require(self._binding == validation.binding(self._model.state_dict(),
                                                    replace(p, checkpoint_sha256=None), p.checkpoint_sha256))

    def update_best(self, ev):
        """Consume the pending result once, updating trainer state only after acknowledgment."""
        phase, self._phase = self._phase, "stopped"
        try:
            require(phase == "pending")
            p = self._pending
            self._check_pending(p)
            require(ev is self._result and all(type(v) is float for v in ev.values())
                    and ev == {"per": p.per, "loss": p.loss})
            if p.per < self._state["best_per"]:
                previous = self._best.checkpoint_sha256 if self._best else None
                ack = self._publish(p.step, p.checkpoint_sha256, previous)
                require(paired._is_digest(ack) and ack == p.checkpoint_sha256)
                self._check_pending(p)
                self._state.update(best_step=p.step, best_per=p.per)
                self._best = p
            self._phase = "ready"
            return
        except Exception:
            pass
        raise ValueError("centered checkpoint transition refused")

    def finish(self, *, checkpoint_sha256s, best_sha256):
        phase, self._phase = self._phase, "stopped"
        require(phase == "ready" and type(checkpoint_sha256s) is tuple
                and all(map(paired._is_digest, checkpoint_sha256s)))
        self._check_state(selection.STEPS[-1])
        points = self._capture.finish(best_sha256=best_sha256)
        require(tuple(p.checkpoint_sha256 for p in points) == checkpoint_sha256s
                and self._best.checkpoint_sha256 == best_sha256)
        return points
