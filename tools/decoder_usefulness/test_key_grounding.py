"""Synthetic validation metadata and SDK key-column arrays. No experiment imports."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.adapters import emg2qwerty as emg
from fidetype.benchmark.tracks import id_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.decoder_usefulness.key_grounding import Session, shuffled_controls
from tools.decoder_usefulness.prefix import VOCAB


def inventory(sessions):
    records = [[f"u{i}-s0-shuf33.npy", s.session, s.weights_sha256, s.n_frames, s.shuf33_sha256,
                [[r["unit"], r["lo"], r["hi"], r["end"]] for r in s.prompts]]
               for i, s in enumerate(sessions)]
    return sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest()


@pytest.fixture(scope="module")
def matrices():
    rng = np.random.default_rng(19)
    arrays = {}
    for i in range(8):
        x = rng.normal(size=(460, len(VOCAB))).astype(np.float32)
        x -= np.logaddexp.reduce(x, axis=1, keepdims=True)
        arrays[f"u{i}-s0-shuf33.npy"] = emg.merge_to_key_ctc(x, VOCAB)
    return arrays


@pytest.fixture
def case(matrices):
    sources, units = [], []
    for i, x in enumerate(matrices.values()):
        session = f"generated-{i}"
        group = id_hash("emg2qwerty", session)
        rows = []
        for k in range(153):
            unit = f"{group}#{2*k}"
            lo = 3*k + 1
            rows.append(dict(session=session, i=i, j=0, split="val", unit=unit, prompt_index=2*k,
                             lo=lo, hi=lo+2, end=min(lo+22, len(x))))
            units.append(unit)
        sources.append(Session(session, sha256(session.encode()).hexdigest(), len(x),
                               sha256(x.tobytes()).hexdigest(), tuple(rows)))
    status = dict(arm="P", status="guard", n_cal=len(units),
                  cal_digest=sha256("\n".join(sorted(units)).encode()).hexdigest()[:16])
    return tuple(sources), status


def test_pooled_windows_and_adapter_receipts(case, matrices):
    sessions, primary = case
    reads = []
    buf = np.empty_like(next(iter(matrices.values())))

    def read(name):
        reads.append(name)
        buf[:] = matrices[name]
        return buf

    shuffled, receipts = shuffled_controls(*case, expected_sha256=inventory(sessions), read=read)
    assert reads == list(matrices)
    buf.fill(0)
    # P11-09 calibrate_arm / Windows.get, then p11_bound.checked_control's wire format.
    rows = [r for s in sessions for r in s.prompts]
    draw = sorted(np.random.default_rng(0).choice(len(rows), size=300, replace=False).tolist())
    assert list(shuffled) == list(receipts) == [rows[k]["unit"] for k in draw]
    assert any(rows[k]["end"] < rows[k]["hi"] + 20 for k in draw)
    for k in draw:
        r = rows[k]
        i, unit, lo, end = r["i"], r["unit"], r["lo"], r["end"]
        source = f"u{i}-s0-shuf33.npy"
        expected = np.array(matrices[source][lo:end], np.float32)
        assert shuffled[unit].flags.owndata and shuffled[unit].tobytes() == expected.tobytes()
        assert receipts[unit] == dict(source=source, session=r["session"], unit=unit, lo=lo, end=end,
                                      weights_sha256=sessions[i].weights_sha256,
                                      sha256=sha256(expected.astype("<f4").tobytes()).hexdigest())


@pytest.mark.parametrize("fault", ["arm", "refusal", "digest", "count", "missing", "session", "role", "slot",
                                   "unit", "index", "order", "short", "tail", "duplicate", "weights", "pin"])
def test_reject_before_request(case, fault):
    sessions, primary = case
    pin = inventory(sessions)
    last = sessions[-1]
    row = last.prompts[-1]
    if fault in ("arm", "refusal", "digest", "count"):
        primary.update({"arm": dict(arm="H"), "refusal": dict(status="refused"),
                        "digest": dict(cal_digest="unknown"), "count": dict(n_cal=1223)}[fault])
    elif fault == "weights":
        sessions = sessions[:-1] + (replace(last, weights_sha256="b"*64),)
    elif fault == "pin":
        # Same sorted unit digest and legal bounds. The independent window pin must catch it.
        row["hi"] += 1
    else:
        if fault == "missing":
            sessions = sessions[:-1]
        elif fault == "order":
            sessions = sessions[::-1]
        elif fault == "duplicate":
            last.prompts[-1].update(last.prompts[-2])
        else:
            row.update({"session": dict(session="other"), "role": dict(split="test"), "slot": dict(j=1),
                        "unit": dict(unit="other"), "index": dict(prompt_index=True),
                        "short": dict(hi=row["lo"]+1), "tail": dict(end=row["end"]-1)}[fault])
        pin = inventory(sessions)
    reads = []
    with pytest.raises(ValueError):
        shuffled_controls(sessions, primary, expected_sha256=pin, read=reads.append)
    assert reads == []


@pytest.mark.parametrize("fault", ["gap", "swapped", "rank", "dtype", "nan", "mass", "read"])
def test_whole_source_checked_and_private_errors(case, matrices, fault, capsys):
    sessions, primary = case
    name = list(matrices)[-1]
    x = matrices[name].copy()
    if fault == "gap":
        x[0] = x[1]  # normalized but changed outside every extracted window
    elif fault == "swapped":
        x = next(iter(matrices.values()))
    elif fault == "rank":
        x = x.reshape(-1)
    elif fault == "dtype":
        x = x.astype(np.float64)
    elif fault in ("nan", "mass"):
        x[0, 0] = np.nan if fault == "nan" else 1.
        sessions = sessions[:-1] + (replace(sessions[-1], shuf33_sha256=sha256(x).hexdigest()),)

    def read(key):
        if key != name:
            return matrices[key]
        if fault == "read":
            raise OSError("private-marker")
        return x

    with pytest.raises(ValueError, match="^incomplete or mismatched P11 shuffled controls$") as exc:
        shuffled_controls(sessions, primary, expected_sha256=inventory(sessions), read=read)
    assert exc.value.__cause__ is exc.value.__context__ is None
    assert capsys.readouterr() == ("", "")
