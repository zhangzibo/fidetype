r"""CPU tests of the pre-registered hold-out rule (holdout.py). No data needed.

Run: C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q -p no:cacheprovider experiments/2026-11-23-t15-calibration-holdout/test_holdout.py
"""

import hashlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holdout as H  # noqa: E402


@pytest.mark.skipif(sys.platform != "win32", reason="requires Windows file sharing")
def test_write_json_retries_held_target(tmp_path, monkeypatch, capsys):
    from fidetype.utils import atomic

    target = tmp_path / "fit.json"
    target.write_bytes(b"{}")
    value = {"generated": ["\u00e9", 2]}
    with target.open("rb") as reader:
        def release_reader(delay):
            assert delay > 0 and reader.read() == b"{}"
            reader.close()

        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=atomic.time.monotonic, sleep=release_reader))
        digest = H._write_json(target, value)
    expected = json.dumps(value, indent=0).replace("\n", os.linesep).encode("utf-8")
    assert target.read_bytes() == expected
    assert digest == hashlib.sha256(expected).hexdigest()
    assert ": retry 1 " in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [target]


def test_write_json_propagates_terminal_replace_error(tmp_path, monkeypatch):
    from fidetype.utils import atomic

    target = tmp_path / "summary.json"
    target.write_bytes(b"{}")
    error = PermissionError("generated held destination")

    def held(source, destination):
        assert destination == target and source.parent == target.parent
        assert json.loads(source.read_bytes()) == {"new": True}
        raise error

    ticks = iter([0, atomic.DEFAULT_TIMEOUT_S])
    monkeypatch.setattr(atomic.os, "replace", held)
    monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    with pytest.raises(PermissionError) as caught:
        H._write_json(target, {"new": True})
    assert caught.value is error
    assert target.read_bytes() == b"{}"
    assert list(tmp_path.iterdir()) == [target]


def _w(i):
    """A letters-only word for an integer (normalize_text drops digits)."""
    return "".join("abcdefghij"[int(c)] for c in str(i))


def _items():
    texts = [f"sentence number {_w(i % 300)}" for i in range(1000)]  # every sentence repeats
    return [(f"s{i % 7}|train|{i}", f"s{i % 7}", t) for i, t in enumerate(texts)]


def test_normalize():
    assert H.normalize_text("  Hello,  World!  It's ") == "hello world it's"
    assert H.normalize_text("a1 b") == "a b"  # digits are dropped (T15 cue texts have none)


def test_whole_sentence_groups_stay_together():
    items = _items()
    ho = H.assign(items, q=0.3)
    side = {}
    for k, _s, t in items:
        side.setdefault(H.normalize_text(t), set()).add(k in ho)
    assert all(len(v) == 1 for v in side.values())


def test_rule_is_deterministic_and_salted():
    items = _items()
    assert H.assign(items) == H.assign(items)
    assert H.assign(items, salt="other") != H.assign(items)


def test_share_close_to_q():
    items = [(f"s|train|{i}", "s", f"unique {_w(i)}") for i in range(20000)]
    share = len(H.assign(items, q=0.2727)) / len(items)
    assert abs(share - 0.2727) < 0.015


def test_tune_split_disjoint_and_complete():
    items = _items()
    ho = H.assign(items, q=0.5)
    tune, cal = H.split_tune(ho, n_tune=50)
    assert len(tune) == 50 and not set(tune) & set(cal) and set(tune) | set(cal) == ho


def test_audit_reports_no_sentence_overlap():
    r = H.audit(_items(), q=0.3, n_tune=10)
    assert r["holdout_sentences_also_in_kept_train"] == 0
    assert r["holdout"] + r["train_kept"] == r["train_labelled"]


def test_bad_q():
    with pytest.raises(ValueError):
        H.assign(_items(), q=1.0)


# --- amendment 1: sentence-group-aware calibration parts -------------------------------------------------------------


