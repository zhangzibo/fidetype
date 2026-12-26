"""One generated P15-67 §4 attempt. No loop, persistence or execution authority.

Supply independently authenticated immutable history, inputs, training pool,
frozen helpers and current target clock. open_slot(pending, source_sha256)
must bind the model to that attempt, including initialization and source
(None for R). Return (model, opt, progress) from fresh setup or target_state
restore under the latest external pin. At a step boundary the caller can use
target_state.capture(job.model, job.opt, job.progress, f3=f3, controls=controls).
Save clock and evidence separately. Honor signals before proceeding.

finish returns a verified session_report.Attempt or None for incomplete
evaluation. Only publish the extended history on success. Admission refusals
propagate. On failure discard unverified live state. Interrupted evaluation
has no partial credit and restarts from the completed training boundary.
"""

from . import session_pair, session_report, target_batch, target_eval, target_step
from .session_prefix import prefix
from .target_gate import target_gate


def _resume(model, opt, state, pending, controls, f3):
    from .session_step import _progress
    from .target_state import _position, _recipe

    updates = _position(state, controls)
    if state["pending"] != pending:
        raise ValueError("wrong target attempt")
    groups = _recipe(model, state, f3).param_groups
    _progress(opt, groups, updates, groups[0]["lr"])
    return model, opt, state["draw"].copy(), state["losses"].copy()


class TargetAttempt:
    def __init__(self, history, pool, *, roster, evidence_sha256, source_sha256, open_slot, clock, controls, f3):
        session_pair._references(roster)
        self._roster = tuple(roster)
        evidence = tuple(session_report._snapshot(a, self._roster) for a in history)
        if (type(evidence_sha256) is not str
                or session_report.evidence_digest(self._roster, evidence) != evidence_sha256):
            raise ValueError("wrong prior evidence")
        self._rows = tuple(a.result for a in evidence)
        self._rules = dict(controls=controls, source_sha256=source_sha256)
        _, p = prefix(self._rows, **self._rules)
        if (p is None or type(pool) is not target_batch._Pool or type(pool.budget) is not int
                or pool.budget != p["budget"]):
            raise ValueError("no matching pending slot")
        slot = next(s for s in controls.schedule("emg") if all(s[k] == p[k] for k in ("arm", "budget", "seed", "j")))
        a = p["attempt"]
        source = None if p["arm"] == "R" else source_sha256
        self._meta = dict(stage=slot["stage"], sessions=slot["sessions"], lr=slot["lr"],
                          run=f3.attempt_dir(slot["dir"], a), init_seed=p["seed"] + 1000 * a,
                          blank_bias=9.6, copy_head=slot["copy_head"], source_sha256=source)
        self._pending, self._pool = p, pool
        self._clock, self._controls, self._f3 = clock, controls, f3
        self.replay = None
        self._closed = False

        def setup():
            import torch

            if (torch.version.cuda or torch.version.hip or torch.get_default_device().type != "cpu"
                    or torch.get_default_dtype() != torch.float32 or torch.is_inference_mode_enabled()):
                raise ValueError("expected generated CPU float32 target")
            model, opt, state = open_slot(p.copy(), source)
            return _resume(model, opt, state, p, controls, f3)

        self.model, self.opt, self._draw, self._losses = clock.run("slot", setup, phase="target")

    @property
    def progress(self):
        return dict(pending=self._pending.copy(), draw=self._draw.copy(),
                    step=len(self._losses), losses=self._losses.copy())

    def step(self):
        """One clock admission includes packing, augmentation and the update."""
        p, k = self._pending, len(self._losses)
        if k >= target_step._STEPS[p["budget"]]:
            raise ValueError("training already complete")

        def update():
            b = target_batch.pack(self._pool, p, k, e1=self._f3.e1, controls=self._controls)
            return target_step.target_step(self.model, self.opt, b, pending=p, step=k,
                                           skipped=self._losses.count(None), f3=self._f3)

        result = self._clock.run("step", update, phase="target")
        self._losses.append(result.loss)
        return result

    def finish(self, sessions, read_test, read_bins, *, metadata_sha256, test_sha256):
        """Charge prior, held scoring and applicable C1 separately. Replay on completion."""
        p, k = self._pending, len(self._losses)
        if self._closed or k != target_step._STEPS[p["budget"]]:
            raise ValueError("expected one completed, unscored fit")

        def admit(work):
            return self._clock.run("evaluation", work, phase="target")

        gate = admit(lambda: target_gate(self._pool, p, state=self.progress,
                                         controls=self._controls, f3=self._f3))
        if self._clock.signal:
            raise RuntimeError(self._clock.signal)
        training = self.model.training
        try:
            scores = target_eval.evaluate(self.model, sessions, self._pool, read_test, read_bins,
                                          pending=p, step=k, roster=self._roster, metadata_sha256=metadata_sha256,
                                          test_sha256=test_sha256, run_evaluation=admit, f3=self._f3)
        finally:
            self.model.train(training)
        self._closed = True
        if scores is None:
            return None
        attempt = session_report._snapshot(scores._replace(result=self._meta | gate | scores.result), self._roster)
        self.replay = prefix((*self._rows, attempt.result), **self._rules)
        return attempt
