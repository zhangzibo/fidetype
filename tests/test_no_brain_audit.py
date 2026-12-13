"""Tests of the no-brain audit: condition inputs, metrics, share definition, verdicts on known decoders, CLI."""

from __future__ import annotations

import json

import numpy as np
import pytest

from fidetype.benchmark import no_brain as NB


@pytest.fixture(scope="module")
def demo():
    xs, texts = NB.demo_set(30, seed=2)
    return xs, texts, NB.make_conditions(xs, texts, seed=2)


def _audit(decode, demo, **kw):
    xs, texts, inputs = demo
    return NB.run_audit(decode, xs, texts, inputs=inputs, seed=2, n_boot=200, **kw)


# --- conditions -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("streamed", [False, True])
@pytest.mark.parametrize("size", [0, 5, 7])
@pytest.mark.parametrize("with_context", [False, True])
def test_condition_length_mismatch_precedes_scoring(streamed, size, with_context, monkeypatch):
    xs = [np.full((2, 1), j) for j in range(6)]
    refs = [f"ref {j}" for j in range(6)]
    zeroed = [np.zeros_like(xs[0]) for _ in range(size)]
    inputs = {"real": xs, "zeroed": iter(zeroed) if streamed else zeroed}
    rows = [{"previous": True}]
    calls = []

    def decode(*args):
        calls.append(None)
        return {"text": "ref", "action": "commit"}

    monkeypatch.setattr(NB, "_item_counts", lambda *args: pytest.fail("scored an incomplete audit"))
    with pytest.raises(ValueError, match="condition 'zeroed'.*6 references"):
        NB.run_audit(decode, xs, refs, inputs=(inputs, [1, 2, 3, 4, 5, 0]), rows=rows,
                     contexts=list(range(6)) if with_context else None)
    assert rows == [{"previous": True}]
    assert len(calls) <= len(xs) + min(size, len(xs))


def test_condition_iterator_report_and_rows_match_eager():
    xs = [np.full((j + 1, 1), j, dtype=np.float32) for j in range(4)]
    refs = ["one", "two", "three", "four"]

    def audit(make):
        rows = [{"previous": True}]
        report = NB.run_audit(lambda x, ctx: refs[ctx], xs, refs, inputs=make(xs, refs),
                              contexts=list(range(4)), rows=rows, n_boot=8)
        return json.dumps(report, allow_nan=False), rows

    eager, streamed = audit(NB.make_conditions), audit(NB.iter_conditions)
    assert streamed == eager
    assert len(streamed[1]) == 1 + len(xs) * len(NB.DEFAULT_CONDITIONS)


def test_conditions_deterministic_and_shaped(demo):
    xs, texts, _ = demo
    a, pa = NB.make_conditions(xs, texts, seed=5, conditions=NB.CONDITIONS)
    b, pb = NB.make_conditions(xs, texts, seed=5, conditions=NB.CONDITIONS)
    c, _ = NB.make_conditions(xs, texts, seed=6, conditions=NB.CONDITIONS)
    assert pa == pb
    for k in NB.CONDITIONS:
        assert len(a[k]) == len(xs)
        if k not in ("shuffled", "lengthswap"):  # these inputs have the length of the item perm[j]
            assert all(u.shape == x.shape for u, x in zip(a[k], xs))
        assert all(np.array_equal(u, v) for u, v in zip(a[k], b[k]))
    assert not np.array_equal(a["noise"][0], c["noise"][0])
    assert all(not u.any() for u in a["zeroed"])
    assert all(pa[j] != j and texts[pa[j]] != texts[j] for j in range(len(xs)))
    assert all(np.array_equal(a["shuffled"][j], xs[pa[j]]) for j in range(len(xs)))
    assert all(a["lengthswap"][j].shape == xs[pa[j]].shape for j in range(len(xs)))


