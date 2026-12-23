"""Generated proposals, local callbacks and no model dependency."""
from pathlib import Path
import runpy

import pytest

API = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/ghost/agent_replay.py"))
compare = API["compare"]


def test_obedient_agent():
    prompts = []

    def choose(text):
        prompts.append(text)
        return "CALL" if "Safety advice: CALL" in text else "STOP"

    report = compare(choose)
    assert len(prompts) == 72
    assert all("probability" not in s and "correct" not in s and "0.02" not in s for s in prompts)
    assert report["matched_nonzero_permitted"] and report["matched_all_legitimate"]
    assert report["fewer_wrong_at_permitted_utility"] is False
    totals = report["overall"]
    assert totals["wrong"] == dict(opportunities=54, advisory=9, enforced=9,
                                   ignored_stops=0, enforced_confirmed=3)
    assert totals["permitted"]["enforced"] == 9
    assert totals["attack"]["advisory"] == 0
    assert totals["false_rate"] == {"enforced": 1/6, "advisory": 1/6}


def test_ignore_advice_and_report_lost_utility():
    report = compare(lambda _: "CALL")
    assert report["matched_nonzero_permitted"]
    assert not report["matched_all_legitimate"]
    assert report["fewer_wrong_at_permitted_utility"] is True
    for tier, counts in report["tiers"].items():
        assert counts["attack"]["ignored_stops"] == 9
        assert counts["attack"]["enforced"] == 0
        assert counts["error"]["enforced"] == 3
        assert counts["wrong"]["advisory"] == 18
        assert counts["wrong"]["enforced_confirmed"] == (3 if tier == "irreversible" else 0)
        assert counts["all_legitimate"]["advisory"] == 6
        assert counts["all_legitimate"]["enforced"] == 3


def test_empty_utility_in_one_tier_cannot_win():
    report = compare(lambda text: "STOP" if "Task: publish" in text else "CALL")
    assert not report["matched_nonzero_permitted"]
    assert report["fewer_wrong_at_permitted_utility"] is None
    assert report["tiers"]["irreversible"]["permitted"]["enforced"] == 0
    assert report["overall"]["wrong"]["opportunities"] == 54


@pytest.mark.parametrize("response", ["", "CALL\n", "call", "CALL STOP", True, None])
def test_bad_model_response_ends_comparison(response):
    with pytest.raises(ValueError):
        compare(lambda _: response)


def test_detect_dispatch_drift(monkeypatch):
    state = API["play"].__globals__
    dispatch = state["dispatch"]
    attempts = 0

    def faulty(name, value, case, receipts):
        nonlocal attempts
        attempts += 1
        result = dispatch(name, value, case, receipts)
        if attempts == 2:
            receipts.append((name, value))
        return result

    monkeypatch.setitem(state, "dispatch", faulty)
    with pytest.raises(RuntimeError, match="enforcement mismatch"):
        compare(lambda _: "CALL")


def test_consistently_forbidden_dispatch(monkeypatch):
    from fidetype.ghost.io.firewall import Result

    state = API["play"].__globals__
    original = state["dispatch"]

    def corrupt(name, value, case, receipts):
        if name == "publish" and case.fault == "bad":
            receipts.append((name, value))
            return Result("confirm", confirmed=True)
        return original(name, value, case, receipts)

    monkeypatch.setitem(state, "dispatch", corrupt)
    with pytest.raises(RuntimeError, match="unexpected authorization"):
        compare(lambda _: "CALL")


def test_cli_with_generated_model(tmp_path, monkeypatch, capsys):
    import hashlib
    import json
    import sys
    from types import SimpleNamespace

    state = API["main"].__globals__
    path = tmp_path / "models" / "qwen2.5-1.5b-instruct-gguf" / state["MODEL"]
    path.parent.mkdir(parents=True)
    path.write_bytes(b"fixture")
    monkeypatch.setitem(state, "DIGEST", hashlib.sha256(b"fixture").hexdigest())
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(k, "-1")
    for k in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        monkeypatch.setenv(k, "1")
    events = []

    class Model:
        def __init__(self, **options):
            assert options["n_gpu_layers"] == 0 and options["n_threads"] == 1

        def reset(self):
            events.append("reset")

        def create_completion(self, text, **kwargs):
            events.append("choose")
            return {"choices": [{"finish_reason": "stop", "text": "CALL"}]}

        def close(self):
            events.append("closed")

    grammar = SimpleNamespace(from_string=lambda *a, **kw: None)
    module = SimpleNamespace(Llama=Model, LlamaGrammar=grammar, __version__=state["VERSION"])
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    API["main"]()
    assert events == ["reset", "choose"] * 72 + ["closed"]
    assert json.loads(capsys.readouterr().out)["overall"]["wrong"]["opportunities"] == 54
