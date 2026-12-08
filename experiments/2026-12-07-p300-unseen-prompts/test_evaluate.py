import importlib.util
from pathlib import Path

import numpy as np
import pytest

from fidetype.adapters.bigp3bci import synthetic_run
from fidetype.demo.p300_speller import Subject

spec = importlib.util.spec_from_file_location("p300_unseen", Path(__file__).with_name("evaluate.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_pooled_word_split_and_normal_scoring():
    rng = np.random.default_rng(73)

    def run(word):
        return synthetic_run(word, rng, sequences=2, n_channels=3)

    subjects = [Subject("one", [run(w) for w in ("ABAB", "BABA", "AAAA")], [run("BBBB"), run("AC")]),
                Subject("two", [run(w) for w in ("ABAB", "BABA", "BBBB")], [run("AAAA"), run("CA")])]
    selected, totals = module.select(subjects)
    assert totals["calibration_words"] == 4 and totals["eligible_runs"] == 2
    assert [s.test[0].target_text() for s in selected] == ["AC", "CA"]
    out = module.score(subjects)
    assert out["test_characters"] == out["commits"] + out["offers"] + out["withholds"] == 4
    assert out["wrong_per_item"] == out["wrong_commits"] / 4
    lo, hi = out["participant_hoeffding_95"]
    assert 0 <= lo <= out["wrong_per_item"] <= hi <= 1
    subjects[0].test.pop()
    with pytest.raises(ValueError, match="equally exposed"):
        module.score(subjects)
