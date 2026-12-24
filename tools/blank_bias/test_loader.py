"""In-memory F3 validation exports. No runner imports, recordings or cache writes."""
import ast
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import stat
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1] / "experiments"
load_validation = runpy.run_path(str(HERE / "loader.py"))["load_validation"]
controls = SimpleNamespace(**runpy.run_path(str(EXP / "2026-12-17-training-controls/controls.py")))
DATES = controls.DATES["val"]


def definitions(path, names, **env):
    # Exercise the actual encoder and store without importing torch or the runners.
    tree = ast.parse(path.read_text(encoding="utf8"))
    tree.body = [n for n in tree.body if getattr(n, "name", None) in names
                 or isinstance(n, ast.AnnAssign) and n.target.id in names
                 or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in names]
    exec(compile(tree, path.name, "exec"), env)
    return SimpleNamespace(**env)


e1 = definitions(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py", {"VOCAB", "TOK", "encode"}, np=np)
f3 = definitions(EXP / "2026-11-25-f3-small-data-falcon/f3s.py",
                 {"DataStop", "check_symbols", "H2Store", "norm_stats"}, np=np, Path=Path, e1=e1)


def archive(n, *, channels=192, shift=0, extra=False):
    buf = BytesIO()
    off = np.arange(n + 1, dtype=np.int64) * 2
    off[1] += shift
    x = np.repeat(np.arange(n, dtype=np.uint8), 2 * channels).reshape(-1, channels)
    np.savez(buf, x=x, off=off, **({"unexpected": off} if extra else {}))
    return buf.getvalue()


@pytest.fixture
def export():
    rows = [dict(date=d, trial=k, row=k, n_bins=2, block=0, text="aa")
            for d in DATES for k in range(controls.COUNTS[d])]
    files = {d + ".npz": archive(controls.COUNTS[d]) for d in DATES}
    files["meta.json"] = json.dumps(rows).encode()
    reads, links = [], set()

    class MemoryPath(type(Path())):
        def iterdir(self):
            return (self / name for name in files)

        def lstat(self):
            return SimpleNamespace(st_mode=stat.S_IFREG if self.name in files else stat.S_IFDIR,
                                   st_nlink=1, st_file_attributes=1024 if self.name in links else 0)

        def read_bytes(self):
            reads.append(self.name)
            return files[self.name]

    def load(pins=None):
        if pins is None:
            pins = {k: sha256(v).hexdigest() for k, v in files.items()}
        return load_validation(MemoryPath(HERE.anchor) / "generated", pins, f3=f3, controls=controls)

    return SimpleNamespace(load=load, files=files, rows=rows, reads=reads, links=links)


def test_frozen_store(export):
    h = export.load()
    assert type(h) is f3.H2Store and h.hold == 2 and h.crop is None
    assert list(h.by_date) == DATES and h.meta == export.rows
    assert export.reads == ["meta.json", *(d + ".npz" for d in DATES)]
    for b in (3, 12, 24):
        fit, held = h.split(DATES, b, 10)
        assert fit == [start + k for start in (0, 48, 84) for k in range(b)]
        assert held == [end - 10 + k for end in (48, 84, 132) for k in range(10)]
        samples = [(DATES.index(h.meta[i]["date"]), h.x20[i]) for i in fit]
        mean, std = f3.norm_stats(samples, 3, 192, 1e-6)
        assert np.allclose(mean, (b - 1) / 2) and np.allclose(std, np.std(np.arange(b)))
    for i, r in enumerate(export.rows):
        assert h.frames(i).shape == (4, 192) and np.all(h.frames(i) == r["row"])
        assert h.length[i] == 4 and h.tgt[i].tolist() == e1.encode("aa").tolist()


@pytest.mark.parametrize("change", [dict(date="other"), dict(trial=0), dict(row=0), dict(row=True),
                                    dict(n_bins=0), dict(text=""), dict(text="aaa"), dict(text="\n"),
                                    dict(unexpected=1), "swap", "short", "duplicate_key", "prior"])
def test_reject_metadata_before_archives(export, change):
    rows = export.rows
    if change == "swap":
        rows[-2:] = rows[-2:][::-1]
    elif change == "short":
        rows.pop()
    elif change == "prior":
        for row in rows:
            row.update(n_bins=1, text="ab")
    elif isinstance(change, dict):
        rows[-1].update(change)
    raw = json.dumps(rows)
    if change == "duplicate_key":
        raw = raw.replace('{"date"', '{"row":0,"date"', 1)
    export.files["meta.json"] = raw.encode()
    with pytest.raises(ValueError):
        export.load()
    assert export.reads == ["meta.json"]


@pytest.mark.parametrize("bad", ["extra", "missing", "link", "root_link", "missing_pin", "extra_pin"])
def test_deny_before_any_read(export, bad):
    name = DATES[-1] + ".npz"
    pins = {k: sha256(v).hexdigest() for k, v in export.files.items()}
    if bad == "extra":
        export.files["other.npz"] = b""
    elif bad == "missing":
        del export.files[name]
    elif bad in ("link", "root_link"):
        export.links.add(name if bad == "link" else "generated")
    elif bad == "missing_pin":
        del pins[name]
    else:
        pins["other.npz"] = "0" * 64
    with pytest.raises(ValueError):
        export.load(pins)
    assert not export.reads


@pytest.mark.parametrize("fault", ["meta_digest", "last_digest", "member", "offset", "layout"])
def test_archive_order(export, monkeypatch, fault):
    calls = []
    original = ZipFile.open

    def traced(z, name, *args, **kwargs):
        if z.mode == "r":
            calls.append(name)
        return original(z, name, *args, **kwargs)

    monkeypatch.setattr(ZipFile, "open", traced)
    last = DATES[-1] + ".npz"
    pins = None
    if fault.endswith("digest"):
        pins = {k: sha256(v).hexdigest() for k, v in export.files.items()}
        export.files["meta.json" if fault == "meta_digest" else last] += b" "
    else:
        options = {"member": dict(extra=True), "offset": dict(shift=1), "layout": dict(channels=191)}
        export.files[last] = archive(48, **options[fault])
    with pytest.raises(ValueError):
        export.load(pins)
    if fault == "meta_digest":
        assert export.reads == ["meta.json"]
    if fault == "offset":
        assert calls == ["off.npy"] * 3
    elif fault != "layout":
        assert not calls


def test_reject_store_split_drift(export, monkeypatch):
    real = f3.H2Store.split

    def displaced(self, dates, budget, last):
        pool, ev = real(self, dates, budget, last)
        return pool, ev[::-1] if budget == 24 else ev

    monkeypatch.setattr(f3.H2Store, "split", displaced)
    with pytest.raises(ValueError, match="disagree"):
        export.load()
