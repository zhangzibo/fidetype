"""Whole-command tests using generated JSON only, without fitting or opening private results."""
import hashlib
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest

from fidetype.benchmark.scoring import control_block
from fidetype.benchmark.timing_only import paired_accuracy

app = runpy.run_path(str(Path(__file__).with_name("card_report.py")))["main"].__globals__


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def counts(n, clusters, hits=80, noise=20):
    return dict(n=n, clusters=clusters, real_correct=hits, timing_only_correct=noise,
                real_accuracy=hits/n, timing_only_accuracy=noise/n, difference=(hits-noise)/n,
                paired_cluster_ci95=[0, .25], timing_ambiguous=True)


def diagnostic(track, regime, n, clusters):
    return dict(track=track, regime=regime, split_digest="fixture", metric=app["METRIC"], seed=0,
                cluster="run" if track == "kt-semg" else "participant", **counts(n, clusters))


def policy(archive, folder, stem, key, pin, data, units):
    # Let the v0.2 scorer construct both passing and failing control records.
    real = SimpleNamespace(id="fixture", clusters={}, edits_c=0, n_c=1)
    null = SimpleNamespace(id="fixture", edits_c=1, committed=stem.endswith("always-commit"))
    controls = control_block([real], {"zeros": [null], "shuffled": [null]}, "trial", B=5)
    card = dict(schema="fidetype.benchmark.result/0.2", entry_id=stem, track=data["track"],
                regime=data["regime"], sources=[stem], track_info={"split_digest": "fixture"},
                controls=dict(basis={}, **controls),
                decoder={"name": "fixture"}, policy={"name": key},
                metrics={"sample": 1}, status="scored" if controls["passed"] else "scored: controls failed",
                coverage=dict(n_scored_units=units, n_covered=units, partial=False), n_trials=units)
    digest = write(archive / (stem + ".json"), card)
    obs = dict(data, submission_sha256=pin)
    if folder is not None:
        write(folder / (key + "-card.json"), dict(card, decoder_timing_control=obs))
    return digest, obs


@pytest.fixture
def generated(tmp_path, monkeypatch):
    here = tmp_path / "repo/experiments" / app["HERE"].name
    archive = tmp_path / "repo/cards"
    base = tmp_path / "derived" / here.name
    kt = base / "kt-registered-01/result"
    tor = base / "toronto-registered-01/result"
    meg = base / "meg-registered-01/aggregate.json"
    monkeypatch.setitem(app, "HERE", here)
    monkeypatch.setitem(app, "ARCHIVE", archive)

    for filename, (_, file, _, pin) in app["leaderboard"]._TIMING_ARCHIVES.items():
        stem = filename[:-5]
        sha, obs = policy(archive, None, stem, stem, pin,
                          diagnostic("emg2qwerty", "personalised", 479484, 104), 15867)
        monkeypatch.setitem(app["leaderboard"]._TIMING_ARCHIVES, filename, (sha, file, write(here / file, obs), pin))
    eeg = dict(track="bigp3bci-rc-lda", metric="held-out top-1 accuracy", cluster="participant",
               control="continuous-timing-only", seed=0, **counts(468, 13))
    eeg["paired_cluster_ci95"] = [.01, .25]
    eeg["timing_ambiguous"] = False
    monkeypatch.setitem(app, "EEG_SHA", write(here / "bigp3bci-timing-2026-12-12.json", eeg))

    d = diagnostic("kt-semg", "cross-session", 28863, 6)
    checks = {}
    for name, pin in app["KT"]["SUBMISSIONS"].items():
        policy(archive, kt, app["KT"]["PREFIX"] + name, name, pin, d, 172)
        checks[name] = dict(metrics_match=True, status_match=True)
    monkeypatch.setitem(app["KT"], "HISTORY", here / "history.json")
    write(app["KT"]["HISTORY"], dict(test_key_accuracy=80/28850))
    write(kt / "comparison.json", dict(policies=checks, historical_checks_passed=True, real_matches_history=True,
                                       historical_test_key_accuracy=80/28850, card_diagnostic=d,
                                       in_vocabulary_diagnostic=counts(28850, 6)))

    checks, diagnostics = {}, {}
    for code, regime in app["TOR"]["REGIMES"].items():
        diagnostics[code] = diagnostic("toronto-semg", regime, 17087, 19)
        for name, pin in zip(app["TOR"]["POLICIES"], app["TOR"]["PINS"][code]):
            stem = f"toronto-semg__cnn-{code}__{name}"
            policy(archive, tor, stem, stem, pin, diagnostics[code], 551)
            checks[stem] = True
    write(tor / "comparison.json", dict(diagnostics=diagnostics, historical_match=checks))

    scores = dict(lr=dict(val_acc=.3, val_nll=2.), mlp=dict(val_acc=.4, val_nll=3.))
    old = dict(chosen_model="mlp", model_selection=scores,
               decoder_metrics={k: dict(val={"all": {"key_acc": .3 if k == "lr" else .4}},
                                        test={"all": {"key_acc": 80/8423}}) for k in ("lr", "mlp", "real")})
    hist = here.parents[1] / app["INDEX"]["REPORT"]
    write(hist, old)
    raw = hist.read_bytes()
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    monkeypatch.setitem(app["INDEX"], "REPORT_BLOB", blob)
    choices = dict(real="mlp", timing_only="lr")
    val = dict(real=scores, timing_only={**scores, "mlp": dict(val_acc=.3, val_nll=2.)})
    write(meg, dict(track="spanishbcbl-sync", metric=app["METRIC"], cluster="participant",
                    seed=0, control="continuous-timing-only", historical_signal_identity="unverified",
                    historical_report_blob=blob, real_mismatches=["mlp.test.accuracy", "selected.test.accuracy"],
                    chosen=choices, validation=val, comparisons=dict(lr=counts(8423, 10),
                    mlp=counts(8423, 10, 90, 21), selected=counts(8423, 10, 90, 20))))
    return here, kt, tor, meg


