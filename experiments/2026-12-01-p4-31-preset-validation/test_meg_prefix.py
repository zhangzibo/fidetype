"""Generated signals and a fake FIF reader only."""
import importlib.util
import json
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("meg_prefix", Path(__file__).with_name("meg_prefix.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def signal(fs):
    return (np.random.default_rng(33).normal(size=(4 * fs, 2)) * [1e-12, 1e-10]).astype(np.float32)


@pytest.mark.parametrize("fs", [1000, 2048])
def test_common_prefix(fs):
    x = signal(fs)
    result = check.compare(x, fs, ["T", "T/m"], 50.)
    np.testing.assert_array_equal(x, signal(fs))
    assert result["prefix_rows"] == 300 and result["prefix_reports"] == 3
    assert result["prefix_rows_changed"] == result["prefix_reports_changed"] == 0
    assert result["tail_rows_changed"] > 0 and result["tail_reports_changed"] == 1


def test_detects_within_chunk_lookahead(monkeypatch):
    original = check.preset

    def leaky(*args, **kwargs):
        pipe = original(*args, **kwargs)
        process = pipe.process

        def run(x):
            y = process(x)
            if not x[-1].any():
                y[99, 0] = np.nextafter(y[99, 0], np.inf)
                stage = next(s for s in pipe.stages if hasattr(s, "reports"))
                stage.reports[0].flat[0] ^= True
            return y

        pipe.process = run
        return pipe

    monkeypatch.setattr(check, "preset", leaky)
    result = check.compare(signal(1000), 1000, ["T", "T/m"], 50.)
    assert result["prefix_rows_changed"] == result["prefix_reports_changed"] == 1


@pytest.mark.parametrize("damage", ["short", "nan", "unchanged"])
def test_incomplete(damage):
    x = signal(1000)
    if damage == "short":
        x = x[:-1]
    elif damage == "nan":
        x[-1] = np.nan
    else:
        x[3000:] = 0
    with pytest.raises(ValueError):
        check.compare(x, 1000, ["T", "T/m"], 50.)


@pytest.mark.parametrize("status,code", [("pass", 0), ("fail", 1), ("incomplete", 2)])
def test_public_entry_with_fakes(tmp_path, monkeypatch, capsys, status, code):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["meg_prefix.py", "--public-meg"])
    for i in range(6):
        folder = tmp_path / "SpanishBCBL" / "MEG" / "FIF" / f"generated{i}"
        folder.mkdir(parents=True)
        for name in ("a-1.fif", "a_tapping.fif", "b.fif"):
            (folder / name).touch()
    opened = []
    picks = np.arange(306)

    def read(path, **kwargs):
        assert not kwargs["preload"] and path.name == "b.fif"
        opened.append(path.parent.name)
        if code == 2:
            raise ValueError("generated private path")
        return nullcontext(SimpleNamespace(
            info={"sfreq": 1000}, n_times=34000,
            get_channel_types=lambda picks: ["mag", "grad", "grad"] * 102,
            get_data=lambda picks, start, stop: np.broadcast_to(np.float32(1), (len(picks), stop - start))))

    def compare(x, fs, units, line):
        assert x.shape == (4000, 306) and fs == 1000 and line == 50
        assert units == ["T", "T/m", "T/m"] * 102
        return dict(pairs=1, prefix_rows=300, prefix_reports=3, prefix_reports_changed=int(code == 1))

    fake = SimpleNamespace(io=SimpleNamespace(read_raw_fif=read), use_log_level=nullcontext,
                           pick_types=lambda *args, **kwargs: picks)
    monkeypatch.setitem(sys.modules, "mne", fake)
    monkeypatch.setattr(check, "compare", compare)
    assert check.main() == code
    out = capsys.readouterr()
    assert json.loads(out.out)["status"] == status
    assert "generated" not in out.out and not out.err
    if code != 2:
        assert opened == ["generated0", "generated2", "generated4"]
