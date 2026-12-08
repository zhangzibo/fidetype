"""Generated pre-adoption cases for the language registry and the two existing wire checks."""

import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from fidetype import lang
from fidetype.conformance.checks import run_checks
from fidetype.conformance.io import read_jsonl

FIXTURE = Path(__file__).parent / "fixtures/lang/spanish-vocab-proposal.json"
VECTORS = json.loads(FIXTURE.read_text(encoding="utf-8"))


def write_case(folder, case):
    vocab = list(VECTORS["tables"][case["table"]] if "table" in case else case["vocab"])
    if "swap" in case:
        a, b = case["swap"]
        vocab[a], vocab[b] = vocab[b], vocab[a]
    header = {"type": "header", "spec_version": "1.0", "vocab_type": "char", "vocab": vocab,
              "blank_id": case.get("blank_id", 0), "source": "generated", "frame_period": 0.04,
              "latency": 0.0, "clock_domain": "trial",
              "meta": {"device.modality": "other", "decoder.name": "generated", "decoder.version": "1",
                       "decoder.causal": True, "data.derived": True}}
    if "id" in case:
        header["vocab_id"] = case["id"]
        header["vocab_version"] = "1"
    peak = case.get("peak", 1)
    logp = [math.log(0.1 / (len(vocab) - 1))] * len(vocab)
    logp[peak] = math.log(0.9)
    events = [header, {"type": "frame", "t": 0.0, "log_probs": logp}, {"type": "end"}]
    path = folder / (case["name"] + ".jsonl")
    path.write_text("\n".join(json.dumps(e, ensure_ascii=True) for e in events) + "\n", encoding="ascii")
    return path


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda case: case["name"])
def test_language_header_current_behavior(tmp_path, case):
    raw = read_jsonl(write_case(tmp_path, case))
    statuses = {check.check_id: check.status for check in run_checks(raw)}
    assert [statuses[k] for k in VECTORS["checks"]] == case["current"]
    tokens = raw.header["vocab"]
    b = raw.header["blank_id"]
    scalar = all(len(t) == 1 and not 0xD800 <= ord(t) <= 0xDFFF for i, t in enumerate(tokens) if i != b)
    assert ("pass" if scalar else "fail") == case["proposed"][1]
    if "peak" in case:
        assert lang.get("es-419").decode([case["peak"]]) == case["decoded"]


def test_registry_matches_explicit_frozen_tables():
    assert tuple(VECTORS["tables"]["english"]) == lang.get("en-US").vocab
    es = lang.get("es-ES")
    assert tuple(VECTORS["tables"]["spanish"]) == es.vocab and es.vocab_id is None


def test_documented_score_prefix_reaches_local_tokenizer(monkeypatch):
    from fidetype.lm.llm import LlamaCppLLM

    prefixes = []
    class Tokenizer:
        def __init__(self, **kwargs):
            pass

        def tokenize(self, data, *, add_bos, special):
            prefixes.append(data)
            return [1]

        def token_eos(self):
            return 2

    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=Tokenizer))
    LlamaCppLLM("generated")
    for tag in ("en-US", "es-419"):
        name = lang.get(tag).llm_prompt_name
        prefix = f"<|im_start|>user\nWrite one {name} sentence.<|im_end|>\n<|im_start|>assistant\n"
        LlamaCppLLM("generated", score_prefix=prefix)
    assert prefixes[0] == prefixes[1]
    assert prefixes[2] == prefixes[0].replace(b"English", b"Spanish")