def test_all_cards_and_distinct_scopes(generated, tmp_path, capsys):
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    assert app["main"](["--root", str(tmp_path)]) == 0
    report = capsys.readouterr().out
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    for name, n in (("KT LDA /", 2), ("emg2qwerty LDA /", 2), ("Toronto CNN", 9),
                    ("SpanishBCBL sync MEG CPU", 3), ("bigP3BCI", 1)):
        assert report.count(name) == n
    assert "28,850" in report and "28,863" in report and "selected MLP/LR" in report
    assert "separate synchronous CPU rerun" in report and "mlp.test.accuracy" in report
    assert "unverified" in report and "GPU predictions may differ" in report
    assert any("bigP3BCI" in line and "+12.82" in line and "no" in line for line in report.splitlines())
    assert any("always-commit" in line and "YES" in line and "FAIL" in line for line in report.splitlines())
    assert str(tmp_path) not in report


@pytest.mark.parametrize("real,noise", [(0, 1), (1, 0), (2, 1), (1, 2), (0, 0), (2, 2), (0, 2), (2, 0)])
def test_paired_resample_limits(real, noise):
    data = paired_accuracy([(2, real, noise), (2, real, noise)])
    assert app["row"]("fixture", data, 4, 2)
    # Keep the flag consistent with the interval so only the count bound can reject it.
    lo, hi = (-.9, -.1) if real > noise else (.1, .9)
    data.update(paired_cluster_ci95=[lo, hi], timing_ambiguous=lo <= 0)
    with pytest.raises(app["Incomplete"], match="interval"):
        app["row"]("fixture", data, 4, 2)


