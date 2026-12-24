"""Small generated trials only. Run with unittest discovery from the repo root."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import chain, islice
import json
import sys
import unittest
from unittest.mock import patch

import numpy as np

import check as audit


class FrameChecks(unittest.TestCase):
    def setUp(self):
        self.doc, self.trials, self.pin, self.pins = audit._generated("t12")

    def run_check(self):
        return audit.check(self.doc, self.trials, roster_sha256=self.pin, signal_sha256=self.pins)

    def reject(self):
        with self.assertRaisesRegex(ValueError, "^validation frame check failed$") as caught:
            self.run_check()
        self.assertIsNone(caught.exception.__context__)

    def test_demo_all_rosters_aggregate_only(self):
        out = StringIO()
        with patch.object(sys, "argv", ["demo"]), redirect_stdout(out):
            audit.main()
        expected = []
        for decoder, split, n, frames in (("t15", "val_select", 722, 1443),
                                          ("m413", "val_select", 722, 1443),
                                          ("t12", "trust_pool", 480, 960)):
            expected.append(dict(decoder=decoder, split=split, paired_rows=n,
                                 levels=["noise_mix_5", "noise_mix_10"], metadata_only=False,
                                 frames_per_track=frames, matrices_checked=3 * n))
        self.assertEqual(json.loads(out.getvalue()), dict(generated=True, checks=expected))

    def test_no_path_arguments_or_partial_report(self):
        out = StringIO()
        with patch.object(sys, "argv", ["demo", "private sentinel"]), redirect_stdout(out):
            with self.assertRaisesRegex(SystemExit, "^generated demo accepts no arguments$"):
                audit.main()
        with patch.object(sys, "argv", ["demo"]), redirect_stdout(out):
            with patch.object(audit, "check", side_effect=[{}, OSError("private sentinel")]):
                with self.assertRaisesRegex(SystemExit, "^generated frame check failed$"):
                    audit.main()
        self.assertEqual(out.getvalue(), "")

    def test_held_out_rejected_before_iteration(self):
        for decoder, split in (("t15", "val_eval"), ("m413", "val_eval"), ("t12", "test")):
            self.doc, self.trials, self.pin, self.pins = audit._generated(decoder)
            self.doc["split"] = split
            self.repin()
            self.reject()
            self.assertEqual(next(self.trials)[0], self.doc["tracks"]["real"][0][1])

    def repin(self):
        rows = self.doc["tracks"]["noise_mix_5"]
        raw = json.dumps([self.doc["decoder"], self.doc["split"], rows], separators=(",", ":"))
        self.pin = sha256(raw.encode()).hexdigest()

    def test_coordinated_draw_swap(self):
        for name in audit.TRACKS[1:]:
            rows = self.doc["tracks"][name]
            rows[0][4], rows[3][4] = rows[3][4], rows[0][4]
        self.reject()

    def test_wrong_draw_even_if_roster_rehashed(self):
        for name in audit.TRACKS[1:]:
            self.doc["tracks"][name][0][4] = "0" * 64
        self.repin()
        self.reject()

    def test_swapped_source_matrices_same_shape(self):
        start = list(islice(self.trials, 4))
        (a, x), (b, y) = start[0], start[3]
        start[0], start[3] = (a, y), (b, x)
        self.trials = chain(start, self.trials)
        self.reject()

    def test_reordered_source_keys(self):
        a, b = next(self.trials), next(self.trials)
        self.trials = chain([b, a], self.trials)
        self.reject()

    def test_missing_signal_pin(self):
        self.pins.popitem()
        self.reject()

    def test_supplied_text(self):
        self.trials = chain([(*next(self.trials), "generated")], self.trials)
        self.reject()

    def test_draw_drift_below_mixed_precision(self):
        draw = audit.hb.noise_matrix

        def changed(*args, **kwargs):
            q = draw(*args, **kwargs)
            q[0, 0] = np.nextafter(q[0, 0], 0)
            return q

        with patch.object(audit.hb, "noise_matrix", changed):
            self.reject()

    def test_wrong_mix_at_second_level(self):
        mix = audit.hb.mix_noise
        with patch.object(audit.hb, "mix_noise", lambda x, q, level: mix(x, q, 0.05)):
            self.reject()

    def test_short_input(self):
        self.trials = islice(self.trials, 479)
        self.reject()

    def test_extra_input(self):
        self.trials = chain(self.trials, [next(audit._generated("t12")[1])])
        self.reject()

    def test_late_input_error_is_private(self):
        def broken():
            yield from original
            raise OSError("private sentinel")

        original = self.trials
        self.trials = broken()
        self.reject()

    def altered_replay(self, wrap):
        replay = audit._load("replay_v2")
        replay.replay_records = wrap(replay.replay_records)
        with patch.object(audit, "_load", return_value=replay):
            self.reject()

    def test_wrong_signal_digest(self):
        self.pins[next(iter(self.pins))] = "0" * 64
        self.reject()

    def test_swapped_frames_at_guard_only(self):
        def wrap(produce):
            def run(xs, refs, guards):
                decide = guards["check"].decide
                guards["check"].decide = lambda x, **kw: decide(x[::-1], **kw)
                yield from produce(xs, refs, guards)
            return run
        self.altered_replay(wrap)

    def test_records_without_guard_checks(self):
        def skipped(xs, refs, guards):
            for i, _ in enumerate(xs):
                for track in audit.TRACKS:
                    yield "check", audit.hb.Record(track, i, i, i, "withhold", None, "")
        self.altered_replay(lambda produce: skipped)

    def test_incomplete_events(self):
        self.altered_replay(lambda produce: lambda *args: islice(produce(*args), 1439))

    def test_missing_exhaustion_check(self):
        self.altered_replay(lambda produce: lambda *args: islice(produce(*args), 1440))

    def test_mislabeled_event(self):
        def wrap(produce):
            def run(*args):
                for name, event in produce(*args):
                    event.track = "noise_mix_10"
                    yield name, event
            return run
        self.altered_replay(wrap)

    def test_producer_exception_after_last_event(self):
        def wrap(produce):
            def run(*args):
                yield from produce(*args)
                raise RuntimeError("private sentinel")
            return run
        self.altered_replay(wrap)
