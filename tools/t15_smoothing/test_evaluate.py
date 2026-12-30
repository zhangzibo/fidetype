"""Generated role and failure checks with the pinned public validation curve."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import evaluate as e, test_calibration as cal, test_selection as sel  # noqa: E402

gen = sel.generated


@pytest.fixture(scope="module")
def manifest():
    ev = sel.evidence.__wrapped__()
    refs = tuple(e.scoring.Reference(u, i // 17, tuple(2 + j % 2 for j in range(n)), "one")
                 for i, (u, n) in enumerate(zip(gen.units, gen.spread(ev.validation.phones, 722))))
    trials = tuple(e.paired.Trial(r.unit, r.digest(), len(r.phones), 1, 3, 122) for r in refs)
    v = replace(ev.validation, references_sha256=e.selection._digest(trials))

    def bind(curve):
        return tuple(replace(p, val_select_sha256=v.digest()) for p in curve)

    evidence = e.selection.Evidence(v, bind(ev.causal), bind(ev.centered))
    return evidence, trials, refs


def words():
    return cal.synth.guard()._user_decode


@pytest.fixture
def route(manifest, monkeypatch):
    ev, trials, _ = manifest
    pin = ev.digest()
    points = {p.smoothing: p for p in e.selection.select(ev, expected_sha256=pin)}
    bindings = dict(causal=gen.token(8001), centered=gen.token(8002))
    calls, arms = [], dict(zip(points, sel.arms()))

    def open_stage(stage, name):
        calls.append((stage, name))
        return (name,)

    def load(payload, *, smoothing, **kw):
        assert payload == (smoothing,) and kw["expected_sha256"] == bindings[smoothing]
        return e.checkpoint.Decoder(points[smoothing], None)

    def freeze(decoder, *, batches, **kw):
        name = decoder.winner.smoothing
        assert tuple(batches) == (name,) and kw["checkpoint_sha256"] == points[name].checkpoint_sha256
        calls.append(("freeze", name))

        def read(batches):
            assert tuple(batches) == (name,)
            calls.append(("score", name))
            return arms[name]
        return read

    monkeypatch.setattr(e.checkpoint, "load", load)
    monkeypatch.setattr(e.calibration, "calibrate", freeze)
    args = dict(evidence=ev, selection_sha256=pin, trials=trials, roster=gen.roster, bindings=bindings,
                sessions=tuple(map(str, range(45))), make_words=words,
                checkpoint_for=lambda n: open_stage("load", n),
                val_select=lambda n: open_stage("select", n), val_eval=lambda n: open_stage("eval", n))
    return args, calls, arms


def test_order_and_public_result(route):
    args, calls, arms = route
    report = e.evaluate(**args)
    assert calls == [("load", "causal"), ("load", "centered"),
                     ("select", "causal"), ("freeze", "causal"), ("select", "centered"), ("freeze", "centered"),
                     ("eval", "causal"), ("score", "causal"), ("eval", "centered"), ("score", "centered")]
    assert report == e.selection.compare(*arms.values(), evidence=args["evidence"],
                                         expected_sha256=args["selection_sha256"], roster=gen.roster)
    public = json.dumps(report, allow_nan=False)
    assert all(s not in public for s in (gen.units[0], gen.roster[0].reference, args["selection_sha256"],
                                         arms["centered"].checkpoint_sha256, arms["causal"].sheet["config_id"]))


@pytest.mark.parametrize("issue", ["selection", "trials", "roster", "binding", "provider"])
def test_preflight_before_callbacks(route, issue):
    args, calls, _ = route
    if issue == "selection":
        args["selection_sha256"] = gen.token(9999)
    elif issue == "trials":
        args["trials"] = args["trials"][::-1]
    elif issue == "roster":
        args["roster"] = (replace(gen.roster[0], unit=gen.units[-1]),) + gen.roster[1:]
    elif issue == "binding":
        del args["bindings"]["centered"]
    else:
        args["val_select"] = args["val_eval"]
    with pytest.raises(ValueError):
        e.evaluate(**args)
    assert not calls


def test_repeated_bound_method_lookup_refused_before_access(route):
    args, calls, _ = route

    class Provider:
        def val_eval(self, arm):
            calls.append(("eval", arm))
            raise RuntimeError("held-out provider opened")

    provider = Provider()
    args.update(val_select=provider.val_eval, val_eval=provider.val_eval)
    assert args["val_select"] is not args["val_eval"]
    with pytest.raises(ValueError):
        e.evaluate(**args)
    assert not calls


@pytest.mark.parametrize("method", ["get", "__getitem__"])
def test_repeated_builtin_lookup_refused_before_access(route, method):
    args, calls, _ = route
    held = {name: (name,) for name in ("causal", "centered")}
    args.update(val_select=getattr(held, method), val_eval=getattr(held, method))
    assert args["val_select"] is not args["val_eval"]
    with pytest.raises(ValueError):
        e.evaluate(**args)
    assert not calls


@pytest.mark.parametrize("method", ["get", "__getitem__"])
def test_distinct_builtin_receivers_allowed_without_equality(route, method):
    args, _, _ = route

    class Provider(dict):
        def __eq__(self, other):
            raise AssertionError("provider equality invoked")

        __ne__ = __eq__

    select = Provider(causal=("causal",), centered=("centered",))
    held = Provider(select)
    args.update(val_select=getattr(select, method), val_eval=getattr(held, method))
    assert e.evaluate(**args)["n_trials"] == 701


@pytest.mark.parametrize("same_instance", [True, False])
def test_distinct_bound_providers_allowed(route, same_instance):
    args, calls, _ = route
    select, evaluate = args["val_select"], args["val_eval"]

    class Provider:
        def __init__(self, read):
            self.read = read

        def batches(self, arm):
            return self.read(arm)

        def held(self, arm):
            return evaluate(arm)

    provider = Provider(select)
    args.update(val_select=provider.batches,
                val_eval=provider.held if same_instance else Provider(evaluate).batches)
    assert e.evaluate(**args)["n_trials"] == 701
    assert calls.index(("freeze", "centered")) < calls.index(("eval", "causal"))


@pytest.mark.parametrize("stage", ["checkpoint_for", "val_select", "val_eval"])
@pytest.mark.parametrize("arm", ["causal", "centered"])
def test_sanitized_stop(route, stage, arm):
    args, calls, _ = route
    provider = args[stage]

    def fail(name):
        if name == arm:
            raise OSError("private marker")
        return provider(name)

    args[stage] = fail
    with pytest.raises(ValueError) as err:
        e.evaluate(**args)
    assert err.value.__cause__ is err.value.__context__ is None and "marker" not in str(err.value)
    assert ("eval", "centered") not in calls
    if stage != "val_eval":
        assert not any(s == "eval" for s, _ in calls)


@pytest.mark.parametrize("issue", ["checkpoint", "calibration", "split", "scope", "row", "edits",
                                   "sorted", "null", "timing", "certification"])
def test_causal_refusal_never_opens_centered(route, issue):
    args, calls, arms = route
    a = arms["causal"]
    if issue in ("checkpoint", "calibration"):
        a = replace(a, calibrated_checkpoint_sha256=gen.token(9))
        if issue == "checkpoint":
            a = replace(a, checkpoint_sha256=a.calibrated_checkpoint_sha256)
    elif issue == "split":
        a = replace(a, split=(a.split[0][::-1], *a.split[1:]))
    elif issue == "scope":
        a = replace(a, lookahead_bins=1)
    elif issue == "row":
        a = replace(a, rows=a.rows[:-1])
    elif issue in ("edits", "sorted"):
        r = a.rows[-1]
        r = replace(r, phone_edits=r.phone_edits + 1) if issue == "edits" else replace(r, sorted_exact=True)
        a = replace(a, rows=a.rows[:-1] + (r,))
    elif issue == "null":
        a.sheet["controls"][0]["n_commit"] = 1
        a = gen.scored(a)
    else:
        a.result["timing" if issue == "timing" else "status"] = "invalid"
    arms["causal"] = a
    with pytest.raises(ValueError):
        e.evaluate(**args)
    assert calls[-1] == ("score", "causal") and ("eval", "centered") not in calls


def test_final_comparison_refuses_incomplete_centered(route):
    args, calls, arms = route
    arms["centered"] = replace(arms["centered"], rows=())
    with pytest.raises(ValueError):
        e.evaluate(**args)
    assert calls[-1] == ("score", "centered")


def test_tiny_load_to_comparison(manifest):
    """Real loaders, calibration and scoring adapters. Stub SDK fit and row outcomes."""
    torch = pytest.importorskip("torch")
    if getattr(torch, "__version__", None) != "2.9.1+cpu":
        pytest.skip("isolated CPU Torch required")
    ev, trials, refs = manifest
    pin = ev.digest()
    winners = e.selection.select(ev, expected_sha256=pin)
    sessions = tuple(map(str, range(45)))
    roster, held = cal.held.__wrapped__()
    cfg = replace(e.checkpoint._CFG, n_in=2, hidden=4, layers=1, la_proj=2)
    train = {"generated": True}
    payloads, bindings, outcomes, calls = {}, {}, {}, []

    def batches(items, records):
        for start in range(0, len(items), 16):
            part = items[start:start + 16]
            labels = records[start:start + 16]
            yield (torch.zeros(len(part), max(t.bins for t in part), 2),
                   torch.tensor([r.session for r in labels]), torch.tensor([t.bins for t in part]), labels)

    def freeze(inputs, texts, *, decoder_version, decode_fn, decoder_name, **kw):
        point = winners[len(calls)]
        assert decoder_version == point.checkpoint_sha256 and len(inputs) == len(texts) == 722
        calls.append(point.smoothing)
        source = gen.arm(point.smoothing == "centered")
        recipe = dict(decoder_id=f"{decoder_name}@{decoder_version}",
                      split=dict(fit=180, policy_grid=271, ltt=271, seed=0))
        sdk = cal.synth.dropin
        config = sdk.FrozenTrustConfig(name=decoder_name, recipe=recipe, policy=dict(commit_p=.73),
                                       risk_control=dict(threshold=.73)).with_commit_gate(**sdk.COMMIT_GATE)
        sheet = SimpleNamespace(config_id=config.config_id,
                                to_dict=lambda: dict(source.sheet, config_id=config.config_id))
        outcomes[config.config_id] = iter(source.rows)
        return sdk.TrustGuard(config, cal.synth.guard()._codec, sheet, decode_fn)

    def held_batches(name):
        assert calls[:2] == ["causal", "centered"]
        calls.append(name)
        return batches(roster, held)

    def row(t, truth, symbols, lp, latency, guard, cid):
        assert lp.shape == (cfg.n_steps(t.bins), 41) and latency == (.08 if calls[-1] == "centered" else 0)
        result = next(outcomes[cid])
        assert result.trial.unit == t.unit
        return replace(result, trial=t)

    with patch.object(e.checkpoint, "_CFG", cfg), patch.object(e.checkpoint, "_TRAIN", e.selection._digest(train)), \
            torch.random.fork_rng(devices=[]), patch.object(e.calibration.trust, "calibrate", freeze), \
            patch.object(e.scoring, "_row", row):
        torch.manual_seed(0)
        for point in winners:
            name = point.smoothing
            ck = dict(model=e.checkpoint._model(name).state_dict(), model_config=cfg.to_dict(), train_config=train,
                      sessions=list(sessions), which="dedicated_0", step=point.step, epoch=None, val_per={"0": point.per})
            payloads[name] = ck
            bindings[name] = e.checkpoint.binding(ck, winner=point, selection_sha256=pin)
        args = dict(evidence=ev, selection_sha256=pin, trials=trials, roster=roster, sessions=sessions,
                    checkpoint_for=payloads.__getitem__, bindings=bindings, make_words=words,
                    val_select=lambda name: batches(trials, refs), val_eval=held_batches)
        summary = e.evaluate(**args)
        assert calls == ["causal", "centered", "causal", "centered"]
        assert summary["causal"]["raw_exact"] == 256 and summary["centered_offline"]["future_ms"] == 80
        assert all(next(it, None) is None for it in outcomes.values())
        calls.clear()
        payloads["centered"]["model"]["out.bias"][0] += 1
        with pytest.raises(ValueError):
            e.evaluate(**args)
        assert not calls
