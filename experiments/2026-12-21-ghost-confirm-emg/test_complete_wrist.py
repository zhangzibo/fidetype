"""Generated checks only. No private dataset directory is consulted."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pytest


def module(stem):
    spec = importlib.util.spec_from_file_location("_g422_" + stem, Path(__file__).with_name(stem + ".py"))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


amended = module("run_complete")
base = amended.original()
pins, _ = base.provenance()
pin = pins["uci481.zip"]
HEADER = pin["header"].encode() + b"\r\n"
COMPLETE = HEADER + b"0\t1\t2\t3\t4\t5\t6\t7\t8\t1\r\n7\t1\t2\t3\t4\t5\t6\t7\t8\t4\r\n"
SHORT = b"5000\t1\t2\t3\t4\t5\t6\t7\t8"


def test_prospective_lock_and_original_invalid(monkeypatch):
    plan = amended.verify()
    assert plan["original_verdict"] == "invalid"
    assert plan["uci_data_rows"] == {"complete_10_fields": 4237907, "omitted_terminal_9_fields": 1}
    digest = amended.digest
    for changed in ("amendment-1.json", *plan["sha256_lf"]):
        monkeypatch.setattr(amended, "digest", lambda s: "changed" if s == changed else digest(s))
        with pytest.raises(ValueError):
            amended.verify()


def view(files, count=4):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for i, raw in enumerate(files):
            z.writestr(f"EMG_data_for_gestures-master/s/{i+1}_raw_data_test.txt", raw)
    with ZipFile(buf) as z:
        small = {**pin, "recordings": 2}
        expected = dict(complete_10_fields=count, omitted_terminal_9_fields=1)
        checked = amended.CompleteTables(z, small, expected)
        return [base.table(checked, name, pin["header"]) for name in checked.namelist()]


@pytest.mark.parametrize("tail", [SHORT, SHORT.replace(b"5000", b"7")])
def test_last_grid_point_uses_only_complete_clock(tail):
    a, b = view([COMPLETE + tail, COMPLETE.rstrip(b"\r\n")])
    np.testing.assert_array_equal(a, b)
    assert a.shape == (2, 10) and a[-1, 0] == 7
    _, ok, labels = base.uci_grid(a)
    assert ok.tolist() == [True, True] and labels.tolist() == [1, 1]


@pytest.mark.parametrize("bad", [
    b"", SHORT + b"\n", SHORT + b"\r", SHORT + b"\r\n", SHORT + b"\n" + SHORT,
    SHORT + b"\n" + COMPLETE[len(HEADER):], SHORT[:-2], SHORT + b"\t1\t2",
    SHORT[:-1], SHORT.replace(b"\t3", b"\t "), SHORT.replace(b"\t2", b"\t2\r"),
    SHORT.replace(b"5000", b"6.999999999999999999"), SHORT.replace(b"5000", b"nan"),
    SHORT.replace(b"5000", b"inf"), SHORT.replace(b"5000", b"1e500"),
])
def test_only_one_exact_terminal_exception(bad):
    with pytest.raises(ValueError):
        view([COMPLETE, COMPLETE + bad])


def test_gate_counts_and_complete_parser_still_apply():
    with pytest.raises(ValueError):
        view([COMPLETE + SHORT] * 2)
    with pytest.raises(ValueError):
        view([COMPLETE + SHORT, COMPLETE], count=3)
    with pytest.raises(ValueError):
        view([COMPLETE + SHORT])
    with pytest.raises(ValueError):
        view([COMPLETE.replace(b"channel1", b"bad"), COMPLETE + SHORT])
    with pytest.raises(ValueError):
        view([COMPLETE.replace(b"\t2", b"\tnan"), COMPLETE + SHORT])
    with pytest.raises(ValueError):
        view([COMPLETE.replace(b"7\t1", b"-1\t1"), COMPLETE + SHORT])
    bad, _ = view([COMPLETE.replace(b"\t4\r\n", b"\t9\r\n") + SHORT, COMPLETE])
    with pytest.raises(ValueError, match="code"):
        base.uci_grid(bad)


def test_physical_integer_mapping_merged_actions_and_duplicate_clocks():
    external = pins["physical-action-v2.zip"]
    book = io.BytesIO()
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rows = ['<row r="2"><c r="J2" t="s"><v>0</v></c><c r="K2" t="s"><v>1</v></c></row>']
    for r in range(3, 19):
        cells = f'<c r="J{r}"><v>{19-r}</v></c>'
        if r in (3, 7, 11, 15):
            cells += f'<c r="K{r}" t="s"><v>{2 + (r-3)//4}</v></c>'
        rows.append(f'<row r="{r}">{cells}</row>')
    merges = "".join(f'<mergeCell ref="K{r}:K{r+3}"/>' for r in (3, 7, 11, 15))
    strings = ["Folder Name", "Action", "Resting", "Other", "TYPING", "Other"]
    with ZipFile(book, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet {ns}><sheetData>{"".join(rows)}</sheetData>'
                   f'<mergeCells>{merges}</mergeCells></worksheet>')
        z.writestr("xl/sharedStrings.xml",
                   f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
    raw = io.BytesIO()
    text = external["header"] + "\r\n" + "\r\n".join(
        str(i // 2 * 10) + (",0" if i % 2 else ",1") * 8 for i in range(14000))
    with ZipFile(raw, "w", compression=ZIP_DEFLATED) as z:
        z.writestr(external["mapping"], book.getvalue())
        for i in range(1, 17):
            use = i >= 13 or 5 <= i <= 8
            z.writestr(f"Dataset/subject_fake/file_{i:02}/emg-0.csv", text if use else "skip")
    with ZipFile(raw) as z:
        episodes, totals = base.physical(z, external)
    assert totals["skipped_activities"] == 8
    for kind, start in [("rest", 13), ("typing", 5)]:
        group = [e for e in episodes if e.kind == kind]
        assert [e.series for e in group] == list(range(start, start + 4))
        stats = base.w.exposure(group)
        assert stats["usable_seconds"] == stats["planned_seconds"] == 237.6
        assert totals["spans"][kind]["timestamp_span_seconds"] == pytest.approx(4 * 69.99)


def test_generated_replay_matches_untruncated_reference(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "raw/g4-emg-transfer"
    fake, info = module("test_wrist").make_fixture(folder)
    monkeypatch.setattr(base, "provenance", lambda: (fake, info.copy()))
    ref = base.replay(folder)
    path = folder / "uci481.zip"
    raw = io.BytesIO()
    with ZipFile(path) as source, ZipFile(raw, "w", compression=ZIP_DEFLATED) as dest:
        for i, name in enumerate(source.namelist()):
            block = source.read(name)
            dest.writestr(name, block + b"\r\n" + SHORT.replace(b"5000", b"99999") if i == 1 else block)
    path.write_bytes(raw.getvalue())
    fake["uci481.zip"].update(bytes=path.stat().st_size, sha256=hashlib.sha256(raw.getvalue()).hexdigest())
    with pytest.raises(ValueError):
        base.replay(folder)

    plan = amended.verify()
    plan["uci_data_rows"]["complete_10_fields"] = 72 * (200 + 10 + 200 + 199 + 200 + 200)
    monkeypatch.setattr(amended, "verify", lambda: plan)
    monkeypatch.setattr(amended, "original", lambda: base)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    assert amended.main() == 0
    log = capsys.readouterr()
    assert not log.err and "raw_data_fake" not in log.out and str(tmp_path) not in log.out
    report = json.loads(log.out)
    assert report["original_verdict"] == "invalid" and report["amendment"] == 1
    assert report["accounting"].pop("uci_data_rows") == plan["uci_data_rows"]
    for key in ("accounting", "control", "verdict", "uci", "physical_action", "checks"):
        assert report[key] == ref[key]
    plan["uci_data_rows"]["complete_10_fields"] += 1
    assert amended.main() == 1
    failed = json.loads(capsys.readouterr().out)
    assert failed["original_verdict"] == failed["verdict"] == "invalid"
    assert "uci" not in failed