@pytest.mark.parametrize("case", [
    "missing", "duplicate", "duplicate-json", "swapped", "wrong-binding", "split",
    "public-pin", "eeg", "kt-withheld", "kt-history", "tor-withheld", "policy-drift",
    "summary-drift", "zero-limit", "bad-count", "missing-meg", "wrong-choice", "old-meg",
    "lost-mismatch", "wrong-selection", "bad-interval", "wrong-cohort", "redaction",
    "withheld-selected", "withheld-eligible", "coverage", "shuffled", "zeros", "null_commit",
    "missing-control", "hidden-pass", "impossible-selected",
])
def test_incomplete_report_never_prints_partial_scores(generated, tmp_path, capsys, case):
    here, kt, tor, meg = generated
    tor_card = tor / "toronto-semg__cnn-calib__trust-card.json"
    guard = kt / "guard-card.json"

    def change(path, *keys, value):
        obj = current = json.loads(path.read_bytes())
        for k in keys[:-1]:
            current = current[k]
        current[keys[-1]] = value
        write(path, obj)

    if case == "missing":
        tor_card.rename(tor.parent / "unfinished.json")
    elif case == "duplicate":
        (tor / "another-card.json").write_bytes(tor_card.read_bytes())
    elif case == "duplicate-json":
        guard.write_bytes(b'{"schema":"duplicate",' + guard.read_bytes()[1:])
    elif case == "swapped":
        guard.write_bytes((kt / "always-commit-card.json").read_bytes())
    elif case == "wrong-binding":
        change(tor_card, "decoder_timing_control", "submission_sha256", value="0"*64)
    elif case == "split":
        change(guard, "track_info", "split_digest", value="stale")
    elif case == "public-pin":
        change(here / "emg2qwerty-guard-timing-2026-12-12.json", "seed", value=1)
    elif case == "eeg":
        change(here / "bigp3bci-timing-2026-12-12.json", "n", value=42)
    elif case == "kt-withheld":
        change(kt / "comparison.json", "historical_checks_passed", value=False)
    elif case == "kt-history":
        change(kt / "comparison.json", "historical_test_key_accuracy", value=0.)
    elif case == "tor-withheld":
        change(tor / "comparison.json", "historical_match", "toronto-semg__cnn-calib__crc", value=False)
    elif case == "policy-drift":
        change(tor_card, "metrics", value={})
    elif case == "summary-drift":
        change(tor / "comparison.json", "diagnostics", "calib", "real_correct", value=3)
    elif case == "zero-limit":
        change(meg, "comparisons", "lr", "timing_ambiguous", value=False)
    elif case == "bad-count":
        change(meg, "comparisons", "lr", "real_correct", value=8424)
    elif case == "missing-meg":
        change(meg, "comparisons", value={})
    elif case == "wrong-choice":
        change(meg, "chosen", "timing_only", value="mlp")
    elif case == "old-meg":
        change(meg, "historical_report_blob", value="stale")
    elif case == "lost-mismatch":
        change(meg, "real_mismatches", value=[])
    elif case == "wrong-selection":
        change(meg, "comparisons", "selected", value=counts(8423, 10))
    elif case == "bad-interval":
        change(meg, "comparisons", "selected", "paired_cluster_ci95", value=[-1, float("nan")])
    elif case == "wrong-cohort":
        change(meg, "comparisons", "lr", "clusters", value=11)
    elif case == "redaction":
        change(meg, "real_mismatches", value=["private fixture text"])
    elif case == "withheld-selected":
        change(meg, "comparisons", "selected", "status", value="withheld")
    elif case == "withheld-eligible":
        change(kt / "comparison.json", "in_vocabulary_diagnostic", "status", value="withheld")
    elif case == "coverage":
        change(guard, "coverage", "n_scored_units", value=173)
        change(app["ARCHIVE"] / "kt-semg__lda-oracle__guard.json", "coverage", "n_scored_units", value=173)
    elif case in ("shuffled", "zeros", "null_commit"):
        # Agreement with an equally inconsistent archive must not be sufficient.
        change(guard, "controls", case, "status", value="fail")
        change(app["ARCHIVE"] / "kt-semg__lda-oracle__guard.json", "controls", case, "status", value="fail")
    elif case == "missing-control":
        change(kt / "always-commit-card.json", "controls", "zeros", "status", value="missing")
    elif case == "hidden-pass":
        change(kt / "always-commit-card.json", "controls", "null_commit", "status", value="pass")
    elif case == "impossible-selected":
        # Retain the validation choices and matching hit counts in both arms.
        change(meg, "comparisons", "mlp", value=dict(counts(8423, 10, 0, 21),
                                                     paired_cluster_ci95=[-.01, 0]))
        change(meg, "comparisons", "selected", value=dict(counts(8423, 10, 0, 20),
                                                          paired_cluster_ci95=[.001, .01], timing_ambiguous=False))
    assert app["main"](["--root", str(tmp_path)]) == 2
    result = capsys.readouterr()
    assert result.out == "" and "withheld" in result.err
    assert str(tmp_path) not in result.err and "private fixture text" not in result.err
