"""Synthetic metadata only. No fixture resolves the user's data root."""

import io
import json
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.meg_personalization import cohort as c  # noqa: E402


def tag(kind, payload, dtype=3, nxt=0):
    return struct.pack(">iiii", kind, dtype, len(payload), nxt) + payload


def recording(offset=0., hpi=False):
    info = tag(104, struct.pack(">i", 101), nxt=48)
    body = tag(201, struct.pack(">f", 1000), 4)
    if hpi:
        body += tag(104, struct.pack(">i", 109))
    body += tag(222, struct.pack(">ii12f48x", 1, 4, 1, 0, 0, 0, 1, 0, 0, 0, 1, offset, 0, 0), 35)
    if hpi:
        body += tag(105, struct.pack(">i", 109))
    return tag(104, struct.pack(">i", 100)) + info + bytes(8) + body + tag(105, struct.pack(">i", 101))


def schedule(n=6):
    def field(code, payload):
        return struct.pack("<II", code, len(payload)) + payload + bytes(-len(payload) % 8)

    def variable(name, cls, cols, extra=b""):
        meta = field(6, struct.pack("<II", cls, 0)) + field(5, struct.pack("<ii", 1, cols)) + field(1, name)
        compressed = zlib.compress(field(14, meta + extra))
        return struct.pack("<II", 15, len(compressed)) + compressed

    return (b"MATLAB 5.0".ljust(126) + b"IM" + variable(b"sequences", 1, n)
            + variable(b"ntrials", 6, 1, struct.pack("<HHI", 2, 1, n - 2))
            + variable(b"sequences_tr", 1, 2))


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "INVENTORY", {1000: (3, 1)})
    for name in ("ORIGINAL", "INDEXED", "MATCHED"):
        monkeypatch.setattr(c, name, 8)
    cache = tmp_path / "cache/spanishbcbl/v1"
    raw = tmp_path / "SpanishBCBL"
    rows, items = [], []
    events = [f"START pid=1 preset=default version={c.b.CONFIG.version} workers=1"]
    for i, block in enumerate(c.b.generated()[1]):
        d = block.sidecar
        src = d["source"]
        stem = f"{d['subject']}/{d['session']}_{d['block']}"
        events.extend([f"destination {d['subject']} from {d['subject']}/ses1_block1",
                       f"QUEUED {stem} ({src['fif']}, est 1.0 GB)", f"START {stem} (running 1)",
                       f"DONE {stem} in 1s: segments=6 keys matched=1.0000 resid p95=0ms"])
        row = {k: d[k] for k in ("subject", "participant", "session", "block", "sfreq", "n_times", "qc")}
        row.update(npz=stem + ".npz", sidecar=stem + ".json", n_segments=6, version=c.b.CONFIG.version)
        rows.append(row)
        (cache / d["subject"]).mkdir(parents=True, exist_ok=True)
        (cache / row["npz"]).write_bytes(b"not an array")
        del d["segments"]
        prefix = json.dumps(d, indent=1).rstrip("\n}")
        (cache / row["sidecar"]).write_text(prefix + ',\n "segments": [\ninvalid payload', encoding="utf-8")
        for name, data in [(src["log"], schedule()), (src["fif"], recording(0.1 if i % 2 else 0., i % 2 == 0))]:
            (raw / name).parent.mkdir(parents=True, exist_ok=True)
            (raw / name).write_bytes(data)
            items.append({"path": name, "size": len(data), "lfs": {"oid": f"{len(items):064x}"}})
    table = "".join(f"{r['path']}\t{r['size']}\t{r['lfs']['oid']}\n" for r in items)
    for name in ("_filelist.tsv", "_download_receipt.tsv"):
        (raw / name).write_text(table, encoding="utf-8")
    (raw / "_snapshot.json").write_text(json.dumps(items), encoding="utf-8")
    (cache / "_index.json").write_text(json.dumps(dict(schema=1, blocks=rows)), encoding="utf-8")
    (cache / "_preprocess.log").write_text("".join(f"time INFO {e}\n" for e in events), encoding="utf-8")
    return tmp_path, cache, raw


