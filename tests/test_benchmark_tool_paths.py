"""Check maintainer CLI path selection before any benchmark inputs are opened."""
import argparse
from pathlib import Path
import runpy
import sys

import pytest


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "benchmark"
GROUPS = "derived/pooled-guard-check/groups.json"


@pytest.mark.parametrize(("script", "defaults"), [
    ("add_pool_scope.py", {"groups": GROUPS}),
    ("add_per_day_table.py", {"groups": GROUPS, "subs": "derived/p6-02b-v02-entries"}),
    ("add_safe_wpm_v02_tracks01.py", {"truth_dir": "benchmark", "b2t_pkl": "brain-to-text-25/t15_copyTask.pkl",
                                     "toronto_dir": "derived/p6-01-tracks"}),
])
@pytest.mark.parametrize("configured", [False, True])
def test_benchmark_paths(script, defaults, configured, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    if configured:
        root = tmp_path / "alternate root"
        monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    else:
        root = home / "bci-data"
        monkeypatch.delenv("FIDETYPE_BCI_DATA", raising=False)

    monkeypatch.setattr(sys, "path", sys.path.copy())
    main = runpy.run_path(str(TOOLS / script))["main"]
    parse = argparse.ArgumentParser.parse_args

    class Parsed(Exception):
        pass

    def stop_after_parse(parser, argv):
        raise Parsed(parse(parser, argv))

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", stop_after_parse)
    with pytest.raises(Parsed) as captured:
        main([])
    args = captured.value.args[0]
    for name, suffix in defaults.items():
        assert Path(getattr(args, name)) == root / suffix

    overrides = []
    for name in defaults:
        overrides.extend(["--" + name.replace("_", "-"), "relative/" + name])
    with pytest.raises(Parsed) as captured:
        main(overrides)
    for name in defaults:
        assert getattr(captured.value.args[0], name) == "relative/" + name
