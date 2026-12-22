"""Generated BDF and marker fixtures only."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("recordings", Path(__file__).with_name("recordings.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
FS = 2048
GO, NO, PRESS, START, END = "stimulus_go", "stimulus_no_go", "response", "start_probe", "end_probe"
CODES = {GO: 1, NO: 2, PRESS: 4, START: 8, END: 16}


def timeline():
    rows = []
    base = 0
    for _ in range(15):
        for j in range(54):
            s = base + 8397 + j * 4096
            rows.append((s, NO if 47 <= j < 53 else GO))
        rows.extend([(s + 3072, START), (s + 4096, END)])
        base = s + 4096
    return rows


def markers(path, rows):
    lines = ["onset\tduration\ttrial_type\tvalue\tsample"]
    lines.extend(f"{s / FS}\t0\t{kind}\t{CODES[kind]}\t{s}" for s, kind in rows)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return path


def test_response_edges_and_multiple_presses(tmp_path):
    rows = timeline()
    delays = [[204], [205], [1023], [1024], [3071], [3072], [1, 205, 1300], [1024, 1300], []]
    rows += [(rows[i][0] + dt, PRESS) for i, times in enumerate(delays) for dt in times]
    rows.append((rows[47][0] + 300, PRESS))  # No-Go
    counts, samples, segments, y = reader._targets(markers(tmp_path / "events.tsv", sorted(rows)), 2000 * FS)
    assert counts == dict(go=720, nogo=90, response=12, probes=15, complete=720,
                          excluded_history=0, excluded_outcome=0, excluded_tail=0,
                          anticipations=2, multiple=2, timely=3, slow=3, miss=714)
    np.testing.assert_array_equal(y[:9], [1, 0, 0, 1, 1, 1, 0, 1, 1])
    np.testing.assert_array_equal(segments, np.repeat(np.arange(15), 48))
    np.testing.assert_array_equal(samples, [s for s, kind in rows if kind == GO])


def test_missing_marker_segment_edges_and_tail(tmp_path):
    rows = timeline()
    rows[1] = (rows[0][0] + 3072, GO)  # exact stimulus spacing allowed
    rows[56] = (rows[56][0] - 1, GO)  # history crosses preceding probe end
    rows[54] = (rows[54][0] - 1, START)  # outcome crosses probe start
    rows.pop(-3)
    rows.append((rows[-1][0] + 10000, GO))
    missing, _ = rows.pop(3)
    counts, samples, segments, y = reader._targets(markers(tmp_path / "events.tsv", rows), 2000 * FS)
    assert counts["go"] == 719 and counts["complete"] == counts["miss"] == 716
    assert counts["excluded_history"] == counts["excluded_outcome"] == counts["excluded_tail"] == 1
    assert missing not in samples and samples[0] == 8397 and samples[1] == 8397 + 3072
    assert np.all(np.diff(samples) > 0) and np.all(np.diff(segments) >= 0) and y.all()


@pytest.mark.parametrize("fault", ["duplicate", "backwards", "negative", "past_end", "close", "inside",
                                   "double_start", "end_only", "unclosed", "few_go", "extra_go", "few_no",
                                   "few_probes", "code", "type", "onset", "fractional", "schema"])
def test_invalid_timeline_stops(tmp_path, fault):
    rows = timeline()
    length = 2000 * FS
    if fault == "duplicate":
        rows[1] = rows[0]
    elif fault == "backwards":
        rows[1], rows[2] = rows[2], rows[1]
    elif fault == "negative":
        rows[0] = (-1, GO)
    elif fault == "past_end":
        length = rows[-1][0]
    elif fault == "close":
        rows[47] = (rows[46][0] + 3071, NO)
    elif fault == "inside":
        rows[53] = (rows[54][0] + 1, GO)
        rows.sort()
    elif fault in ("double_start", "end_only"):
        i = 55 if fault == "double_start" else 54
        rows[i] = (rows[i][0], START if i == 55 else END)
    elif fault == "unclosed":
        rows.pop()
    elif fault == "few_go":
        del rows[:2]
    elif fault == "extra_go":
        rows.append((rows[-1][0] + 4096, GO))
    elif fault == "few_no":
        rows.pop(47)
    elif fault == "few_probes":
        del rows[-2:]
    path = markers(tmp_path / "events.tsv", rows)
    if fault in ("code", "type", "onset", "fractional", "schema"):
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        if fault == "schema":
            lines[0] = lines[0].replace("sample", "index")
        else:
            fields = lines[1].split("\t")
            k, value = {"code": (3, "4"), "type": (2, "unknown"), "onset": (0, "0"),
                        "fractional": (4, "8397.1")}[fault]
            fields[k] = value
            lines[1] = "\t".join(fields)
        path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(ValueError):
        reader._targets(path, length)


def synthetic(folder, width):
    """Six one-second records. The selected interval crosses record boundaries."""
    def column(values, size):
        return b"".join(str(v).encode().ljust(size) for v in values)

    def repeated(v, size):
        return column([v] * width, size)

    prefix = [f"{b}{i}" for b in "AB" for i in range(1, 33)] + [f"EXG{i}" for i in range(1, 9)]
    names = prefix + [f"aux{i}" for i in range(width - 73)] + ["Status"]
    size = (1 + width) * 256
    header = (b"\xffBIOSEMI" + b" " * 176 + column([size], 8) + b"24BIT".ljust(44)
              + column([6, 1], 8) + column([width], 4) + column(names, 16) + repeated("", 80)
              + repeated("uV", 8) + repeated(-8388608, 8) + repeated(8388607, 8)
              + repeated(-8388608, 8) + repeated(8388607, 8) + repeated("", 80)
              + repeated(FS, 8) + repeated("", 32))
    assert len(header) == size
    header = bytearray(header)
    for offset, value in [(104, -262144), (112, 262143)]:
        start = 256 + offset * width + 66 * 8
        header[start:start + 8] = column([value], 8)
    path = folder / "test_eeg.bdf"
    values = np.arange(width)[:, None] * 20000 + np.arange(6 * FS) - 700000
    values[67, 37:44] = [-8388608, -1, 0, 1, 255, 65536, 8388607]
    codes = values.reshape(width, 6, FS).transpose(1, 0, 2).astype("<i4")
    with path.open("wb") as f:
        f.write(header)
        f.write(codes.view("u1").reshape(6, width, FS, 4)[..., :3].tobytes())
    path.with_suffix(".json").write_text(json.dumps(dict(SamplingFrequency=FS, EEGChannelCount=64,
                                                        EOGChannelCount=4, RecordingDuration=6 - 1 / FS)))
    channels = folder / "test_channels.tsv"
    table = ["name\ttype\tunits\tsampling_frequency"]
    sites = {37: "Fz", 46: "FCz", 47: "Cz", 31: "CPz", 30: "Pz", 29: "POz", 26: "O1", 63: "O2"}
    table.extend(f"{sites.get(i, f'other{i}')}\tEEG\tµV\t2048.0" for i in range(64))
    for name, kind in zip(("left_ear", "right_ear", "eog_up", "eog_down", "eog_left", "eog_right",
                           "hand_up", "hand_down", "Status"), ["MISC"]*2 + ["EOG"]*4 + ["EMG"]*2 + ["TRIG"]):
        table.append(f"{name}\t{kind}\tµV\t2048.0")
    channels.write_text("\n".join(table), encoding="utf-8-sig")
    return path, channels, values


@pytest.mark.parametrize("width", [73, 80])
def test_signed_windows_and_cutoff(tmp_path, monkeypatch, width):
    bdf, _, values = synthetic(tmp_path, width)
    # Isolate the physical read from the full-length timeline tested above.
    s = 8397 + 37
    monkeypatch.setattr(reader, "_targets", lambda path, length:
                        ({"complete": 1}, np.array([s]), np.array([0]), np.array([1])))

    def read():
        counts, batches = reader.recording(tmp_path / "test_events.tsv")
        assert counts == {"channels": width, "complete": 1}
        (samples, segments, y, x), = batches
        assert samples.tolist() == [s] and segments.tolist() == [0] and y.tolist() == [1]
        assert x.shape == (1, 14, 8192) and x.dtype == np.float64
        return x[0]

    got = read()
    expected = values[[66, 67, 68, 69, 64, 65, 37, 46, 47, 31, 30, 29, 26, 63], 37:37+8192].astype(float)
    expected[0] = (expected[0] + 8388608) * (524287 / 16777215) - 262144
    np.testing.assert_allclose(got, expected, rtol=0, atol=1e-9)
    with bdf.open("r+b") as f:
        for t in [36, s - 205, s - 1, s]:
            rec, pos = divmod(t, FS)
            f.seek(256 * (width + 1) + ((rec * width + 67) * FS + pos) * 3)
            f.write(b"\xff" * 3)
    np.testing.assert_array_equal(read(), got)


@pytest.mark.parametrize("fault", ["version", "width", "size", "format", "duration", "length",
                                   "prefix", "status", "frequency", "unit", "gain", "digital",
                                   "table_length", "ear", "eye", "site", "table_unit", "table_rate",
                                   "metadata_rate", "metadata_length"])
def test_malformed_layout(tmp_path, fault):
    path, channels, _ = synthetic(tmp_path, 80)
    edits = {
        "version": (0, b"0"), "width": (252, b"79  "), "size": (184, b"0       "),
        "format": (192, b"16BIT"), "duration": (244, b"2"), "length": (236, b"7"),
        "prefix": (256, b"B"), "status": (256 + 79*16, b"X"),
        "frequency": (256 + 216*80, b"1024"), "unit": (256 + 96*80 + 66*8, b"mV"),
        "gain": (256 + 104*80 + 66*8, b"nan     "), "digital": (256 + 120*80 + 66*8, b"-1      "),
    }
    if fault in edits:
        offset, replacement = edits[fault]
        with path.open("r+b") as f:
            f.seek(offset)
            f.write(replacement)
    elif fault.startswith("metadata"):
        sidecar = path.with_suffix(".json")
        meta = json.loads(sidecar.read_text())
        meta["SamplingFrequency" if fault == "metadata_rate" else "RecordingDuration"] = 1
        sidecar.write_text(json.dumps(meta))
    else:
        table = channels.read_text(encoding="utf-8-sig")
        if fault == "table_length":
            table = table.rsplit("\n", 1)[0]
        else:
            needle = {"ear": "left_ear", "eye": "eog_down", "site": "FCz",
                      "table_unit": "µV", "table_rate": "2048.0"}[fault]
            table = table.replace(needle, "0")
        channels.write_text(table, encoding="utf-8")
    with pytest.raises(ValueError):
        reader._layout(path, channels)


def test_ordered_batches(tmp_path, monkeypatch):
    # A broadcast view stands in for a long BDF without a large file.
    bdf, channels, _ = synthetic(tmp_path, 73)
    _, width, offset, picks, gain, bias = reader._layout(bdf, channels)
    events = markers(tmp_path / "test_events.tsv", timeline())
    monkeypatch.setattr(reader, "_layout", lambda *args: (2000, width, offset, picks, gain, bias))

    def mapped(path, *, mode, offset, dtype, shape):
        assert path == bdf and mode == "r" and shape == (2000, 73, 2048, 3)
        return np.broadcast_to(np.zeros(3, dtype=dtype), shape)

    monkeypatch.setattr(np, "memmap", mapped)
    counts, batches = reader.recording(events)
    assert counts["complete"] == 720 and counts["channels"] == 73
    samples, segments, y, data = next(batches)
    assert samples.shape == segments.shape == y.shape == (32,)
    assert all(x.dtype.kind == "i" for x in (samples, segments, y))
    assert data.shape == (32, 14, 8192)
    assert next(batches)[0][0] > samples[-1]