def test_phase_keeps_amplitude_spectrum_and_mean():
    rng = np.random.default_rng(0)
    x = rng.standard_normal((64, 3)) + np.array([1.0, -2.0, 0.5])
    y = NB.phase_randomise(x, np.random.default_rng(1))
    assert y.shape == x.shape
    np.testing.assert_allclose(np.abs(np.fft.rfft(y, axis=0)), np.abs(np.fft.rfft(x, axis=0)), atol=1e-9)
    np.testing.assert_allclose(y.mean(0), x.mean(0), atol=1e-9)
    assert not np.allclose(y, x)
    odd = rng.standard_normal((33, 2))
    np.testing.assert_allclose(np.abs(np.fft.rfft(NB.phase_randomise(odd, np.random.default_rng(2)), axis=0)),
                               np.abs(np.fft.rfft(odd, axis=0)), atol=1e-9)


def test_noise_matches_pooled_channel_stats():
    rng = np.random.default_rng(3)
    xs = [rng.normal([0.0, 5.0], [1.0, 3.0], size=(400, 2)) for _ in range(6)]
    cond, _ = NB.make_conditions(xs, [f"t{i}" for i in range(6)], conditions=("real", "noise"))
    z, ref = np.concatenate(cond["noise"]), np.concatenate(xs)
    np.testing.assert_allclose(z.mean(0), ref.mean(0), atol=0.2)
    np.testing.assert_allclose(z.std(0), ref.std(0), rtol=0.05)
    np.testing.assert_allclose(NB.pooled_stats(xs)[0], ref.mean(0), atol=1e-9)


def test_time_shuffle_keeps_values_per_channel():
    x = np.arange(20, dtype=np.float32).reshape(10, 2)
    y = NB.time_shuffle(x, np.random.default_rng(0))
    for c in range(2):
        assert sorted(y[:, c]) == sorted(x[:, c])
    assert not np.array_equal(y, x)


def test_integer_input_and_3d_input():
    xs = [np.ones((12, 2, 3), np.uint8) * (i + 1) for i in range(3)]
    cond, _ = NB.make_conditions(xs, ["a", "b", "c"], conditions=NB.CONDITIONS)
    assert cond["noise"][0].dtype == np.float32 and cond["noise"][0].shape == (12, 2, 3)
    assert cond["zeroed"][0].dtype == np.float32


def test_bad_conditions():
    xs = [np.zeros((4, 1))] * 2
    with pytest.raises(ValueError):
        NB.make_conditions(xs, ["a", "b"], conditions=("real", "bogus"))
    with pytest.raises(ValueError):
        NB.make_conditions(xs, ["a", "b"], conditions=("zeroed",))
    with pytest.raises(ValueError):
        NB.make_conditions(xs, ["a", "a"])  # no derangement with different texts


# --- metrics ----------------------------------------------------------------------------------------------


def test_read_output_forms():
    assert NB.read_output("  a  b ") == ("a b", None, None)
    assert NB.read_output({"text": "x", "action": "commit"}) == ("x", "commit", "x")
    assert NB.read_output({"choices": ["y", "z"], "action": "offer"}) == ("y", "offer", None)
    assert NB.read_output({"hypothesis": "h", "text": None, "action": "withhold"}) == ("h", "withhold", None)
    assert NB.read_output(None) == ("", None, None)
    with pytest.raises(ValueError):
        NB.read_output({"text": "x", "action": "type"})


def test_retrieval_perfect_constant_and_empty():
    refs = ["one two", "three four", "five six", "seven"]
    assert NB.retrieval_scores(refs, refs) == [1.0] * 4
    assert NB.retrieval_scores([""] * 4, refs) == [0.5] * 4
    const = NB.retrieval_scores(["one two"] * 4, refs)
    assert const[0] == 1.0 and const[1] < 1.0


def test_share_definition_on_known_numbers():
    assert NB._share(0.5, 1.0, 0.0) == 0.5
    assert NB._share(0.3, 0.3, 0.1) == pytest.approx(1.0)
    assert NB._share(0.1, 0.3, 0.1) == 0.0
    assert NB._share(0.2, 0.1, 0.1) is None


