"""Private E2 diagnostics for a single native, synchronous fit attempt.

Keep the final record outside replaceable checkpoints. An optional observer
receives independent snapshots at start, at synchronized window ends and
on exit. Group by attempt_id, never by seed (a restart repeats the seed).
Observers must not consume training randomness or change model state.
"""
import time
from uuid import uuid4

import numpy as np


FIT_WINDOW = 25


def _clock(torch, device):
    if torch.device(device).type == "cuda":
        torch.cuda.synchronize(device)
    return time.perf_counter()


class Attempt:
    def __init__(self, mode, seed, lr, steps, *, observe=None):
        self.info = dict(attempt_id=uuid4().hex, mode=mode, day_index=seed[1], seed=seed,
                         lr=lr, requested_steps=steps, window_steps=FIT_WINDOW,
                         device=None, gru_backend="native", feed="sync")
        self.observe = observe
        self.windows = []
        self.losses = []

    def notify(self, status):
        if self.observe is not None:
            self.observe(self.snapshot(status))

    def start(self, torch, device):
        self.info["device"] = str(device)
        self._torch, self._device = torch, device
        self._tick = _clock(torch, device)

    def completed(self, loss):
        # Count a successful optimizer step even if synchronization then fails.
        self.losses.append(loss)
        end_step = len(self.losses)
        if end_step % FIT_WINDOW and end_step != self.info["requested_steps"]:
            return
        end = _clock(self._torch, self._device)
        count = (end_step - 1) % FIT_WINDOW + 1
        self.windows.append(dict(end_step=end_step, steps=count, s_per_step=(end - self._tick) / count))
        self._tick = end
        self.notify("running")
        if self.observe is not None and end_step < self.info["requested_steps"]:
            # Restart only the fit window. Observer time still belongs to
            # the caller's cumulative reservation clock.
            self._tick = _clock(self._torch, self._device)

    def finish(self, status, record):
        record(self.snapshot(status))
        self.notify(status)

    def snapshot(self, status):
        # As in E2, a requested final partial window has a synchronized end.
        # An abandoned tail before that boundary counts only as completed work.
        rates = [w["s_per_step"] for w in self.windows]
        return dict(self.info, status=status, completed_steps=len(self.losses),
                    timed_steps=sum(w["steps"] for w in self.windows),
                    windows=[w.copy() for w in self.windows],
                    mean_loss=float(np.mean(self.losses)) if self.losses else None,
                    s_per_step_median=float(np.median(rates[1:] or rates)) if rates else None)
