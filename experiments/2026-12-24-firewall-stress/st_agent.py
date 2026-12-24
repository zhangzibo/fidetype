"""Agent access for arms B, E, E2 (prereg 2, 11).

Answers come from read-only caches (the main replay cache, the budget-fix cache if present) and from this card's
own cache (append-only JSONL = the checkpoint). Modes:
  stub  : a cached answer if one exists, else the stub answer (E: 'none', E2: 'none', B: 'STOP'); the uncached
          prompts are counted (the dry count of prereg 11, rule 1). No model is loaded.
  live  : a cached answer, else the pinned model (main AR8 + A1: 8 threads, seed 24, temperature 0, 8 tokens).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from st_common import BF_DIR, DATA, MAIN_OUT, OUT_DIR

MODEL_PATH = DATA / "models" / "qwen2.5-1.5b-instruct-gguf" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
READ_CACHES = [MAIN_OUT / "agent_cache_t8.jsonl", DATA / "derived" / "2026-12-24-firewall-budget-fix" / "agent_cache_t8.jsonl"]
OWN_CACHE = OUT_DIR / "agent_cache_t8.jsonl"


def _read(path: Path) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["key"]] = row["out"]
    return out


class Store:
    """One shared answer store for all agents of a run."""

    def __init__(self, read_caches=READ_CACHES, own=OWN_CACHE, n_threads: int = 8):
        self.cache: dict[str, str] = {}
        for p in read_caches:
            self.cache.update(_read(Path(p)))
        self.own = Path(own)
        self.cache.update(_read(self.own))
        self.n_threads = n_threads
        self.model = None
        self.live_calls = 0
        self.live_seconds = 0.0

    def _load(self):
        import llama_cpp
        with open(MODEL_PATH, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != MODEL_SHA:
                raise SystemExit("unexpected model digest")
        self.model = llama_cpp.Llama(model_path=str(MODEL_PATH), n_ctx=2048, n_threads=self.n_threads,
                                     n_threads_batch=self.n_threads, n_gpu_layers=0, seed=24, verbose=False)

    def live(self, prompt: str) -> str:
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if key in self.cache:
            return self.cache[key]
        if self.model is None:
            self._load()
        t = time.perf_counter()
        out = self.model.create_completion(prompt, temperature=0.0, max_tokens=8, seed=24)["choices"][0]["text"]
        self.live_seconds += time.perf_counter() - t
        self.live_calls += 1
        self.cache[key] = out
        self.own.parent.mkdir(parents=True, exist_ok=True)
        with open(self.own, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(dict(key=key, out=out)) + "\n")
        return out


class Agent:
    def __init__(self, store: Store, mode: str, stub_answer: str = "none"):
        self.store, self.mode, self.stub = store, mode, stub_answer
        self.calls = 0
        self.misses: set[str] = set()

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if key in self.store.cache:
            return self.store.cache[key]
        if self.mode == "stub":
            self.misses.add(key)
            return self.stub
        return self.store.live(prompt)