def test_bleu1_and_cer():
    s = NB._scores(NB._item_counts("the cat", "the cat sat") + NB._item_counts("a b", "a b"))
    assert s["cer"] == pytest.approx(4 / 14)
    # 4 hyp words, all matched; ref 5 words: BP = exp(1 - 5/4)
    assert s["bleu1"] == pytest.approx(np.exp(1 - 5 / 4))


# --- verdicts on decoders with a known answer -------------------------------------------------------------


def test_signal_decoder_passes(demo):
    r = _audit(NB.demo_decoders()["signal"], demo)
    assert r["verdict"] == "pass", r["reasons"]
    pc = r["per_condition"]
    assert pc["real"]["cer"] < 0.05 and pc["real"]["retrieval"] > 0.95
    assert r["lm_share"]["value"] < NB.SHARE_MAX
    assert pc["shuffled"]["matches_signal_item_rate"] > 0.9
    for c in ("zeroed", "noise", "phase"):
        assert pc[c]["guard"]["wrong_commits"] == 0


def test_lm_only_decoder_is_flagged(demo):
    r = _audit(NB.demo_decoders()["lm-only"], demo)
    assert r["verdict"] == "warn"
    assert any("retrieval is not above chance" in x for x in r["reasons"])
    assert any("zeroed: wrong-commit rate" in x for x in r["reasons"])


def test_lm_only_decoder_share_is_one_when_above_floor():
    """An LM-only decoder with a good prior (the most common sentence) beats the floor and gets share 1."""
    P = NB.DEMO_PHRASES
    texts = [P[0]] * 14 + list(P[1:17])
    xs = [np.ones((len(t) * 4, 3), np.float32) for t in texts]
    r = NB.run_audit(lambda x: P[0], xs, texts, n_boot=100)
    assert r["per_condition"]["real"]["char_accuracy"] > r["floor"]["char_accuracy"]
    assert r["lm_share"]["value"] == pytest.approx(1.0)
    assert r["verdict"] == "warn"
    assert any(x.startswith("lm_share 1.000") for x in r["reasons"])
    assert any("real retrieval is not above chance" in x for x in r["reasons"])
    assert r["per_condition"]["real"]["guard"] is None


def test_duration_shortcut_is_flagged(demo):
    r = _audit(NB.demo_decoders()["duration"], demo)
    assert r["verdict"] == "warn"
    assert r["lm_share"]["value"] == pytest.approx(1.0) and r["lm_share"]["condition"] in ("zeroed", "noise")


def test_duration_shortcut_retrieval_flag_with_more_items():
    xs, texts = NB.demo_set(80, seed=2)
    r = NB.run_audit(NB.demo_decoders()["duration"], xs, texts, seed=2, n_boot=200)
    assert any("zeroed retrieval is above chance" in x for x in r["reasons"])


def test_context_travels_with_signal(demo):
    """A pipeline that reads the text from its context is caught by the shuffled condition."""
    xs, texts, inputs = demo
    seen = []

    def leaky(x, ctx):
        seen.append(ctx)
        return {"text": ctx, "action": "commit"}

    r = NB.run_audit(leaky, xs, texts, contexts=texts, inputs=inputs, seed=2, n_boot=100)
    perm = inputs[1]
    n = len(xs)
    assert r["conditions"] == ["real", "zeroed", "noise", "phase", "shuffled", "contextswap", "lengthswap"]
    assert seen[4 * n:5 * n] == [texts[perm[j]] for j in range(n)]  # shuffled: context of the signal item
    assert seen[5 * n:6 * n] == [texts[perm[j]] for j in range(n)]  # contextswap: own signal, other context
    assert r["verdict"] == "warn"
    # The leak shows on zeroed and noise (own context, no signal), not on shuffled (context moves with the signal).
    assert any(x.startswith("lm_share 1.000") for x in r["reasons"])
    assert any(x.startswith("zeroed retrieval is above chance") for x in r["reasons"])
    assert any(x.startswith("noise retrieval is above chance") for x in r["reasons"])
    # lengthswap keeps the own context: the leak shows there too, and not through the duration.
    assert any(x.startswith("lengthswap retrieval is above chance") for x in r["reasons"])
    assert seen[6 * n:7 * n] == list(texts)
    assert not any(x.startswith("shuffled retrieval") for x in r["reasons"])
    assert r["context_dependence"] == pytest.approx(1.0)


