"""Check early experiment input paths without running either experiment."""

import runpy
from pathlib import Path

import pytest

EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"


@pytest.mark.parametrize("override", [False, True])
@pytest.mark.parametrize(
    ("runner", "expected"),
    [
        ("2026-11-08-beam-retune", {"LM_DIR": "lm"}),
        (
            "2026-11-08-m2-offer-words",
            {
                "STREAM_ROOT": "streams/keystroke-sync-2026-11-08",
                "SPA_LM": "lm/spa_tatoeba_6gram_mkn.npz",
            },
        ),
    ],
)
def test_early_runner_paths(monkeypatch, override, runner, expected):
    home = EXPERIMENTS / "home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    if override:
        root = EXPERIMENTS / "custom data"
        monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    else:
        root = home / "bci-data"
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)

    namespace = runpy.run_path(str(EXPERIMENTS / runner / "run.py"))
    for name, relative in expected.items():
        assert namespace[name] == root / relative
