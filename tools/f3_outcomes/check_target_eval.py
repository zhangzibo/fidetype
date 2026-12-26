"""Opt-in parity checks on generated held trials and a tiny CPU token emitter."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest


def emitter(bad_pass=None):
    class Model(torch.nn.Module):
        passes = 0

        def forward(self, x, ds, sess):
            assert ds == "h2" and not self.training and not torch.is_grad_enabled()
            self.passes += 1
            # Channel zero has training mean = session index and SD floor 0.1.
            ids = (x[:, :, 0] * 0.1).round().long().abs()
            lp = torch.nn.functional.one_hot(ids, 98).float().log_softmax(-1)
            if self.passes == bad_pass:
                lp[0, 0, 0] = torch.nan
            return lp

    return Model()


def fixture():
    sessions, train, bins, spans = [], {}, {}, {}
    for i, (date, count) in enumerate(zip(h._DATES, h._COUNTS)):
        offsets = np.cumsum([0] + [4 + k % 3 for k in range(count)])
        ts = np.arange(offsets[-1] + 1) * 0.02
        trials = []
        for k, (lo, hi) in enumerate(zip(offsets, offsets[1:])):
            key = h.Key(date, k, i * 100 + k)
            trials.append(h.Trial(key, ts[lo], ts[hi]))
            spans[key] = (lo, hi)
            x = np.full((hi - lo, 192), i, np.uint8)
            if k < 3:
                train[key] = "a"
            elif k >= count - 10:
                x[:4, 0] += np.array([1, 0, 1, 15], np.uint8)
            bins[key] = x
        sessions.append(h.Session(date, ts, tuple(trials)))
    sessions = tuple(sessions)
    pool = target_batch.prepare(sessions, 3, lambda k: (k, train[k]), lambda k, lo, hi: (k, bins[k]),
                                metadata_sha256=h.metadata_digest(sessions),
                                prefix_sha256=h.reference_digest(tuple(train.items())), f3=f3)
    keys = [t.key for s in sessions for t in s.trials[-10:]]
    return sessions, pool, keys, bins, spans


class Checks(unittest.TestCase):
    def setUp(self):
        self.reads, self.gates = [], 0
        self.truth = {k: "xyz" if i < 35 else ">>~" for i, k in enumerate(keys)}

    def run_eval(self, *, j=None, model=None, **changes):
        def gate(work):
            self.gates += 1
            return work()

        def read(k, lo, hi):
            self.assertEqual((lo, hi), spans[k])
            self.reads.append(k)
            return k, bins[k]

        args = dict(model=model or emitter(), sessions=sessions, pool=pool, step=500,
                    pending=dict(arm="E0", budget=3, seed=62, attempt=2, j=j),
                    metadata_sha256=h.metadata_digest(sessions),
                    test_sha256=h.reference_digest(tuple(self.truth.items())),
                    roster=tuple((k.uid, len(self.truth[k])) for k in keys),
                    read_test=lambda k: (k, self.truth[k]), read_bins=read,
                    run_evaluation=gate, f3=f3)
        return evaluate(**(args | changes))

    def test_exact_threshold_and_frozen_shuffle(self):
        result = self.run_eval()
        self.assertEqual((self.gates, self.reads), (2, keys))
        self.assertEqual(result.result["test_cer_final"], 0.70)
        self.assertIs(type(result), session_report.Attempt)
        ids = list(range(50))
        held = SimpleNamespace(frames=lambda i: bins[keys[i]].repeat(2, 0),
                               length=[2 * len(bins[k]) for k in keys],
                               tgt=[e1.encode("xyz" if i < 35 else "  .") for i in ids],
                               meta=[dict(date=k.date) for k in keys])
        env = SimpleNamespace(h2=held, device="cpu", max_frames=lambda: 24000)
        for control, rows, seed, field in (("normal", result.trials, None, "test_cer_final"),
                                            ("C1", result.c1, 12345, "c1_shuffled_cer")):
            raw = f3.evaluate(env, emitter(), ids, [i // 10 for i in ids],
                              torch.tensor(pool.mean), torch.tensor(pool.std), shuffle_seed=seed)
            self.assertEqual(result.result[field], raw["cer"])
            self.assertEqual(rows, tuple(Row("E0", 3, 62, i, keys[i].uid, 3, raw["edits"][i],
                                             2, control, None) for i in ids))
        self.assertNotEqual([r.edits for r in result.trials], [r.edits for r in result.c1])

    def test_above_threshold_pools_characters(self):
        self.truth[keys[0]] = "xyzu"
        out = self.run_eval()
        self.assertEqual((self.gates, out.c1, out.result), (1, (), {"test_cer_final": 106 / 151}))

    def test_c2_keeps_truth_without_shuffle(self):
        for j in range(3):
            out = self.run_eval(j=j)
            self.assertEqual((out.c1, out.result), ((), {"test_cer_final": 0.70}))
            self.assertTrue(all(r.control == "C2" and r.draw == j for r in out.trials))
        self.assertEqual(self.gates, 3)

    def test_incomplete_nonfinite_pass(self):
        for bad in (1, 2):
            model = emitter(bad)
            self.assertIsNone(self.run_eval(model=model))
            self.assertEqual(model.passes, bad)
            self.assertFalse(model._forward_hooks)

    def test_cap_blocks_each_pass_separately(self):
        limit = 24 * 3600 * 10**9
        for left in (0, 1):
            now = 0
            clock = Clock(lambda: now, state=dict(phase="target", source_ns=10, total_ns=limit - left))

            def gate(work):
                def charged():
                    nonlocal now
                    now += 1
                    return work()
                return clock.run("evaluation", charged, phase="target")

            model = emitter()
            with self.assertRaisesRegex(RuntimeError, "cap"):
                self.run_eval(model=model, run_evaluation=gate)
            self.assertEqual(model.passes, left)
            self.assertEqual(self.reads, keys if left else [])

    def test_refuse_before_held_access(self):
        def forbidden(*args):
            self.fail("unexpected held input")

        for change in (dict(step=499), dict(step=501), dict(step=500.0), dict(pool=pool._replace(budget=12)),
                       dict(pool=pool._replace(std=pool.std * 0)), dict(sessions=sessions[::-1]),
                       dict(metadata_sha256="0" * 64), dict(roster=[(k.uid, 3) for k in reversed(keys)]),
                       dict(roster=[(k.uid, 3) for k in keys[:-1]])):
            with self.assertRaises(ValueError):
                self.run_eval(read_test=forbidden, read_bins=forbidden, **change)
        self.assertEqual(self.gates, 0)

    def test_bad_truth_or_observed_bins(self):
        with self.assertRaises(ValueError):
            self.run_eval(read_test=lambda k: (k, "abc"))
        with self.assertRaises(ValueError):
            self.run_eval(read_test=lambda k: (sessions[0].trials[0].key, self.truth[k]))
        self.assertFalse(self.reads)
        for reader in (lambda k, lo, hi: (keys[1], bins[k]), lambda k, lo, hi: (k, bins[k][1:])):
            with self.assertRaises(ValueError):
                self.run_eval(read_bins=reader)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import h2_admission as h, session_report, target_batch
    from tools.f3_outcomes.check_session_target import _isolated, EXP, F3
    from tools.f3_outcomes.session_clock import Clock
    from tools.f3_outcomes.session_pair import Row
    from tools.f3_outcomes.target_eval import evaluate

    ed = _isolated(EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py",
                   ("greedy", "levenshtein"), np=np, BLANK=0)
    e1 = _isolated(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py",
                   ("collate", "encode", "decode", "pooled_cer"), np=np, VOCAB=h.VOCAB, TOK=h._TOKENS)
    f3 = _isolated(F3 / "f3s.py", ("evaluate", "normalise", "norm_stats"), torch=torch, np=np, e1=e1, ED=ed)
    sessions, pool, keys, bins, spans = fixture()
    unittest.main(argv=["check_target_eval"])