@pytest.mark.parametrize("opening,valid", [
    (b'\n "segments": [', True),
    (b'"segments":[', False),
    (b'\n "segments":[', False),
    (b'\n "unknown": [', False),
    (b'\n "segments" :\t[', False),
    (b'\n "segments":\n   [', False),
    (b'\n "seg\\u006dents": [', False),
    (b'\n "segments" [', False),
    (b'\n "qc": {\n  "segments": [', False),
    (b'\n "segments": {', False),
    (b'\n "segments": "', False),
    (b'\n "segments": n', False),
    (b'\n "segments": 0', False),
    (b'\n "segments":{', False),
    (b'\n "segments" {', False),
    (b'\n "seg\\u006dents": {', False),
    (b'\n "qc": {\n  "segments": {', False),
])
def test_no_read_after_trial_value_opener(monkeypatch, opening, valid):
    prefix = b'{\n "source": {\n  "split_parts": []\n },' + opening

    class Fence(io.BytesIO):
        def read(self, size=-1):
            assert 0 <= size <= len(prefix) - self.tell()
            return super().read(size)

        def readline(self, size=-1):
            data = super().readline(size)
            assert self.tell() <= len(prefix)
            return data

    def guarded_open(self, mode, *, buffering):
        assert mode == "rb" and buffering == 0
        return Fence(prefix + b'{"forbidden":true}]}\n')

    monkeypatch.setattr(Path, "open", guarded_open)
    if valid:
        assert c.header(Path("generated")) == {"source": {"split_parts": []}}
    else:
        with pytest.raises(ValueError):
            c.header(Path("generated"))


def test_sdk_note_brackets_and_escaped_quotes_are_metadata(tmp_path):
    notes = ["several logs match: ['one', 'two']; first one used",
             'quoted "segments": [ with a backslash \\ and braces { ] }', "segments"]
    metadata = {"source": {"notes": notes}, "qc": {"label": "segments", "nested": [["["]]}}
    path = tmp_path / "header.json"
    path.write_text(json.dumps({**metadata, "segments": []}, indent=1), encoding="utf-8")
    assert c.header(path) == metadata


def test_complete_metadata_cannot_authorize_training(local, monkeypatch, capsys):
    base, cache, _ = local
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(base))
    monkeypatch.setattr(sys, "argv", ["cohort.py", "--preflight"])
    monkeypatch.setattr(c.b.run, "fit", lambda *a: pytest.fail("fit"))
    assert c.main() == 3
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["status"] == "blocked" and report["folds_passing_metadata"] == 1
    assert report["all_metadata_checks"] == 8 and "trusted_publisher_manifest" in report["unverified"]
    assert not any(v in output for v in (str(cache), "S1", "P01", "MEG/", "segments", "trial_idx"))


@pytest.mark.parametrize("case", ["missing", "wrong_origin", "wrong_version", "later_start"])
def test_archive_requires_same_run_history(local, case):
    base, cache, _ = local
    path = cache / "_preprocess.log"
    lines = path.read_text().splitlines()
    if case == "missing":
        lines[-1] = "time INFO CACHED other"
    elif case == "wrong_origin":
        lines[-4] = lines[-4].replace("ses1_block1", "ses2_block1")
    elif case == "wrong_version":
        lines.insert(-4, "time INFO START pid=2 preset=default version=other workers=1")
    else:
        lines.append(lines[-2])
    path.write_text("\n".join(lines))
    report = c.preflight(base)
    assert report["required_blocks_passing"]["versioned_completion"] == 7
    assert report["required_blocks"] == 8 and report["folds_passing_metadata"] == 0


