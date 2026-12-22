"""Generated checks for input integrity, exclusion order, data gates and resumption."""
import hashlib
from pathlib import Path
import runpy

import numpy as np
import pytest

study = runpy.run_path(str(Path(__file__).with_name("run.py")))


def test_frozen_sources():
    assert len(study["code_hashes"]()) == 8


def test_manifest_includes_names_and_exact_file_bytes(tmp_path):
    root = tmp_path / "test"
    root.mkdir()
    p = root / "b.tsv"
    p.write_bytes(b"x\r\n")
    (root / "a.tsv").write_bytes(b"x\n")
    (root / "extra.txt").write_bytes(b"excluded")
    lines = "".join(hashlib.sha256(v).hexdigest() + "  " + k + "\n"
                    for k, v in (("a.tsv", b"x\n"), ("b.tsv", b"x\r\n")))
    pin = dict(file_count=2, total_bytes=5, suffixes=[".tsv"],
               manifest_sha256=hashlib.sha256(lines.encode()).hexdigest())
    assert len(study["verify_inputs"](root, pin)) == 2
    p.write_bytes(b"y\r\n")
    with pytest.raises(ValueError, match="checksum"):
        study["verify_inputs"](root, pin)
    p.write_bytes(b"x\r\n")
    p.rename(root / "c.tsv")
    with pytest.raises(ValueError, match="checksum"):
        study["verify_inputs"](root, pin)


def test_quality_order_and_common_rows():
    data = np.random.default_rng(1).normal(size=(6, 14, 8192))
    data[0, 0, 0] = np.nan
    data[0, 10] = 0
    data[1, 13] = 0
    data[1, 0] = data[1, 1]
    data[2, 0] = data[2, 1]
    data[3, 2] = data[3, 3]
    data[4, 7, 3] = 1e8
    samples = np.arange(6)
    def loader(_):
        return {"complete": 6}, [(samples, samples + 1, samples % 2, data)]
    def features(x):
        assert np.array_equal(x, data[4:])
        return np.ones((len(x), 92))
    c, seg, y, x = study["extract"](None, loader, features)
    assert c == dict(complete=6, nonfinite=1, constant_physical=1, constant_bipolar=2)
    assert seg.tolist() == [5, 6] and y.tolist() == [0, 1]
    assert x.shape == (2, 92)
    with pytest.raises(ValueError, match="feature"):
        study["extract"](None, loader, lambda _: np.full((2, 92), np.nan))


def test_both_quality_floors_are_inclusive():
    def row(i, kept):
        c = dict(channels=73 if i < 49 else 80, probes=15, go=720 if i < 53 else 719, nogo=90,
                 response=735 + (i < 27), complete=100, timely=90, slow=5, miss=5,
                 constant_bipolar=100 - kept, excluded_history=620 if i < 53 else 619)
        return c, None, np.zeros(kept, int), None
    rows = [row(i, 95) for i in range(56)]
    assert study["data_report"](rows)["pass"]
    rows[0] = row(0, 94)
    assert not study["data_report"](rows)["pass"]
    rows[0], rows[1], rows[2] = row(0, 90), row(1, 100), row(2, 100)
    assert study["data_report"](rows)["pass"]
    rows[0] = row(0, 89)
    assert not study["data_report"](rows)["pass"]
    rows[0][0]["response"] -= 1
    with pytest.raises(ValueError, match="totals"):
        study["data_report"](rows)


def test_resume_uses_only_complete_matching_blocks(tmp_path):
    def compute():
        return {"complete": 1}, np.array([1]), np.array([1]), np.ones((1, 92))
    cp = study["checkpoint"]
    cp(tmp_path, 0, "a", compute)
    result = cp(tmp_path, 0, "a", lambda: pytest.fail("checkpoint not reused"))
    assert result[0] == {"complete": 1} and result[3].shape == (1, 92)
    with pytest.raises(ValueError, match="fresh run"):
        cp(tmp_path, 0, "b", compute)
    (tmp_path / "part-01.partial").write_bytes(b"torn")
    assert cp(tmp_path, 1, "a", compute)[0] == {"complete": 1}
    # Same sources and manifest, but the wrong person in a second fold.
    (tmp_path / "part-02.npz").write_bytes((tmp_path / "part-00.npz").read_bytes())
    with pytest.raises(ValueError, match="fresh run"):
        cp(tmp_path, 2, "a", compute)
