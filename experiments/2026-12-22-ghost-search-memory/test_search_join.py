"""Generated fixtures only."""
import importlib.util
import io
from pathlib import Path
import struct

import numpy as np
import pytest


def module(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


r = module("run")
f = module("fixations")


def fixtures():
    enc = [dict(task="Search", subj="100", task_num="1", trial_num=str(i + 1), timeout="0",
                scene=str(i // 5), obj=str(i), rt="1.5") for i in range(50)]
    test = [dict(row, trial_num="1", obj_type="Target", rk_judg="New" if i % 2 else "Remember")
            for i, row in enumerate(enc)]
    fix = [dict(row, trial_num=i + 1, task_num=1, subj=100, obj_type="Target",
                fix_obj=str(i), fix_dur=.125) for i, row in enumerate(enc)]
    return enc, test[::-1], {k: [row[k] for row in fix] for k in fix[0]}


def test_target_not_cue_or_recognition_order():
    e, t, z = fixtures()
    e[3]["timeout"] = "1"
    z["fix_obj"][0] = "1"
    who, dwell, rt, y = r.join(e, t, z)
    assert who == 100 and dwell[:3] == [0, 250, 125]
    assert rt[2] == 1500 and np.isnan(rt[3]) and y[:4] == [1, 0, 1, 0]


@pytest.mark.parametrize("problem", ["missing", "duplicate", "identity", "tracking", "scene", "order"])
def test_no_partial_join(problem):
    e, t, z = fixtures()
    if problem == "missing":
        t.pop()
    if problem == "duplicate":
        t.append(t[0])
    if problem == "identity":
        z["obj"][4] = "wrong"
    if problem == "tracking":
        z["subj"][:5] = [101] * 5
    if problem == "scene":
        z["fix_obj"][1] = "17"
    if problem == "order":
        e.reverse()
    with pytest.raises(ValueError):
        r.join(e, t, z)


def test_five_search_scenes():
    e, t, z = fixtures()
    for row in e + t:
        row["scene"] = str(int(row["obj"]) // 10)
    z["scene"] = [r["scene"] for r in e]
    with pytest.raises(ValueError):
        r.join(e, t, z)
    assert len(r.join(e, t, z, search_scenes=True)[1]) == 50
    z["subj"][:10] = [101] * 10
    with pytest.raises(ValueError):
        r.join(e, t, z, search_scenes=True)


def test_decoder_and_pin(tmp_path):
    stream = io.BytesIO(struct.pack(">iiii", 13, 2, 45, -1))
    assert f.Reader(stream).item(True).tolist() == [45, -1]
    with pytest.raises(ValueError):
        f.Reader(io.BytesIO(struct.pack(">i", 90))).item()
    path = tmp_path / "generated"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        f.fixation_table(path)


def test_feature_adapter():
    channels = list(r.mattered.EEG_CHANNELS) + ["Fp1", "Fp2"] + [f"other{i}" for i in range(32)]
    x = np.zeros((50, 62, 3500), dtype=np.float32)
    a, e = r.features(channels, x)
    assert a.shape == (50, 18) and e.shape == (50, 224)
    assert np.isfinite(a).all() and np.isfinite(e).all()
    with pytest.raises(ValueError):
        r.features(channels[:-1] + ["Tp9"], x)