def _ho_items():
    return [(k, s, t) for k, s, t in _items() if k in H.assign(_items(), q=0.5)]


def test_tune_groups_take_whole_groups_and_skip_excluded():
    ho = _ho_items()
    excl = frozenset(H.normalize_text(t) for _k, _s, t in ho[:30])
    tune, cal = H.split_tune_groups(ho, n_tune=60, exclude=excl)
    assert len(tune) >= 60 and not set(tune) & set(cal) and set(tune) | set(cal) == {k for k, _s, _t in ho}
    text = {k: H.normalize_text(t) for k, _s, t in ho}
    tune_g, cal_g = {text[k] for k in tune}, {text[k] for k in cal}
    assert not tune_g & cal_g and not tune_g & excl
    assert H.split_tune_groups(ho, n_tune=60, exclude=excl) == (tune, cal)  # deterministic
    try:
        H.split_tune_groups(ho, n_tune=10 ** 6)
        raise AssertionError("too large n_tune accepted")
    except ValueError:
        pass


def test_pool_groups_and_draw_seed():
    pool = [("a|val_select|0", "a", "Hello, World"), ("b|train|3", "b", "hello world")]
    assert H.pool_groups(pool) == ["hello world", "hello world"]
    assert H.draw_seed("A", 1) == H.draw_seed("A", 1) != H.draw_seed("A", 2) != H.draw_seed("B", 1)
    assert 0 <= H.draw_seed("A", 1) < 16 ** 8


@pytest.fixture
def writer_inputs(tmp_path, monkeypatch):
    root = tmp_path / "derived"
    monkeypatch.setattr(H, "DERIVED_ROOT", root)
    src = root / "m4-01-02-lookahead"
    src.mkdir(parents=True)
    sessions = ["generated"]
    words = [f"fixture {_w(i)}" for i in range(900)]
    repeated = [word for word in words for _ in range(3)]
    held = [word for word in words if H.group_u(word) < H.Q]
    shared = min(held, key=lambda word: H._u(H.SALT, "tune-group", word))
    texts = {"train": repeated, "val_select": [shared.upper()]}
    (src / "sessions.json").write_text(json.dumps(sessions))
    (src / "texts.json").write_text(json.dumps({"generated": texts}))
    fields = dict(train_n=len(repeated), train_known=np.ones(len(repeated), dtype=bool),
                  val_select_n=1, val_select_known=[True])
    np.savez(src / "generated.npz", **fields)
    return src, root / "t15-calho", fields, repeated, shared


def test_write_uses_amended_groups_on_normal_entry(writer_inputs):
    src, out, _, repeated, shared = writer_inputs
    assert H.main(["write", "--derived", str(src), "--out", str(out)]) == 0
    split = json.loads((out / "split.json").read_text())
    def groups(keys):
        return {repeated[int(key.rsplit("|", 1)[1])] for key in keys}
    tune, cal = split["tune"], split["calibration_holdout"]
    assert set(tune).isdisjoint(cal) and set(tune + cal) == set(split["holdout"])
    assert groups(tune).isdisjoint(groups(cal)) and shared in groups(cal)
    assert split["rule"]["tune_rule"] == 5
    assert len(tune) == split["rule"]["tune"] == 252
    assert split["rule"]["calibration_pool"] == len(cal) + 1


@pytest.mark.parametrize("field,value", [
    ("val_select_known", None),
    ("val_select_known", np.array([], dtype=bool)),
    ("val_select_known", np.array([1])),
    ("train_known", np.array([True])),
    ("val_select_n", None),
    ("val_select_n", np.array([1])),
])
def test_write_refuses_incomplete_part(writer_inputs, field, value):
    src, out, fields, _, _ = writer_inputs
    if value is None:
        del fields[field]
    else:
        fields[field] = value
    np.savez(src / "generated.npz", **fields)
    assert H.main(["write", "--derived", str(src), "--out", str(out)]) == 2
    assert not out.exists()


