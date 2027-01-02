"""Exercise the SDK guards with generated JSON, CTC frames, lexicon and scores."""

from contextlib import ExitStack
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from pytest import MonkeyPatch

import score

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments/weaker-noise-controls"))
try:
    import decoder_v2
    import guards_v2
    from fluency_v2 import FrozenFluency
    from test_decoder_v2 import A0, B0, B1
    from test_guards_v2 import setup_files
    from word_decoder_v2 import _WordRoute, PhonemeWordDecoder, PronLexicon
finally:
    sys.path.pop(0)


def _fixtures(stack, decoder):
    tmp = Path(stack.enter_context(TemporaryDirectory(dir=Path(__file__).parent)))
    monkey = stack.enter_context(MonkeyPatch.context())
    entries = setup_files(decoder, tmp, monkey)
    # Use the existing generated guard recipe and generated pipeline settings.
    monkey.setattr(decoder_v2, "GROUNDING_NAME", "fixture")
    resources = {
        f"{decoder_v2.P5}/config.json": {
            "arms": dict(A0_ngram=A0, B0_rescore=B0, B1_rescore_G=B1),
            "grounding": dict(max_variants=16, demote_margin=1.)},
        decoder_v2.RESULTS[decoder]: {"ground_prep": dict(tau=.1, llm_weight=.5)},
    }
    monkey.setattr(decoder_v2, "_pinned", lambda commit, path: resources[path])
    lex = PronLexicon({"left": ["a"], "right": ["b"]})
    word = PhonemeWordDecoder(lex, {"left": -1., "right": -1.})
    route = _WordRoute(dict(beam=4, n_best=4, prune_topk=3), word)
    scores = {" ".join(words): sum(-1 if w == "left" else -9 for w in words)
              for size in range(4) for words in product(("left", "right"), repeat=size)}
    scorer = FrozenFluency(scores, model_path=None)
    pipe = decoder_v2.FrozenDecoderPipeline(decoder, lexicon=lex, decoder=route,
                                             scorer=scorer, p5_cache={})
    guards, failures = guards_v2.build_guards(decoder, pipe, repo_root=tmp / "repo",
                                              derived_root=tmp / "derived")
    if failures or set(guards) != set(entries):
        raise AssertionError(failures)
    return guards, scores


class GeneratedScoring(unittest.TestCase):
    def check_audit(self, log, result, n):
        # Independently reconstruct pairs and transitions from SDK decisions.
        self.assertEqual(len(log), 4 * n)
        texts = [r["shown"][0] if r["action"] == "COMMIT" else None for r in log]
        real, low, high = (texts[k:3 * n:3] for k in range(3))
        truth = (["left", "left", "right", "right"] * n)[:n]
        for key, mixed in (("noise_mix_5", low), ("noise_mix_10", high)):
            level = result["levels"][key]
            wrong = [b is not None and b != t for b, t in zip(mixed, truth, strict=True)]
            self.assertGreater(sum(wrong), 0)
            self.assertEqual(level["wrong_commits"], sum(wrong))
            self.assertEqual(level["correct_commits"], sum(b == t for b, t in zip(mixed, truth)))
            self.assertEqual(level["fluent_unsupported"]["llm-table"],
                             sum(b == "left" and w for b, w in zip(mixed, wrong)))
            for r, s in product((0, 1), repeat=2):
                self.assertEqual(level["paired"][f"n{r}{s}"],
                                 sum((a is not None) == r and b == s for a, b in zip(real, wrong)))
        tracks = [real, low, high, texts[3 * n:]]
        for a, b, step in zip(tracks[:-1], tracks[1:], result["commit_transitions"], strict=True):
            self.assertEqual(step["gained"], sum(x is None and y is not None for x, y in zip(a, b)))
            self.assertEqual(step["lost"], sum(x is not None and y is None for x, y in zip(a, b)))

    def test_sdk_rosters(self):
        for decoder in ("t15", "m413", "t12"):
            with self.subTest(decoder=decoder), ExitStack() as stack:
                guards, table = _fixtures(stack, decoder)
                split, n, _ = score.check.metadata.SPLITS[decoder]
                report = score.score_generated(decoder, guards, table=table, threshold=-3.)
                self.assertTrue(report["generated"])
                self.assertEqual(report["split"], split)
                self.assertEqual(report["failures"], {})
                self.assertEqual(set(report["systems"]), set(guards))
                for name, result in report["systems"].items():
                    self.check_audit(guards[name].audit_log, result, n)
                    self.assertEqual(result["n"], n)
                    self.assertEqual(set(result["levels"]), {"noise_mix_5", "noise_mix_10"})
                    for level in result["levels"].values():
                        p = level["paired"]
                        self.assertEqual(sum(p[k] for k in ("n00", "n10", "n01", "n11")), n)
                        self.assertEqual(p["n01"] + p["n11"], level["wrong_commits"])
                        self.assertEqual(level["fluent_unsupported"]["conservative"], level["wrong_commits"])
                public = json.dumps(report, allow_nan=False)
                for token in ("left", "right", str(Path(__file__).parent), "tcfg-"):
                    self.assertNotIn(token, public)


class Script:
    def __init__(self, actions=()):
        self.actions = iter(actions)
        self.inputs = []

    def decide(self, x, *, utterance_id):
        self.inputs.append(x.copy())
        x.fill(0)
        action = next(self.actions, None)
        if isinstance(action, Exception):
            raise action
        if action is None:
            return {"action": "withhold"}
        if action == "offer":
            return {"action": action}
        return {"action": "commit", "text": action}


