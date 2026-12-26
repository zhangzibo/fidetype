"""Generated P15-67 §4 final-step evaluation. No fitting or file access.

Upstream verifies the completed model/attempt, training pool and raw bins,
pins the metadata, held reference digest and ordered (uid, length) roster
independently and keeps all inputs fixed. Supply the frozen f3s evaluator.
Use run_evaluation(work) to admit and charge each pass separately, e.g.
clock.run("evaluation", work, phase="target"). A refused gate must raise.

Merge the returned Attempt.result CER fields into the verified attempt
metadata before session_report replay. None means incomplete evidence,
including a nonfinite pass. Do not retain a partial attempt.
"""

from functools import cache
from types import SimpleNamespace

import numpy as np

from . import h2_admission as h2
from . import session_pair, session_report, target_batch, target_step


def _held(sessions, keys, roster, read_test, read_bins, test_sha256):
    truth = h2._references(keys, read_test, test_sha256)
    if tuple((k.uid, len(truth[k])) for k in keys) != roster:
        raise ValueError("held reference roster mismatch")
    frames = {}
    for s in sessions:
        for trial in s.trials[-10:]:
            lo, hi = map(int, np.searchsorted(s.timestamps, (trial.start, trial.stop)))
            observed, x = read_bins(trial.key, lo, hi)
            if (not h2._key(observed) or observed != trial.key or type(x) is not np.ndarray
                    or x.dtype != np.uint8 or x.shape != (hi - lo, 192)):
                raise ValueError("wrong held bins")
            frames[trial.key] = np.repeat(x, 2, axis=0)
    return SimpleNamespace(frames=frames.__getitem__, length={k: len(frames[k]) for k in keys},
                           tgt=truth, meta={k: {"date": k.date} for k in keys})


def evaluate(model, sessions, pool, read_test, read_bins, *, pending, step, roster,
             metadata_sha256, test_sha256, run_evaluation, f3):
    """Readers return (observed Key, raw cue) and (observed Key, uint8 20 ms bins)."""
    import torch

    if (not target_step._slot(pending) or type(step) is not int or step != target_step._STEPS[pending["budget"]]
            or type(pool) is not target_batch._Pool or pool.budget != pending["budget"]
            or any(type(a) is not np.ndarray or a.shape != (5, 192) or a.dtype != np.float32
                   or not np.isfinite(a).all() for a in (pool.mean, pool.std)) or (pool.std < 0.1).any()):
        raise ValueError("expected completed attempt and matching training moments")
    if (torch.version.cuda or torch.version.hip or torch.get_default_device().type != "cpu"
            or torch.is_autocast_enabled("cpu") or not isinstance(model, torch.nn.Module)):
        raise ValueError("expected generated CPU model")
    session_pair._references(roster)
    roster = tuple(roster)
    by_date, _ = h2._layout(sessions, h2.Pins(metadata_sha256, test_sha256))
    keys = h2._test(by_date)
    if [k.uid for k in keys] != [uid for uid, _ in roster]:
        raise ValueError("wrong held role or order")
    sess_of = {k: i // 10 for i, k in enumerate(keys)}
    mean, std = torch.tensor(pool.mean), torch.tensor(pool.std)

    @cache
    def env():
        # First access inside the gate. Both passes see identical held inputs.
        held = _held(sessions, keys, roster, read_test, read_bins, test_sha256)
        return SimpleNamespace(h2=held, device="cpu", max_frames=lambda: 24_000)

    def check_output(module, inputs, lp):
        # Frozen greedy uses argmax, which would silently accept NaNs.
        if (not torch.is_tensor(lp) or lp.shape != (*inputs[0].shape[:2], 98)
                or lp.dtype != torch.float32 or not torch.isfinite(lp).all()):
            raise FloatingPointError("invalid target emissions")

    def score(control):
        shuffle = 12345 if control == "C1" else None
        with model.register_forward_hook(check_output):
            try:
                raw = f3.evaluate(env(), model, keys, sess_of, mean, std, shuffle_seed=shuffle)
            except FloatingPointError:
                return None
        if not np.isfinite(raw["cer"]):
            return None
        rows = tuple(session_pair.Row(pending["arm"], pending["budget"], pending["seed"], i,
                                      k.uid, ref, edits, pending["attempt"], control, pending["j"])
                     for i, (k, ref, edits) in enumerate(zip(keys, raw["ref"], raw["edits"], strict=True)))
        cer = session_report._cer(rows, roster, pending, control)
        if cer != raw["cer"]:
            raise ValueError("inconsistent held CER")
        return rows, cer

    normal = pending["j"] is None
    first = run_evaluation(lambda: score("normal" if normal else "C2"))
    if first is None:
        return None
    trials, cer = first
    result = {"test_cer_final": cer}
    c1 = ()
    if normal and cer <= 0.70:
        shuffled = run_evaluation(lambda: score("C1"))
        if shuffled is None:
            return None
        c1, result["c1_shuffled_cer"] = shuffled
    return session_report.Attempt(result, trials, c1)