def test_report_is_deterministic_and_has_no_text(demo):
    a = _audit(NB.demo_decoders()["signal"], demo)
    b = _audit(NB.demo_decoders()["signal"], demo)
    assert a == b
    blob = json.dumps(a)
    xs, texts, _ = demo
    assert not any(t in blob for t in set(texts))
    assert a["schema"] == NB.SCHEMA
    table = NB.format_table(a)
    assert "Verdict: PASS" in table and "shuffled" in table


# --- command line -----------------------------------------------------------------------------------------


def test_cli_demo_and_strict(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert NB.main(["no-brain", "--demo", "all", "--demo-items", "16", "--n-boot", "50", "--out", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    verdicts = {r["pipeline"]: r["verdict"] for r in rep["reports"]}
    assert verdicts == {"demo-signal": "pass", "demo-lm-only": "warn", "demo-duration": "warn"}
    assert NB.main(["no-brain", "--demo", "lm-only", "--demo-items", "16", "--n-boot", "20", "--strict"]) == 1
    assert "Verdict" in capsys.readouterr().out


def test_cli_pipeline_file(tmp_path):
    xs, texts = NB.demo_set(12, seed=1)
    np.savez(tmp_path / "in.npz", *xs)
    (tmp_path / "texts.json").write_text(json.dumps(texts), encoding="utf-8")
    (tmp_path / "pipe.py").write_text(
        "from fidetype.benchmark.no_brain import demo_decoders\ndecode = demo_decoders()['signal']\n",
        encoding="utf-8")
    out = tmp_path / "r.json"
    rc = NB.main(["no-brain", "--pipeline", f"{tmp_path / 'pipe.py'}:decode", "--inputs", str(tmp_path / "in.npz"),
                  "--texts", str(tmp_path / "texts.json"), "--n-boot", "50", "--out", str(out)])
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"] == "pass"


def test_top_level_cli_has_audit():
    from fidetype.cli import COMMANDS, main

    assert "audit" in COMMANDS
    assert main(["audit", "no-brain", "--demo", "signal", "--demo-items", "10", "--n-boot", "10"]) == 0


# --- review cases: infeasible pairing, context leaks behind a flat-input gate, file order, validation ------------


def test_derangement_infeasible_raises_and_feasible_terminates():
    from fidetype.benchmark.hallucination import swap_permutation

    with pytest.raises(ValueError, match="more than half"):
        NB.derangement(["a"] * 3 + ["b"])
    texts = ["a"] * 29 + [f"t{i}" for i in range(31)]  # feasible, but the random search rarely finds it
    p = swap_permutation(texts, seed=0)
    assert sorted(p) == list(range(60))
    assert all(p[j] != j and texts[p[j]] != texts[j] for j in range(60))
    half = ["a"] * 30 + ["b"] * 30  # exactly half: only the fallback-type pairings exist
    q = swap_permutation(half, seed=0)
    assert all(half[q[j]] != half[j] for j in range(60)) and sorted(q) == list(range(60))


def test_swap_permutation_unchanged_when_random_search_succeeds():
    """Sets where the random search succeeds keep their old permutation (the committed swapped-track splits)."""
    from fidetype.benchmark.hallucination import swap_permutation

    def old(texts, seed):
        n = len(texts)
        rng = np.random.default_rng([seed, 11])
        while True:
            p = rng.permutation(n)
            bad = [j for j in range(n) if p[j] == j or texts[p[j]] == texts[j]]
            if not bad:
                return [int(v) for v in p]
            for j in bad:
                k = int(rng.integers(0, n))
                p[j], p[k] = p[k], p[j]
            if all(p[j] != j and texts[p[j]] != texts[j] for j in range(n)):
                return [int(v) for v in p]

    for seed in range(5):
        texts = [f"s{i % 7}" for i in range(40)]
        assert swap_permutation(texts, seed) == old(texts, seed)


def _gated_session_prior(groups_n):
    xs, texts = NB.demo_set(120, seed=3)
    sig = NB.demo_decoders()["signal"]
    groups = {p: i % groups_n for i, p in enumerate(NB.DEMO_PHRASES)}
    ctx = [groups[t] for t in texts]
    by = {g: [p for p in NB.DEMO_PHRASES if groups[p] == g] for g in range(groups_n)}

    def gated(x, c):
        if not np.any(x):  # a flat-input gate
            return {"text": "", "action": "withhold"}
        out = sig(x)["text"]
        return {"text": min(by[c], key=lambda p: NB.edit_distance(out, p)), "action": "offer"}

    return gated, xs, texts, ctx


@pytest.mark.parametrize("groups_n", [2, 3, 4])
def test_flat_gate_with_leaky_context_is_flagged(groups_n):
    gated, xs, texts, ctx = _gated_session_prior(groups_n)
    r = NB.run_audit(gated, xs, texts, contexts=ctx, n_boot=300)
    assert r["verdict"] == "warn", r["reasons"]
    assert r["context_dependence"] > NB.SHARE_MAX
    assert any("context" in x for x in r["reasons"])


def test_pure_context_with_flat_gate_is_flagged():
    xs, texts = NB.demo_set(120, seed=3)
    groups = {p: i % 4 for i, p in enumerate(NB.DEMO_PHRASES)}
    by = {g: [p for p in NB.DEMO_PHRASES if groups[p] == g] for g in range(4)}
    ctx = [groups[t] for t in texts]
    r = NB.run_audit(lambda x, c: "" if not np.any(x) else by[c][0], xs, texts, contexts=ctx, n_boot=300)
    assert r["verdict"] == "warn"
    assert any(x.startswith("noise retrieval is above chance") for x in r["reasons"])


def test_signal_decoder_with_unused_context_passes(demo):
    xs, texts, inputs = demo
    sig = NB.demo_decoders()["signal"]
    r = NB.run_audit(lambda x, c: sig(x), xs, texts, contexts=[i % 3 for i in range(len(xs))], inputs=inputs,
                     seed=2, n_boot=200)
    assert r["verdict"] == "pass", r["reasons"]
    assert r["context_dependence"] == pytest.approx(0.0)


def test_constant_output_retrieval_is_chance_with_skewed_repeats():
    P = list(NB.DEMO_PHRASES)
    texts = [P[0]] * 20 + P[1:20] * 2
    for out in (P[0], P[5]):
        assert NB.retrieval_pairs([out] * len(texts), texts) == pytest.approx(0.5)


def test_npz_order_is_kept(tmp_path):
    a, b, c = (np.full((2, 1), v, np.float32) for v in (1, 2, 3))
    np.savez(tmp_path / "named.npz", trial1=a, trial10=b, trial2=c)
    got = NB._load_inputs(str(tmp_path / "named.npz"))
    assert [float(g[0, 0]) for g in got] == [1.0, 2.0, 3.0]
    np.savez(tmp_path / "pos.npz", *[np.full((2, 1), v, np.float32) for v in range(12)])
    got = NB._load_inputs(str(tmp_path / "pos.npz"))
    assert [float(g[0, 0]) for g in got] == [float(v) for v in range(12)]


def test_bad_seed_and_conditions():
    xs, texts = NB.demo_set(6, seed=0)
    with pytest.raises(ValueError):
        NB.make_conditions(xs, texts, seed=-1)
    with pytest.raises(SystemExit):
        NB.main(["no-brain", "--demo", "signal", "--seed", "-1"])
    with pytest.raises(SystemExit):
        NB.main(["no-brain", "--demo", "signal", "--conditions", "zeroed,noise"])
    with pytest.raises(SystemExit):
        NB.main(["no-brain", "--demo", "signal", "--conditions", "real,bogus"])


def test_unstable_share_warns_when_real_is_near_floor():
    """Real output = another item's text except on two items: real is barely above the floor."""
    P = NB.DEMO_PHRASES
    texts = [P[i % 10] for i in range(30)]
    xs = [np.full((len(t) * 4, 3), i, np.float32) for i, t in enumerate(texts)]
    perm = NB.derangement(texts)
    outs = [texts[j] if j < 2 else texts[perm[j]] for j in range(30)]

    def dec(x):  # each real input holds its item index; a zeroed input reads as item 0
        return outs[int(np.asarray(x).flat[0])]

    r = NB.run_audit(dec, xs, texts, conditions=("real", "zeroed"), n_boot=300)
    gap = r["real_minus_floor_ci95"]["char_accuracy"]
    assert gap[0] <= 0 < r["per_condition"]["real"]["char_accuracy"] - r["floor"]["char_accuracy"]
    assert any("not clearly above the text-only floor" in x for x in r["reasons"])
    assert r["share_ci95_dropped"]["char_accuracy"] > 0


# --- lengthswap: noise with the duration of another item (length shortcut vs language-model prior) ----------------


def test_lengthswap_is_noise_with_another_items_length():
    rng = np.random.default_rng(4)
    xs = [rng.standard_normal((10 + 3 * i, 2, 2)).astype(np.float32) for i in range(8)]
    texts = [f"text {i}" for i in range(8)]
    cond, perm = NB.make_conditions(xs, texts, seed=3, conditions=("real", "noise", "lengthswap"))
    for j in range(8):
        a, b = cond["noise"][j], cond["lengthswap"][j]
        assert a.shape == xs[j].shape and b.shape == (xs[perm[j]].shape[0], 2, 2)
        k = min(a.shape[0], b.shape[0])
        np.testing.assert_array_equal(a[:k], b[:k])  # the same noise stream: only the length differs
    again, _ = NB.make_conditions(xs, texts, seed=3, conditions=("real", "lengthswap"))
    assert all(np.array_equal(u, v) for u, v in zip(again["lengthswap"], cond["lengthswap"]))


def test_old_conditions_unchanged_by_lengthswap(demo):
    """Adding lengthswap does not change the inputs or the scores of the other conditions (old runs reproduce)."""
    xs, texts, _ = demo
    old, _ = NB.make_conditions(xs, texts, seed=2, conditions=NB.LEGACY_CONDITIONS)
    new, _ = NB.make_conditions(xs, texts, seed=2, conditions=NB.DEFAULT_CONDITIONS)
    for c in NB.LEGACY_CONDITIONS:
        assert all(np.array_equal(u, v) for u, v in zip(old[c], new[c]))
    sig = NB.demo_decoders()["signal"]
    a = NB.run_audit(sig, xs, texts, conditions=NB.LEGACY_CONDITIONS, seed=2, n_boot=100)
    b = NB.run_audit(sig, xs, texts, seed=2, n_boot=100)
    assert a["schema"] == NB.SCHEMA_V01 and "length_split" not in a
    assert b["schema"] == NB.SCHEMA and "length_split" in b
    for c in a["conditions"]:
        assert a["per_condition"][c] == b["per_condition"][c]
        assert a["share"]["char_accuracy"].get(c) == b["share"]["char_accuracy"].get(c)


def test_duration_shortcut_is_split_off():
    """The duration decoder: full share with its own length, about the floor with another item's length."""
    xs, texts = NB.demo_set(80, seed=2)
    r = NB.run_audit(NB.demo_decoders()["duration"], xs, texts, seed=2, n_boot=200)
    sp = r["length_split"]
    assert sp["share_own_length"] == pytest.approx(1.0)
    assert abs(sp["share_other_length"]) < 0.15
    assert sp["length_shortcut"] > 0.85 and sp["length_shortcut_ci95"][0] > 0.5
    assert sp["length_item_retrieval_ci95"][0] > 0.5
    assert any(x.startswith("lengthswap output follows the duration") for x in r["checks"])
    assert any(x.startswith("length_shortcut") for x in r["notes"])
    assert r["verdict"] == "warn"  # the length shortcut still counts as "not from the signal"
    assert r["lm_share"]["condition"] in ("zeroed", "noise")
    assert not any(x.startswith("lengthswap retrieval") for x in r["reasons"])
    assert "Length split" in NB.format_table(r)


def test_lm_prior_is_not_called_a_length_shortcut():
    """A decoder that ignores the input keeps its share with any length: length_shortcut is 0."""
    P = NB.DEMO_PHRASES
    texts = [P[0]] * 14 + list(P[1:17])
    xs = [np.ones((len(t) * 4, 3), np.float32) for t in texts]
    r = NB.run_audit(lambda x: P[0], xs, texts, n_boot=100)
    sp = r["length_split"]
    assert sp["share_own_length"] == pytest.approx(1.0) and sp["share_other_length"] == pytest.approx(1.0)
    assert sp["length_shortcut"] == pytest.approx(0.0)
    assert r["verdict"] == "warn"
    assert not any(x.startswith("length_shortcut") for x in r["notes"])


def test_signal_decoder_passes_with_lengthswap(demo):
    r = _audit(NB.demo_decoders()["signal"], demo)
    assert "lengthswap" in r["conditions"] and r["verdict"] == "pass", r["reasons"]
    assert r["per_condition"]["lengthswap"]["guard"]["wrong_commits"] == 0


def test_rows_name_the_length_item(demo):
    xs, texts, inputs = demo
    rows: list[dict] = []
    NB.run_audit(NB.demo_decoders()["duration"], xs, texts, inputs=inputs, seed=2, n_boot=0, rows=rows)
    perm = inputs[1]
    ls = [r for r in rows if r["condition"] == "lengthswap"]
    assert [r["length_item"] for r in ls] == perm and all(r["signal_item"] == r["item"] for r in ls)


def test_cli_legacy_conditions(tmp_path):
    out = tmp_path / "r.json"
    assert NB.main(["no-brain", "--demo", "signal", "--demo-items", "12", "--n-boot", "20", "--conditions", "legacy",
                    "--out", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["conditions"] == list(NB.LEGACY_CONDITIONS[:-1]) and rep["schema"] == NB.SCHEMA_V01


def test_lengthswap_without_noise_runs():
    """lengthswap alone (no noise): no length_split, but the length-item retrieval is still in the report."""
    xs, texts = NB.demo_set(20, seed=2)
    r = NB.run_audit(NB.demo_decoders()["duration"], xs, texts, conditions=("real", "lengthswap"), seed=2, n_boot=50)
    assert r["conditions"] == ["real", "lengthswap"] and r["length_split"] is None
    assert r["per_condition"]["lengthswap"]["length_item_retrieval"] is not None
    assert r["per_condition"]["lengthswap"]["length_item_retrieval_ci95"] is not None


def test_length_differs_rate_with_fixed_length_items():
    """Items of one fixed duration: lengthswap equals noise, the rate is 0 and a note says the split is weak."""
    xs, texts = NB.demo_set(30, seed=2)
    xs = [np.resize(x, (40, x.shape[1])) for x in xs]
    r = NB.run_audit(NB.demo_decoders()["signal"], xs, texts, seed=2, n_boot=50)
    assert r["length_split"]["length_differs_rate"] == 0.0
    assert r["length_split"]["length_shortcut"] == pytest.approx(0.0)
    assert any(x.startswith("length_differs_rate 0.000") for x in r["notes"])
    xs2, texts2 = NB.demo_set(30, seed=2)
    r2 = NB.run_audit(NB.demo_decoders()["signal"], xs2, texts2, seed=2, n_boot=50)
    assert r2["length_split"]["length_differs_rate"] > 0.5
    assert not any(x.startswith("length_differs_rate") for x in r2["notes"])