class Pairing(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(score.check.metadata.SPLITS, t15=("val_select", 4, {"val_select"})))
        self.guards = {name: Script() for name in score.ROSTER[score.SETS["t15"][:2]][1]}
        self.first, self.second, self.third = self.guards
        self.table = {"left": -1., "right": -9.}

    def replay(self):
        return score.score_generated("t15", self.guards, table=self.table, threshold=-3.)

    def test_exact_pairs_and_generated_endpoint(self):
        # Clean, 5%, 10% per trial. The four 25% decisions follow replay.
        self.guards[self.first] = Script([
            "left", "right", None, "right", "offer", " left ",
            "offer", "left", "right", None, None, None,
            None, None, "right", "right"])
        result = self.replay()
        self.assertFalse(result["failures"])
        one = result["systems"][self.first]
        low, high = (one["levels"][k] for k in ("noise_mix_5", "noise_mix_10"))
        self.assertEqual([low["paired"][k] for k in ("n00", "n10", "n01", "n11")], [1] * 4)
        self.assertEqual(low["fluent_unsupported"], {"llm-table": 1, "conservative": 2})
        self.assertEqual((high["correct_commits"], high["wrong_commits"]), (2, 0))
        self.assertEqual([(t["gained"], t["lost"]) for t in one["commit_transitions"]], [(1, 1)] * 3)
        zero = result["systems"][self.second]["levels"]["noise_mix_5"]
        self.assertIsNone(zero["wrong_among_commits"]["value"])
        self.assertEqual(zero["paired"]["verdict"], "insufficient evidence")
        rng = np.random.default_rng([0, 13])
        for i in range(4):
            x = score._scores(i, 41)
            q = score.hb.noise_matrix(rng, *x.shape, noise=.05)
            for guard in self.guards.values():
                for index, strength in ((3 * i, 0), (3 * i + 1, .05), (3 * i + 2, .10), (12 + i, .25)):
                    expected = score.hb.mix_noise(x, q, strength) if strength else x
                    np.testing.assert_array_equal(guard.inputs[index], expected)

    def test_failures_drop_all_partial_results_for_that_guard(self):
        self.guards[self.first] = Script(["left"] * 11 + [OSError("private sentinel")])
        self.guards[self.second] = Script([None] * 14 + [False])
        result = self.replay()
        self.assertEqual(set(result["systems"]), {self.third})
        self.assertEqual(set(result["failures"]), {self.first, self.second})
        self.assertEqual([len(g.inputs) for g in self.guards.values()], [12, 15, 16])
        self.assertNotIn("sentinel", json.dumps(result))

    def test_missing_guard_and_invalid_fluency_are_local(self):
        del self.guards[self.first]
        for bad in (None, False, np.inf, np.nan):
            with self.subTest(bad=bad):
                self.table["right"] = bad
                self.guards[self.second] = Script(["right"])
                result = self.replay()
                self.assertEqual(set(result["systems"]), {self.third})
                self.assertEqual(set(result["failures"]), {self.first, self.second})

    def test_other_decoder_guard_rejected_before_decoding(self):
        self.guards["m4-13-p15-05-A0_ngram"] = Script()
        with self.assertRaises(ValueError):
            self.replay()
        self.assertFalse(any(g.inputs for g in self.guards.values()))

    def test_corrupt_shared_mix_aborts(self):
        mix = score.hb.mix_noise
        for level in (.05, .10, .25):
            with self.subTest(level=level), patch.object(
                score.hb, "mix_noise", lambda x, q, v: mix(x, q, .5 if v == level else v)
            ):
                with self.assertRaises(ValueError):
                    self.replay()

    def altered_replay(self, change):
        replay = score.check._load("replay_v2")
        original = replay.replay_records

        def changed(*args):
            for name, row in original(*args):
                if name == self.first:
                    yield from ((name, event) for event in change(row))
                else:
                    yield name, row

        replay.replay_records = changed
        with patch.object(score.check, "_load", return_value=replay):
            return self.replay()

    def test_incomplete_or_misaligned_replay_is_local(self):
        def wrong_item(row):
            if row.item == 1 and row.track == "noise_mix_5":
                row.item = 2
            return [row]

        expected = self.replay()["systems"]
        del expected[self.first]
        for case, change in (
            ("missing track", lambda row: [] if row.track == "noise_mix_5" else [row]),
            ("wrong item", wrong_item),
            ("missing last", lambda row: [] if row.item == 3 and row.track == "noise_mix_10" else [row]),
            ("duplicate", lambda row: [row, row] if row.item == 1 else [row]),
        ):
            with self.subTest(case=case):
                self.guards[self.first] = Script(["left"] * 12)
                result = self.altered_replay(change)
                self.assertEqual(result["systems"], expected)
                self.assertEqual(set(result["failures"]), {self.first})
                self.assertEqual(len(self.guards[self.first].inputs), 12)

    def test_wrong_trial_index_cannot_score(self):
        def wrong_trial(row):
            if row.track == "noise_mix_5":
                row.language_trial = (row.item + 1) % 4
            return [row]

        result = self.altered_replay(wrong_trial)
        self.assertEqual(set(result["systems"]), {self.second, self.third})
        self.assertEqual(set(result["failures"]), {self.first})
