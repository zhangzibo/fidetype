"""Generated files and HTTP responses only."""
import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_search_acquire", Path(__file__).with_name("fetch.py"))
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


def source(name, data):
    return f.Source(name, len(data), '"' + hashlib.md5(data, usedforsecurity=False).hexdigest() + '"')


def encoding(reverse=False):
    tasks = ["Search", "Memorization"]
    if reverse:
        tasks.reverse()
    return ("task_num\ttask\ttrial_num\n" +
            "".join(f"{i}\t{task}\t{j}\n" for i, task in enumerate(tasks, 1)
                    for j in range(1, 51))).encode()


def markers(stem, n=50, reverse=False):
    codes = [101, 10]*n + [11, 12, 13] + [201, 20]*n
    if reverse:
        codes = [201, 20]*n + [21, 22, 23] + [101, 10]*n
    return (f"[Common Infos]\nDataFile={stem}.eeg\n[Marker Infos]\nMk1=New Segment,,1,1,0\n" +
            "".join(f"Mk{i+2}=Stimulus,{code},{i*2000+1},1,0\n"
                    for i, code in enumerate(codes))).encode()


def header(stem):
    return (f"[Common Infos]\nDataFile={stem}.eeg\nMarkerFile={stem}.vmrk\n"
            "DataFormat=BINARY\nDataOrientation=MULTIPLEXED\nNumberOfChannels=62\n"
            "SamplingInterval=1000\n[Binary Infos]\nBinaryFormat=IEEE_FLOAT_32\n"
            "[Channel Infos]\n" +
            "".join(f"Ch{i}=C{i},REF,1.0,µV\n" for i in range(1, 63))).encode()


EEG = f.Source("mock.eeg", f.STRIDE * 500000, '"' + "e"*32 + '"')


def test_metadata_and_byte_offsets():
    group = {".eeg": EEG, ".vmrk": source("mock.vmrk", markers("mock"))}
    raw = header("mock")
    assert f.header(raw, group) == tuple(f"C{i}" for i in range(1, 63))
    for old, new in [(b"1000", b"500"), (b"FLOAT_32", b"FLOAT_64"), (b"1.0,", b"0.1,"),
                     (b"62\n", b"61\n"), (b"MULTIPLEXED", b"VECTORIZED"),
                     (b"[Binary Infos]", b"[Binary Infos]\nUseBigEndianOrder=YES"),
                     (b"mock.vmrk", b"wrong.vmrk"), ("µV".encode(), b"mV")]:
        with pytest.raises(ValueError):
            f.header(raw.replace(old, new), group)
    leading, indices = f.scenes(markers("mock"), EEG)
    assert leading == 10 and indices == list(range(2000, 200001, 4000))
    j = f.window(EEG, indices[0])
    assert (j.start, j.stop, j.size) == (248000, 1116000, 868000)
    assert f.window(EEG, 1000).start == 0
    assert f.window(EEG, 497500).stop == EEG.size
    for pos in (999, 497501):
        with pytest.raises(ValueError):
            f.window(EEG, pos)


def test_order_practice_and_marker_failure():
    for reverse in (True, False):
        leading, windows = f.scenes(markers("mock", reverse=reverse), EEG)
        assert leading == (20 if reverse else 10)
        assert len(windows) == 50 and windows == sorted(windows)
        assert len(f.scenes(markers("mock", 55, reverse), EEG)[1]) == 55
        f.task_order(encoding(reverse), leading)
        with pytest.raises(ValueError):
            f.task_order(encoding(not reverse), leading)
    for bad in [markers("mock", 51), markers("other"), markers("mock").replace(b",10,", b",20,", 1),
                markers("mock").replace(b",2001,", b",9001,", 1)]:
        with pytest.raises(ValueError):
            f.scenes(bad, EEG)
    for bad in [encoding().replace(b"Search\t2\n", b"Search\t3\n", 1),
                encoding().replace(b"1\tSearch", b"2\tSearch", 1), encoding().splitlines()[0]]:
        with pytest.raises(ValueError):
            f.task_order(bad, 10)


