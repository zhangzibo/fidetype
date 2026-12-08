"""Tests for the bigP3BCI P300 speller adapter and the end-to-end demo (synthetic fixtures only)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from fidetype.adapters import bigp3bci as P
from fidetype.conformance import check
from fidetype.demo import p300_speller as D


def _run(word: str = "HELLO", seed: int = 0, **kw) -> P.P300Run:
    return P.synthetic_run(word, np.random.default_rng(seed), **kw)


def test_synthetic_run_layout():
    r = _run("HI", sequences=2)
    assert r.grid == (6, 6) and len(r.item_labels) == 36 and r.n_codes == 12 and r.n_trials == 2
    assert len(r.flash_samples) == 2 * 2 * 12
    assert r.flash_items.sum(axis=1).tolist() == [6] * len(r.flash_samples)  # a row or a column
    assert r.target_text() == "HI"
    # each target is lit by exactly 2 flashes per sequence (its row and its column)
    for k in range(2):
        f = r.flash_trial == k
        assert int(r.flash_items[f][:, r.trial_target[k]].sum()) == 4 == int(r.flash_is_target[f].sum())


def test_edf_round_trip(tmp_path):
    r = _run("NO", sequences=2)
    sig, labels = P.run_signals(r)
    p = P.write_edf(tmp_path / "x.edf", sig, labels, r.sample_rate)
    back = P.read_run(p)
    assert back.item_labels == r.item_labels and back.grid == r.grid
    assert back.channel_names == r.channel_names and back.sample_rate == pytest.approx(r.sample_rate)
    np.testing.assert_array_equal(back.flash_samples, r.flash_samples)
    np.testing.assert_array_equal(back.flash_codes, r.flash_codes)
    np.testing.assert_array_equal(back.flash_items, r.flash_items)
    np.testing.assert_array_equal(back.flash_trial, r.flash_trial)
    np.testing.assert_array_equal(back.flash_is_target, r.flash_is_target)
    np.testing.assert_array_equal(back.trial_target, r.trial_target)
    assert np.max(np.abs(back.eeg - r.eeg)) < 0.01 * float(np.ptp(r.eeg))  # 16-bit quantisation


def test_read_run_refuses_other_files(tmp_path):
    p = P.write_edf(tmp_path / "y.edf", np.zeros((256, 1)), ["EEG_Cz"], 128.0)
    with pytest.raises(ValueError, match="not a bigP3BCI speller file"):
        P.read_run(p)


def test_find_runs(tmp_path):
    r = _run("A", sequences=1)
    sig, labels = P.run_signals(r)
    for phase, name in (("Train", "A_01_SE001_RC_Train01.edf"), ("Test", "A_01_SE001_RC_Test06.edf")):
        d = tmp_path / "bigP3BCI-data" / "StudyA" / "A_01" / "SE001" / phase / "RC"
        d.mkdir(parents=True)
        P.write_edf(d / name, sig, labels, r.sample_rate)
    found = P.find_runs(tmp_path)
    assert list(found) == ["A_01"] and len(found["A_01"]["train"]) == 1 == len(found["A_01"]["test"])
    assert P.find_runs(tmp_path, paradigm="CB") == {}


def test_decoder_and_posteriors():
    rng = np.random.default_rng(1)
    train = [P.synthetic_run(w, rng, sequences=3, amplitude=3.0) for w in ("HELLO", "WATER", "MUSIC")]
    test = P.synthetic_run("BOOK", rng, sequences=3, amplitude=3.0)
    X = np.vstack([P.flash_features(r) for r in train])
    y = np.concatenate([r.flash_is_target for r in train])
    m = P.FlashLda.fit(X, y)
    assert m.m_target > m.m_nontarget
    lp = P.item_log_posteriors(test, m.llr(m.score(P.flash_features(test))))
    assert lp.shape == (4, 37) and np.allclose(np.exp(lp).sum(1), 1.0)
    assert [P.vocab(test)[i] for i in lp.argmax(1)] == list("BOOK")
    # one sequence gives less evidence than three
    lp1 = P.item_log_posteriors(test, m.llr(m.score(P.flash_features(test))), sequences=1)
    assert np.exp(lp1.max(1)).mean() < np.exp(lp.max(1)).mean()
    # no response anywhere: "no selection" wins
    lp0 = P.item_log_posteriors(test, np.full(len(test.flash_samples), -1.0))
    assert (lp0.argmax(1) == 36).all()
    nb = P.nbest(lp0[0], P.vocab(test), 3)
    assert nb[0][0] == "" and len(nb) == 3
    b = m.to_bytes()
    assert len(m.weights_sha256()) == 64 and isinstance(b, bytes)


def test_flash_lda_save_load(tmp_path):
    r = _run("YES", sequences=2)
    m = P.FlashLda.fit(P.flash_features(r), r.flash_is_target)
    sha = m.save(tmp_path / "w.npz")
    m2 = P.FlashLda.load(tmp_path / "w.npz")
    assert sha == m.weights_sha256()
    np.testing.assert_allclose(m2.score(P.flash_features(r)), m.score(P.flash_features(r)))


def test_write_replay_is_conformant_and_has_no_truth(tmp_path):
    r = _run("HELP", sequences=2)
    lp = P.item_log_posteriors(r, np.where(r.flash_is_target, 2.0, -1.0))
    p = tmp_path / "s.jsonl"
    n = P.write_replay(p, r, lp, sequences=2, meta=P.stream_meta(r, sequences=2, weights_sha256="0" * 64,
                                                                 stream_id="test-stream"))
    assert n == 4
    evs = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
    types = [e["type"] for e in evs]
    assert types[0] == "header" and types[-1] == "end"
    assert types.count(P.STIMULUS_EVENT) == len(r.flash_samples) and types.count("frame") == 4
    assert types.count("hypothesis") == 4 and types.count("segment_end") == 4
    hyps = D.read_hypotheses(p)
    assert [h[0][0] for h in hyps] == list("HELP")
    text = p.read_text(encoding="utf-8")
    assert "StimulusType" not in text and "HELP" not in text and "is_target" not in text
    assert check(p).level == "provenance"
    with pytest.raises(ValueError):
        P.write_replay(tmp_path / "bad.jsonl", r, lp[:, :-1])


def test_render():
    assert D.render(["commit", "offer", "withhold", "commit"], ["H", "I", None, "Sp"]) == "H(I)_ "
    assert P.item_text("Bs") == "[Bs]" and P.item_text("A") == "A"


def test_end_to_end_synthetic(tmp_path):
    subjects = D.synthetic_subjects(seed=0)
    s = D.run(subjects, out=tmp_path, null_trials=100, print_fn=lambda *a: None)
    assert s["dataset"] == "synthetic" and s["test_characters"] == sum(r.n_trials for x in subjects for r in x.test)
    assert s["commit_rate"] + s["offer_rate"] + s["withhold_rate"] == pytest.approx(1.0)
    assert 0 < s["commit_rate"] < 1 and s["wrong_commit_rate"] <= 0.1
    sh = s["controls"]["sequence-shuffle"]
    assert sh["seeds"] == D.N_SHUFFLE_SEEDS == len(sh["commits_per_seed"]) and sh["passed"]
    assert sh["seeds_passed"] >= D.MIN_PASS and s["controls"]["lag"]["passed"]
    for f in ("trust-config.json", "audit.jsonl", "results.json", "sheet.txt"):
        assert (tmp_path / f).is_file()
    files = sorted((tmp_path / "nts").glob("*.jsonl"))
    assert len(files) == sum(len(x.test) for x in subjects)
    assert json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))["config_id"] == s["config_id"]


def test_null_llrs_keep_values_and_break_timing():
    r = _run("HI", sequences=3)
    llr = np.arange(len(r.flash_samples), dtype=float)
    nt = np.array([-1.0, -2.0])
    v = D.null_llrs(r, llr, nt, np.random.default_rng(0), [np.random.default_rng(k) for k in range(3)])
    assert set(v) == {"sequence-shuffle#0", "sequence-shuffle#1", "sequence-shuffle#2", "lag", "no-attention"}
    assert not np.array_equal(v["sequence-shuffle#0"], v["sequence-shuffle#1"])
    v["sequence-shuffle"] = v["sequence-shuffle#0"]
    nc = r.n_codes
    for f in P.trial_flashes(r):
        for a in range(0, len(f), nc):  # a shuffle inside each sequence keeps the sequence's values
            blk = f[a:a + nc]
            assert sorted(v["sequence-shuffle"][blk]) == sorted(llr[blk])
        np.testing.assert_array_equal(v["lag"][f[1:]], llr[f[:-1]])
    assert not np.array_equal(v["sequence-shuffle"], llr)
    assert set(np.unique(v["no-attention"])) <= set(nt)


def test_decode_subject_uses_the_same_models_for_calibration_and_test():
    subj = D.synthetic_subjects(n_subjects=1, n_cal=4, n_test=5)[0]
    d = D.decode_subject(subj, None, 5, np.random.default_rng(0))
    assert [mi for _, _, mi in d.test_runs] == [0, 1, 2, 3, 0]
    assert len(d.weights_sha256) == 4 and len(set(d.weights_sha256)) == 4
    assert all(len(v) == len(d.cal_texts) for v in d.nulls.values())


def test_refused_guard_types_nothing(tmp_path, monkeypatch):
    import fidetype.trust as ft

    def refuse(*a, **k):
        raise ft.NullControlError("calibration refused: test", [])

    monkeypatch.setattr(ft, "calibrate", refuse)
    lines = []
    s = D.run(D.synthetic_subjects(n_subjects=2, n_cal=3, n_test=1), out=tmp_path, print_fn=lines.append)
    assert s["guard_refused"] == "calibration refused: test" and s["commit_rate"] == 0 and s["offer_rate"] == 0
    assert all(u["calibration_status"] == "pooled guard refused" and u["commits"] == 0
               for u in s["per_user"].values())
    assert any(x.startswith("guard refused: ") for x in lines)
    assert (tmp_path / "results.json").is_file() and not (tmp_path / "trust-config.json").exists()


def test_main_synthetic_and_missing_data(tmp_path, capsys):
    assert D.main(["--synthetic"]) == 0
    assert "test characters" in capsys.readouterr().out
    assert D.main(["--data", str(tmp_path / "nothing")]) == 2


def test_rule_refuses_when_too_few_seeds_pass(tmp_path):
    # min_pass above the number of seeds: the rule can never be met, so the guard is refused
    subjects = D.synthetic_subjects(n_subjects=2, n_cal=3, n_test=1)
    s = D.run(subjects, n_shuffle_seeds=2, min_pass=3, null_trials=50, print_fn=lambda *a: None)
    assert s["guard_refused"].startswith("calibration refused: the sequence-shuffle control")
    assert s["commit_rate"] == 0 and s["controls"]["sequence-shuffle"]["seeds"] == 2


def test_participant_report_uses_only_original_ltt_items():
    from fidetype.trust.dropin import _split

    subjects = D.synthetic_subjects(n_subjects=2, n_cal=6, n_test=2, seed=11)
    s = D.run(subjects, n_shuffle_seeds=2, min_pass=1, null_trials=40, seed=11, print_fn=lambda _: None)
    check = s["participant_check"]
    assert check["minimum_ltt_zero_errors"] == 59 and check["minimum_ltt_one_participant_alone"] == 45
    sizes = [sum(len(r.trial_target) for r in u.train) for u in subjects]
    order = np.random.default_rng(11).permutation(sum(sizes))
    held = order[-_split(sum(sizes))[-1]:]
    assert [u["ltt_items"] for u in s["per_user"].values()] == [sum(held < sizes[0]), sum(held >= sizes[0])]
    assert sum(u["characters"] for u in s["per_user"].values()) == s["test_characters"]
    assert all(u["calibration_status"] in {"insufficient LTT items", "pooled guard refused"}
               for u in s["per_user"].values())


def test_synthetic_participants_can_pass_at_a_looser_target():
    subjects = D.synthetic_subjects(n_subjects=2, n_cal=10, n_test=2, seed=11)
    s = D.run(subjects, alpha=.3, delta=.2, n_shuffle_seeds=2, min_pass=1, null_trials=40,
              seed=11, print_fn=lambda _: None)
    assert s["guard_refused"] is None
    assert s["participant_check"]["minimum_ltt_zero_errors"] == 7
    assert all(u["calibration_status"] == "deployed threshold passes" for u in s["per_user"].values())
