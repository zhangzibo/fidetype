"""Generated channel labels and flag blocks only."""

from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest

module = runpy.run_path(str(Path(__file__).with_name("score_clean.py")))
score = module["score"]
files = {"x.hea": (1, "a"*64), "x.dat": (1, "b"*64), "maintenance": (1, "c"*64)}
grids = [list(range(i, 256, 4)) for i in range(4)]


def annotations(rows, **changes):
    doc = dict(header_sha256="a"*64, signal_sha256="b"*64,
               protocol_sha256="d"*64, blinded=True, labels=rows)
    doc.update(changes)
    return module["labels_for"](json.dumps(doc), files, "x")[0]


def reports():
    return [[SimpleNamespace(start=s*2048, n=2048, partial=False, flat=[False]*64,
                             clipped=[False]*64, line_noisy=[False]*64, nonfinite=[0]*64)
             for s in range(4)] for _ in grids]


def test_global_columns_union_and_denominator():
    labels = annotations([[9, 0, "clean"], [255, 3, "clean"], [0, 0, "clean"],
                          [1, 0, "poor"], [5, 0, "unknown"]])
    blocks = reports()
    blocks[1][0].flat[:4] = [True]*4
    blocks[1][0].clipped[2] = True
    blocks[3][3].nonfinite[63] = 9
    blocks[3][3].line_noisy[63] = True
    result = score(labels, grids, blocks)
    assert result == dict(channel_seconds=1024, clean=3, poor=1, unknown_or_missing=1020,
                          false_flags=dict(flat=1, clipped=1, line_noisy=1, nonfinite=1, any_flag=2),
                          false_flag_rate=2/3)


def test_zero_and_unavailable_differ():
    assert score(annotations([]), grids, reports())["false_flag_rate"] is None
    assert score(annotations([[0, 1, "clean"]]), grids, reports())["false_flag_rate"] == 0


def test_measure_generated_input(tmp_path, monkeypatch):
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(dict(header_sha256="a"*64, signal_sha256="b"*64,
                                    protocol_sha256="d"*64, blinded=True,
                                    labels=[[9, 0, "clean"]])))
    blocks = reports()
    blocks[1][0].flat[2] = True
    seen = []

    class Generated:
        def __getitem__(self, index):
            samples, channels = index
            assert samples == slice(None)
            return channels

    def preset(name, rate, width, *, unit, line_hz):
        assert (name, rate, width, unit, line_hz) == ("hd-emg", 2048, 64, "V", 50)
        return SimpleNamespace(process=seen.append, flags=lambda: blocks[grids.index(seen[-1])])

    base = dict(FILES=files, STEM="x", read_record=lambda folder: (Generated(), grids), preset=preset)
    monkeypatch.setattr(runpy, "run_path", lambda script: base)
    result = module["measure"](tmp_path, path)
    assert seen == grids and result["false_flag_rate"] == 1
    assert result["annotations_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert result["protocol_sha256"] == "d"*64


@pytest.mark.parametrize("changes", [
    dict(blinded=1), dict(signal_sha256="e"*64), dict(header_sha256="e"*64),
    dict(protocol_sha256="c"*64), dict(protocol_sha256=""), dict(extra=True),
])
def test_provenance(changes):
    with pytest.raises(ValueError):
        annotations([], **changes)


@pytest.mark.parametrize("row", [[0, 0, "poor"], [False, 2, "clean"], [256, 2, "clean"],
                                 [1, 4, "clean"], [1, -1, "poor"], [2, 2, "flagged"]])
def test_invalid_or_conflicting_cells(row):
    with pytest.raises(ValueError):
        annotations([[0, 0, "clean"], row])


@pytest.mark.parametrize("case", ["partial", "offset", "short", "grid"])
def test_even_unlabelled_cells_require_aligned_evidence(case):
    blocks = reports()
    columns = grids.copy()
    if case == "partial":
        blocks[-1][-1].partial = True
    elif case == "offset":
        blocks[-1][-1].start = 0
    elif case == "short":
        blocks[-1][-1].flat.pop()
    else:
        columns[-1] = columns[0]
    with pytest.raises(ValueError):
        score({}, columns, blocks)