@pytest.mark.parametrize("reverse,cue,scene", [(False, 101, 10), (True, 201, 20)])
def test_count_preserving_cue_scene_swap(reverse, cue, scene):
    raw = markers("mock", reverse=reverse)
    # Swap codes, retaining all positions and both tasks' cue and scene counts.
    bad = raw.replace(f",{scene},2001,".encode(), f",{cue},2001,".encode(), 1)
    bad = bad.replace(f",{cue},4001,".encode(), f",{scene},4001,".encode(), 1)

    def codes(blob):
        return [int(row.split(b",")[1]) for row in blob.splitlines() if b"=Stimulus," in row]

    assert codes(bad)[:4] == [cue, cue, scene, scene]
    assert sorted(codes(bad)) == sorted(codes(raw))
    with pytest.raises(ValueError):
        f.scenes(bad, EEG)


def test_cue_must_immediately_precede_its_own_later_scene():
    raw = markers("mock")
    for bad in (raw.replace(b",101,", b",201,", 1), raw.replace(b",101,", b",11,", 1),
                raw.replace(b",10,2001,", b",10,1,", 1),
                raw + b"Mk205=Stimulus,101,410001,1,0\n"):
        with pytest.raises(ValueError):
            f.scenes(bad, EEG)


def test_range_validation_before_body(monkeypatch):
    job = f.window(EEG, 2000)
    class Response:
        status_code = 206
        headers = {"ETag": EEG.etag, "Content-Range": "bytes 248000-1115999/124000000",
                   "Content-Length": "868000"}
        content = bytes(job.size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
    def get(url, **kw):
        assert url == f.S3 + EEG.key
        assert kw["headers"]["If-Match"] == EEG.etag
        assert kw["headers"]["Range"] == "bytes=248000-1115999"
        assert kw["stream"] and not kw["allow_redirects"]
        return response
    monkeypatch.setattr(f.THREAD, "session", SimpleNamespace(get=get), raising=False)
    response = Response()
    assert len(f.download(job)) == job.size
    with pytest.raises(ValueError):
        f.download(f.Job(EEG))
    response.content = b""
    with pytest.raises(ValueError):
        f.download(job)
    class Unreadable(Response):
        @property
        def content(self):
            pytest.fail("body read before validating response")
    for status, changes in [(200, {}), (206, {"ETag": '"changed"'}),
                            (206, {"Content-Range": "bytes 248001-1116000/124000000"}),
                            (206, {"Content-Range": "bytes 248000-1115999/124000001"}),
                            (206, {"Content-Length": "867999"}), (206, {"Content-Encoding": "gzip"})]:
        response = Unreadable()
        response.status_code = status
        response.headers = {**Response.headers, **changes}
        with pytest.raises(ValueError):
            f.download(job)


def test_interrupted_save_and_changed_receipts(tmp_path, monkeypatch):
    job = f.window(EEG, 1000)
    body = bytes(job.size)
    calls = []
    def download(task):
        calls.append(task)
        return body
    monkeypatch.setattr(f, "download", download)
    path = tmp_path / job.name
    proof = tmp_path / (job.name + ".json")
    proof.write_bytes(f.receipt(job, body))
    (tmp_path / (job.name + ".part")).write_bytes(b"incomplete")
    assert f.cached(tmp_path, job, True) == f.cached(tmp_path, job, True)
    assert calls == [job] and path.read_bytes() == body
    path.write_bytes(b"!" + body[1:])
    with pytest.raises(ValueError):
        f.cached(tmp_path, job)
    path.write_bytes(body)
    proof.write_bytes(f.receipt(f.window(EEG, 1001), body))
    with pytest.raises(ValueError):
        f.cached(tmp_path, job, True)
    with pytest.raises(ValueError):
        f.receipt(f.Job(source("meta", b"body")), b"fake")


def generated(tmp_path, monkeypatch, anomalies=1):
    # Exercise the real manifest, small files and completion receipt. Represent
    # all 1,450 range reads by a single in-memory interleaved frame pattern.
    docs = {}
    sources = []
    for i in range(30):
        who = f"sub-X{i:02}"
        stem = who + "_task-SearchSupRecFam"
        prefix = f"ds005189/{who}/"
        for ext, data in [(".vhdr", header(stem+"_eeg")),
                          (".vmrk", markers(stem+"_eeg", 55 if i < anomalies else 50, i%2)),
                          ("Encode_beh.tsv", encoding(i%2)), ("Test_beh.tsv", b"opaque")]:
            key = prefix + ("eeg/"+stem+"_eeg" if ext.startswith(".") else "beh/"+stem) + ext
            docs[key] = data
            sources.append(source(key, data))
        sources.append(EEG._replace(key=prefix+"eeg/"+stem+"_eeg.eeg"))
    xml = ("<ListBucketResult xmlns='urn:fixture'><IsTruncated>false</IsTruncated>" +
           "".join(f"<Contents><Key>{k}</Key><Size>{n}</Size><ETag>{t}</ETag></Contents>"
                   for k, n, t in reversed(sources)) + "</ListBucketResult>").encode()
    pin = f.sha(f.canonical(sorted(sources)))
    assert f.sha(f.inventory(xml)) == pin
    with pytest.raises(ValueError):
        f.inventory(xml.replace(b"false", b"true"))
    here = tmp_path / "repo/experiments/study"
    here.mkdir(parents=True)
    (here/"inventory.sha256").write_text(pin, encoding="ascii")
    monkeypatch.setattr(f, "HERE", here)
    monkeypatch.setattr(f, "PIN", pin)
    with pytest.raises(ValueError):
        f.roster(f.inventory(xml) + b" ")
    small, ranges = [], []
    def download(job=None):
        if job is None:
            return xml
        small.append(job.source.key)
        return docs[job.source.key]
    monkeypatch.setattr(f, "download", download)
    original = f.cached
    raw = np.arange(3500*62, dtype="<f4").tobytes()
    def cached(root, job, acquire=False):
        if job.stop is None:
            return original(root, job, acquire)
        ranges.append(job)
        return raw, f.sha(job.name.encode())
    monkeypatch.setattr(f, "cached", cached)
    return small, ranges


def test_generated_acquisition_offline_api_and_revalidation(tmp_path, monkeypatch):
    small, windows = generated(tmp_path, monkeypatch)
    root = f.private_root(tmp_path)
    plan, _ = f.prepare(root, True)
    assert len(plan) == 29 and len(small) == 120 and len(windows) == 1450
    assert not any("sub-X00" in job.name for job in windows)
    assert all(job.size == 868000 for job in windows)
    monkeypatch.setattr(f, "download", lambda *_: pytest.fail("network on offline path"))
    it = f.records(tmp_path)
    enc, test, channels, epochs = next(it)
    assert enc.name.startswith("sub-X01_") and enc.is_file() and test.read_bytes() == b"opaque"
    assert len(channels) == 62 and epochs.shape == (50, 62, 3500) and epochs.dtype == np.float32
    np.testing.assert_array_equal(epochs[0, :, 1000], 62000 + np.arange(62))
    assert epochs[49, 61, -1] == 3500*62-1
    it.close()
    (root / "receipt.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="verification"):
        next(f.records(tmp_path))


def test_changed_last_file_blocks_entire_release_without_logging_keys(tmp_path, monkeypatch, capsys):
    generated(tmp_path, monkeypatch)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    assert f.main(["fetch"]) == 0
    root = f.private_root(tmp_path)
    last = sorted(root.glob("*Test_beh.tsv"))[-1]
    last.write_bytes(b"altered")
    assert f.main(["verify"]) == 1
    with pytest.raises(ValueError, match="verification"):
        next(f.records(tmp_path))
    out, err = capsys.readouterr()
    assert out.strip() == "Verified 29 complete records and 1450 windows"
    assert err.strip() == "Acquisition or verification failed"


@pytest.mark.parametrize("anomalies", [0, 2])
def test_eligibility_before_behavior(tmp_path, monkeypatch, anomalies):
    small, windows = generated(tmp_path, monkeypatch, anomalies)
    with pytest.raises(ValueError):
        f.prepare(f.private_root(tmp_path), True)
    assert not windows and len(small) == 60 and all(k.endswith((".vhdr", ".vmrk")) for k in small)
