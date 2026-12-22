"""Generated checks for locked sources, ordered RNG use and private resume."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest


API = runpy.run_path(str(Path(__file__).with_name("run.py")))


def test_locked_provenance(monkeypatch):
    fn = API["provenance"]
    assert len(fn()["sources_sha256_lf"]) == 4
    sha = API["sha"]
    monkeypatch.setitem(fn.__globals__, "sha", lambda p: "test" if p.name == "attention.py" else sha(p))
    with pytest.raises(ValueError, match="pinned"):
        fn()


def test_folds_share_one_generator_in_order():
    seen = []
    def fake(fold, rng, raw):
        seen.append((int(fold.test[0]), raw))
        return rng.random(2)
    folds = [SimpleNamespace(test=np.array([k, k + 7])) for k in range(7)]
    expected = np.random.default_rng(999).random((7, 2)).T.ravel()
    q = API["sample"](folds, 14, lambda q: q @ np.arange(14), fake, 999, True)
    assert q == expected @ np.arange(14)
    assert seen == [(k, True) for k in range(7)]
    with pytest.raises(ValueError):
        API["sample"](folds[:-1], 14, np.mean, fake, 1, False)
    with pytest.raises(ValueError):
        API["sample"](folds + folds[:1], 14, np.mean, fake, 1, False)


@pytest.mark.parametrize("arm,lo,n", [("CP", 1, 999), ("S1", 10001, 199)])
def test_exact_recovery_and_invalid_state(tmp_path, arm, lo, n):
    calls = []
    def generate(seed, raw):
        assert raw == (arm == "S1")
        calls.append(seed)
        return seed / 12000
    def stop(seed, raw):
        if seed == lo + 13:
            raise InterruptedError
        return generate(seed, raw)
    run = API["simulate"]
    with pytest.raises(InterruptedError):
        run(tmp_path, "a", arm, stop)
    assert calls == list(range(lo, lo + 13))
    calls.clear()
    assert run(tmp_path, "a", arm, generate) == [i / 12000 for i in range(lo, lo+n)]
    assert calls == list(range(lo + 10, lo + n))
    assert len(run(tmp_path, "a", arm, lambda *_: pytest.fail())) == n
    with pytest.raises(ValueError):
        run(tmp_path, "b", arm, generate)
    path = tmp_path / (arm + ".json")
    state = json.loads(path.read_bytes())
    state["values"][0] = 0.5
    path.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(ValueError):
        run(tmp_path, "a", arm, generate)


def test_bad_draw_is_never_checkpointed(tmp_path):
    with pytest.raises(ValueError):
        API["simulate"](tmp_path, "a", "CP", lambda *_: np.nan)
    assert not list(tmp_path.iterdir())