def test_write_refuses_unaligned_texts_and_preserves_split(writer_inputs):
    src, out, _, _, _ = writer_inputs
    path = src / "texts.json"
    texts = json.loads(path.read_text())
    texts["generated"]["val_select"] = []
    path.write_text(json.dumps(texts))
    out.mkdir()
    (out / "split.json").write_bytes(b"prior split")
    assert H.main(["write", "--derived", str(src), "--out", str(out)]) == 2
    assert (out / "split.json").read_bytes() == b"prior split"


@pytest.mark.parametrize("part", ["train", "val_select"])
@pytest.mark.parametrize("blank", ["", "   ", "123!?"])
def test_write_requires_text_for_known_items(writer_inputs, part, blank):
    src, out, fields, _, _ = writer_inputs
    write = ["write", "--derived", str(src), "--out", str(out)]
    assert H.main(write) == 0
    before = (out / "split.json").read_bytes()
    path = src / "texts.json"
    texts = json.loads(path.read_text())
    texts["generated"][part][0] = blank
    path.write_text(json.dumps(texts))
    assert H.main(write) == 2
    assert (out / "split.json").read_bytes() == before

    fields[f"{part}_known"][0] = False
    np.savez(src / "generated.npz", **fields)
    assert H.main(write) == 0


def test_write_refuses_duplicate_sessions_and_preserves_split(writer_inputs):
    src, out, _, _, _ = writer_inputs
    write = ["write", "--derived", str(src), "--out", str(out)]
    assert H.main(write) == 0
    before = (out / "split.json").read_bytes()
    (src / "sessions.json").write_text(json.dumps(["generated", "generated"]))
    assert H.main(write) == 2
    assert (out / "split.json").read_bytes() == before


@pytest.mark.parametrize("existing", [False, True])
def test_write_refuses_sibling(writer_inputs, existing):
    src, out, _, _, _ = writer_inputs
    sibling = out.parent / "other-experiment"
    split = sibling / "split.json"
    if existing:
        sibling.mkdir()
        split.write_bytes(b"other experiment")
    assert H.main(["write", "--derived", str(src), "--out", str(sibling)]) == 2
    if existing:
        assert split.read_bytes() == b"other experiment"
    else:
        assert not sibling.exists()


def test_part_crossing_plain_vs_group_aware():
    groups = [H.normalize_text(t) for _k, _s, t in _items()]  # 300 sentences, each repeats
    plain = H.part_crossing(groups, H.draw_seed("A", 1))
    aware = H.part_crossing(groups, H.draw_seed("A", 1), group_aware=True)
    assert plain["crossing_groups"] > 0 and plain["ltt_items_sharing_a_group_with_fit_or_policy"] > 0
    assert aware["crossing_groups"] == 0 and aware["crossing_items"] == 0
    assert aware["ltt_items_sharing_a_group_with_fit_or_policy"] == 0 and sum(aware["sizes"]) == len(groups)


def test_crossing_audit_on_synthetic_parts():
    items = _items()
    parts = {"train": items,
             "val_select": [(f"v|val_select|{i}", "v", f"sentence number {_w(i % 40)}") for i in range(60)],
             "val_eval": [(f"v|val_eval|{i}", "v", f"sentence number {_w(i)}") for i in range(20)]}
    r = H.crossing_audit(parts, n_draws=3, n_tune=40)
    new = r["amendment 1 (rule 5 tune set)"]
    assert new["tune_groups_also_in_pool_A"] == 0 and new["pool_A_items_sharing_a_group_with_tune"] == 0
    for arm in ("A", "B", "R"):
        assert new[f"arm_{arm}_group_aware_split"]["crossing_groups"]["max"] == 0
    assert r["old (rule 4, plain split)"]["arm_A_plain_split"]["crossing_groups"]["max"] > 0