@pytest.mark.parametrize("case", ["head", "schedule", "receipt", "duplicate", "clock"])
def test_drift_no_substitution(local, case, monkeypatch):
    base, cache, raw = local
    glob = Path.glob

    def later_session_first(self, pattern):
        return iter(sorted(glob(self, pattern), key=lambda p: p.parent.name != "2"))

    monkeypatch.setattr(Path, "glob", later_session_first)
    _, specs = c.inventory(raw)
    record = raw / specs["S1", *c.FIRST].fif
    if case == "head":
        record.write_bytes(recording(0.1, True))
    elif case == "schedule":
        next(raw.glob("MEG/logs/*.mat")).write_bytes(schedule(7))
    elif case == "receipt":
        (raw / "_download_receipt.tsv").write_bytes(b"")
    elif case == "duplicate":
        path = cache / "_index.json"
        data = json.loads(path.read_text())
        data["blocks"][-1] = data["blocks"][0]
        path.write_text(json.dumps(data))
    else:
        record.write_bytes(recording(hpi=True).replace(struct.pack(">f", 1000), struct.pack(">f", 2048)))
    if case in ("receipt", "duplicate"):
        with pytest.raises(ValueError):
            c.preflight(base)
    else:
        report = c.preflight(base)
        check = {"head": "first_block_head", "schedule": "scheduled_count", "clock": "recording_clock"}[case]
        assert report["required_blocks_passing"][check] < 8
        assert report["required_blocks"] == 8 and report["folds_passing_metadata"] == 0


@pytest.mark.parametrize("kind", ["retry", "log", "duplicate"])
def test_unlisted_remote_entries_block_discovery(local, kind):
    base, _, raw = local
    snapshot = raw / "_snapshot.json"
    items = json.loads(snapshot.read_text())
    original = next(row for row in items if row["path"].endswith("/block1.fif"))
    extra = {"retry": original["path"].replace("block1.fif", "block1_1.fif"),
             "log": "MEG/logs/S3-session1_block1_list2.mat", "duplicate": original["path"]}[kind]
    items.append(dict(original, path=extra, type="file", lfs={"oid": "f" * 64}))
    snapshot.write_text(json.dumps(items))
    with pytest.raises(ValueError):
        c.preflight(base)


def test_remote_directories_and_unrelated_files_are_not_recordings(local):
    base, _, raw = local
    snapshot = raw / "_snapshot.json"
    items = json.loads(snapshot.read_text())
    items.extend([dict(path="MEG/FIF", type="directory"), dict(path="other/data", type="file")])
    snapshot.write_text(json.dumps(items))
    assert c.preflight(base)["inventory_entries_agree"] == 16


def test_duplicate_remote_object_even_if_all_receipts_agree(local):
    base, _, raw = local
    snapshot = raw / "_snapshot.json"
    items = json.loads(snapshot.read_text())
    before, after = (items[i]["lfs"]["oid"] for i in (0, 1))
    for path in (snapshot, raw / "_filelist.tsv", raw / "_download_receipt.tsv"):
        path.write_text(path.read_text().replace(before, after))
    with pytest.raises(ValueError):
        c.preflight(base)


def test_missing_metadata_keeps_diagnostics_private(local, monkeypatch, capsys):
    base, cache, _ = local
    (cache / "_index.json").write_text("{}")
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(base))
    monkeypatch.setattr(sys, "argv", ["cohort.py", "--preflight"])
    assert c.main() == 1
    assert json.loads(capsys.readouterr().out) == {
        "status": "blocked", "reason": "incomplete or inconsistent metadata"}


def test_all_targets_same_clock_and_repeat_exclusion():
    pools = {1000: (1, 2, 3, 18), 2048: (4, 5, 6, 7, 8, 9, 11, 12, 13, 15)}
    eligible = {hz: {(f"S{n}", session, k) for n in people for session in ("ses1", "ses2")
                     if session == "ses1" or n in (1, 4, 5, 6) for k in c.PAIR} for hz, people in pools.items()}
    folds = c.select(eligible)
    assert [len(f.sources) for f in folds] == [2, 9, 9, 9]
    assert len({key for f in folds for key in f.identities()}) == 34
    for f in folds:
        assert set(f.identities()) <= eligible[f.hz]
        assert f.shots == 8 and f.test_policy == "all_ses2_test"
        assert len({c.b.run.person(s) for s in (*f.sources, f.target)}) == 1 + len(f.sources)
    eligible[1000].remove(("S1", "ses2", "block2"))
    with pytest.raises(ValueError):
        c.select(eligible)


def test_fif_reader_stops_at_raw_boundary(tmp_path):
    path = tmp_path / "example.fif"
    path.write_bytes(tag(104, struct.pack(">i", 102)) + recording())
    with pytest.raises(ValueError):
        c.fif_info(path)
