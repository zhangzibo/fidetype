"""Generated draw summaries and checkpoint folders only."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import draw_holdout as D
import report_holdout as R


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    own = tmp_path / "t15-calho"
    folder = own / "draw-inputs"
    folder.mkdir(parents=True)
    source = tmp_path / "m4-01-02-lookahead"
    source.mkdir()
    monkeypatch.setattr(R.H, "DERIVED_ROOT", tmp_path)
    # Only labels and known-label masks exist. No logits or signal arrays.
    texts = {"train": ["word a", "other", "word b"], "val_select": ["new one"],
             "val_eval": ["word a"] * 3 + ["word b"] * 2 + ["new one"] * 7}
    D.H._write_json(source / "sessions.json", ["s"])
    D.H._write_json(source / "texts.json", {"s": texts})
    fields = {}
    for part, rows in texts.items():
        fields[part + "_n"] = len(rows)
        fields[part + "_known"] = np.ones(len(rows), dtype=bool)
    np.savez(source / "s.npz", **fields)
    split = dict(rule=dict(tune_rule=5, holdout=2, holdout_sentences_also_in_kept_train=0),
                 holdout=["s|train|1", "s|train|2"], tune=["s|train|1"],
                 calibration_holdout=["s|train|2"])
    split_sha = D.H._write_json(own / "split.json", split)
    binding = dict(source=D.H.tune_source_version(source), split_sha256=split_sha, checkpoint_sha256="b"*64)
    D.H._write_json(folder / "fit-receipt.json", dict(binding=binding, fit_sha256="c"*64))
    return own


def make_summary(own, *, refusals=0, bins=20, wrong=False, per=.1410):
    signature = "d"*64
    texts = json.loads((own.parent / "m4-01-02-lookahead/texts.json").read_bytes())["s"]["val_eval"]
    evaluation = [D.Trial(str(i), t, "p", bins) for i,t in enumerate(texts)]
    n = len(evaluation)
    summary = {"provenance": dict(input_signature=signature, fit_sha256="c"*64,
                                  split_sha256=D.sha(own / "split.json"), holdout_checkpoint_sha256="b"*64,
                                  reference_checkpoint_sha256=D.F.D.REFERENCE_SHA256), "greedy_per": per}
    swapped = D.HB.paired_swap_test("1" * n, "0" * n)
    assert swapped["verdict"] == "pass"
    for arm in R.ARMS:
        records = []
        for k in range(1,121):
            refused = k > 120 - refusals
            score = ({"refused": True} if refused else
                     dict(committed=[True]*n, correct=[not wrong]*n, committed_words=[2]*n,
                          guarantee=dict(method="ltt", alpha=.05, delta=.1, n_cal=1000)))
            row = dict(arm=arm, k=k, seed=D.H.draw_seed(arm,k), ltt_groups=9, part_sizes=[10,10,10],
                       score=score, secret_fixture_annotation="discard generated marker")
            if k == 1 and arm == "A" and not refused:
                row.update(swapped=swapped, pool_wrong_rate={"train":0., "val_select":.1})
            records.append(row)
        summary[arm] = D.summarize(records,evaluation)
    a = summary["A"]
    summary["rules"] = dict(P1=a["primary"]["lower_above_reference"], P2=per <= .1410,
                            P3=a["null_pass"] >= 114, S=a["mean_wrong_rate"] <= .05)
    path = own/"draws"/signature
    path.mkdir(parents=True,exist_ok=True)
    D.H._write_json(path/"summary.json",summary)
    return path, summary


@pytest.mark.parametrize(("opts","expected"), [
    ({}, "A"), ({"per":.1410001}, "A'"), ({"refusals":6}, "B"), ({"bins":8000}, "C"),
    ({"refusals":2, "bins":1430}, None),
    ({"refusals":7}, "X"), ({"wrong":True}, "X"), ({"refusals":120}, "X")])
def test_terminal_outcome(prepared, monkeypatch, opts, expected):
    monkeypatch.setattr(R,"EVAL_COUNT",12)
    path, summary = make_summary(prepared, **opts)
    result = R.report(path, final_overlaps=True)
    assert result["outcome"] == expected
    if expected is None:
        assert "both A and C" in result["reason"]
    assert result["rules"] == summary["rules"]
    for arm in R.ARMS:
        assert result["arms"][arm]["interval_wpm"] == summary[arm]["primary"]["interval"]
        assert result["arms"][arm]["sentence_cluster_interval_wpm"] == summary[arm]["sentence_cluster_interval"]
    assert result["measured_between_draw_sd_wpm"] == summary["A"]["primary"]["sd_between_draws"]
    assert result["projected_between_draw_sd_wpm"] == .47
    assert result["final_split_overlap"]["holdout_groups_in_kept_train"] == 0
    assert result["final_split_overlap"]["label_overlap_counts"] == dict(
        eval_items_in_original_train=5, eval_items_in_kept_train=3, eval_groups_in_kept_train=1,
        pool_groups_in_eval=2, eval_items_in_pool=9, tune_groups_in_pool=0)
    assert "discard generated marker" not in json.dumps(result)
    assert "test a" not in R.markdown(result)
    if opts.get("refusals") == 120:
        assert result["draw_1_swapped"] is None and result["draw_1_pool_wrong_rates"] is None


def test_report_cli_absent_and_conflicting_evidence(prepared, monkeypatch, capsys):
    monkeypatch.setattr(R,"EVAL_COUNT",12)
    path, s = make_summary(prepared)
    capsys.readouterr()
    assert R.main([str(path)]) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["final_split_overlap"]["label_overlap_counts"] is None
    assert R.main([str(path),"--format","markdown"]) == 0
    assert "**A**" in capsys.readouterr().out
    with monkeypatch.context() as stale:
        stale.setattr(R.H, "tune_source_version", lambda _: [])
        with pytest.raises(ValueError,match="source metadata"):
            R.report(path,final_overlaps=True)
    (prepared/"split.json").write_text("{}")
    with pytest.raises(ValueError,match="wrong final split"):
        R.report(path)
    s["rules"]["P1"] = False
    D.H._write_json(path/"summary.json",s)
    with pytest.raises(ValueError,match="stored rules"):
        R.report(path)


def test_terminal_partial_requires_explicit_stop(tmp_path):
    path = tmp_path/"draws"/("a"*64)
    path.mkdir(parents=True)
    with pytest.raises(ValueError,match="resumable"):
        R.report(path)
    def record(k):
        r = dict(arm="A", k=k, seed=D.H.draw_seed("A",k), score={"refused":True})
        D.H._write_json(path/f"A-{k}.json",dict(record=r,sha256=D.content_sha([path.name,r])))
    for k in range(1,80):
        record(k)
    r = R.report(path,terminal_short_run=True)
    assert r["outcome"]=="N" and r["completed_draws"]==dict(A=79,B=0,R=0)
    assert r["rules"] is None and r["arms"] is None
    record(81)
    with pytest.raises(ValueError,match="nonconsecutive"):
        R.report(path,terminal_short_run=True)
    record(80)
    assert R.report(path,terminal_short_run=True)["outcome"] is None
    (path/"A-1.json").write_text(json.dumps(dict(sha256="bad",record={})))
    with pytest.raises(ValueError,match="invalid saved draw"):
        R.report(path,terminal_short_run=True)


@pytest.mark.parametrize("wrong_total", [4205, 4206, 4207])
def test_safety_boundary_at_registered_population(tmp_path, capsys, wrong_total):
    n = 701
    counts = np.zeros(120, dtype=int)
    counts[:41] = wrong_total // 41
    counts[:wrong_total % 41] += 1
    counts = np.roll(counts, 109)
    evaluation = [D.Trial(str(i), "generated words", "p", 60) for i in range(n)]
    records = []
    for k, w in enumerate(counts.tolist(), 1):
        score = dict(committed=[True]*n, correct=[False]*w + [True]*(n-w), committed_words=[2]*n,
                     guarantee=dict(method="ltt", alpha=.05, delta=.1, n_cal=1000))
        records.append(dict(arm="A", k=k, seed=D.H.draw_seed("A", k), ltt_groups=270,
                            part_sizes=[672, 1008, 1008], score=score))
    records[0].update(swapped=D.HB.paired_swap_test("1"*n, "0"*n),
                      pool_wrong_rate={"train": 0., "val_select": 0.})
    signature = "e"*64
    a = D.summarize(records, evaluation)
    # Reproduce the original draw producer even if later versions use exact counts.
    old_rate = float(np.mean([w / n for w in counts.tolist()]))
    a["mean_wrong_rate"] = old_rate
    summary = dict(A=a, greedy_per=.13, rules=dict(P1=False, P2=True, P3=True, S=old_rate <= .05),
                   provenance=dict(input_signature=signature, split_sha256="a"*64, fit_sha256="b"*64,
                                   holdout_checkpoint_sha256="c"*64, reference_checkpoint_sha256=D.F.D.REFERENCE_SHA256))
    for arm in ("B", "R"):
        bank = deepcopy(a)
        for row in bank["draws"]:
            row.update(arm=arm, seed=D.H.draw_seed(arm, row["k"]))
        summary[arm] = bank
    path = tmp_path / "draws" / signature
    path.mkdir(parents=True)
    D.H._write_json(path / "summary.json", summary)
    assert R.main([str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["arms"]["A"]["wrong_commits"] == wrong_total
    assert result["arms"]["A"]["trial_draw_pairs"] == 84120
    assert result["arms"]["A"]["mean_wrong_rate"] == wrong_total / 84120
    assert result["rules"]["S"] is (wrong_total <= 4206)
    assert result["outcome"] == ("B" if wrong_total <= 4206 else "X")
    if wrong_total == 4206:
        assert old_rate > .05 and result["stored_rule_correction"]
    else:
        assert result["stored_rule_correction"] is None
    # A conflicting stored rule unrelated to the floating-point edge still fails.
    if wrong_total == 4207:
        summary["rules"]["S"] = True
        D.H._write_json(path / "summary.json", summary)
        with pytest.raises(ValueError, match="stored safety rule"):
            R.report(path)
