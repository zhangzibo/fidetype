"""P15-67 §§3,6. Single generated CPU source updates, no loop or storage.

Pass a fresh SessionCRT factory, admitted sampler, frozen two-argument
P11-01 lr_at and a monotonic integer nanosecond clock. The caller verifies
code, factory, configuration, immutable inputs, latest pin and admission,
and reconciles crash charges. Snapshot between steps. After publication
acknowledge a periodic save with fit.clock.saved(snapshot["clock"]). Pause
and stop close the interval (exit 3). Resume with restore and a fresh clock
origin. No target transition or completion decision is made here.
"""

import math

import torch

from . import session_state, session_step
from .session_clock import Clock, validate_clock
from .source_admission import digest


def _pin(state_sha256, clock, losses):
    return digest(["source-fit-v1", state_sha256, clock, losses])


def _loss(value):
    return type(value) is float and math.isfinite(value) and value >= 0


class SourceFit:
    def __init__(self, *, new_model, sampler, lr_at, now_ns, _checkpoint=None):
        if (torch.version.cuda or torch.version.hip or torch.get_default_device().type != "cpu"
                or torch.get_default_dtype() != torch.float32 or torch.is_inference_mode_enabled()):
            raise ValueError("expected generated CPU float32 source")
        self._sampler, self._lr_at = sampler, lr_at
        if _checkpoint is None:
            self.clock = Clock(now_ns)
            self._losses = []
        else:
            snapshot, expected = _checkpoint
            session_state._keys(snapshot, ("state", "clock", "losses"))
            stamp, losses = snapshot["clock"], snapshot["losses"]
            validate_clock(stamp)
            if (stamp["phase"] != "source" or type(expected) is not str
                    or type(losses) is not list or len(losses) > 30_000 or not all(map(_loss, losses))):
                raise ValueError("invalid source history")
            stamp = stamp.copy()
            self.clock = Clock(now_ns, state=stamp)
            self._losses = losses.copy()

        # Seed only the original construction. Each next step reseeds all draws.
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(0)
            self.model = new_model().train()
        k = len(self._losses)
        self.opt = session_state._recipe(self.model, k, self._rate)
        if _checkpoint is not None:
            state = snapshot["state"]
            inner = session_state._verify(state, self.model, self.opt, k)
            if _pin(inner, stamp, self._losses) != expected:
                raise ValueError("source fit pin mismatch")
            self.model, self.opt = session_state.restore(
                state, expected_step=k, expected_sha256=inner, new_model=lambda: self.model, lr_at=self._rate)
        self._ready = True

    def _rate(self, k):
        return self._lr_at(k, session_step._Schedule)

    @property
    def losses(self):
        return self._losses.copy()

    def _check(self):
        if not self._ready or self.clock.signal == "error":
            raise RuntimeError("no valid source boundary")

    def step(self):
        self._check()
        k = len(self._losses)
        if k >= 30_000:
            raise ValueError("source schedule exhausted")

        def update():
            # Only invalidate on actual admission. A refused save/pause still
            # needs a snapshot. A failed update may already have changed Adam.
            self._ready = False
            result = session_step.source_step(self.model, self.opt, self._sampler, k, lr_at=self._lr_at)
            if type(result.step) is not int or result.step != k + 1 or not _loss(result.loss):
                raise ValueError("invalid source update")
            return result

        result = self.clock.run("step", update, phase="source")
        self._losses.append(result.loss)
        self._ready = True
        return result

    def snapshot(self):
        """Return independent state and external pin. This does not acknowledge a save."""
        self._check()
        self._ready = False
        state, inner = session_state.capture(self.model, self.opt, len(self._losses), lr_at=self._rate)
        stamp = self.clock.snapshot()
        if stamp["phase"] != "source":
            raise ValueError("wrong source phase")
        snapshot = dict(state=state, clock=stamp, losses=self.losses)
        pin = _pin(inner, stamp, snapshot["losses"])
        self._ready = True
        return snapshot, pin


def restore(snapshot, *, expected_sha256, new_model, sampler, lr_at, now_ns):
    """Rebuild only after binding the state digest, source clock and exact loss history."""
    return SourceFit(new_model=new_model, sampler=sampler, lr_at=lr_at, now_ns=now_ns,
                     _checkpoint=(snapshot, expected_sha256))
