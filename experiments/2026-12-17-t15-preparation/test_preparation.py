"""Only generated validation curves, texts and masks. No training or file preparation."""

import ast
import hashlib
import json
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget as B
import split_guard as G
sys.path.pop(0)


def curve(steps):
    # Separate fixture formula and reporting cadence.
    rows = []
    for i in range(1, 21):
        step = steps * i // 20
        lr = .0001 + .0049 * math.cos(math.pi * (step - 1000) / (2 * (steps - 1000))) ** 2
        per = .01 * i + (0 if steps == 115000 else .03)
        rows.append(dict(step=step, fraction=i / 20, val_per={"0": per}, score=per,
                         val_loss={"0": 1}, lr=lr, train_hours=i, eval_sec=1, report_point=i % 5 == 0))
    return rows


def lines(rows):
    return b"\n".join(json.dumps(row).encode() for row in rows)


def evidence(raw):
    return dict(recipe=B.recipe(B.SHORT), metrics_sha256=hashlib.sha256(raw).hexdigest(),
                original_wall_s=200000, short_wall_s=100000)


def test_schedule_matches_trainer_formula():
    # Isolate arithmetic only. The trainer module must never be imported.
    tree = ast.parse((B.BASE / "train.py").read_bytes())
    func, = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "lr_at"]
    for total in (57500, 115000):
        cfg = B.recipe(total)["train"]
        scope = dict(TC=cfg, total=total, math=math)
        exec(compile(ast.Module(body=[func], type_ignores=[]), "<lr>", "exec"), scope)
        for i in [0, 999, 1000, total - 1, *(s for s, _ in B.schedule(cfg))]:
            assert B.lr_at(i, cfg) == scope["lr_at"](i)


def test_final_not_best_or_midpoint():
    raw = lines(curve(57500))
    out = B.compare(lines(curve(115000)), raw, evidence(raw))
    assert out["final_per_delta"] == pytest.approx(.03)
    assert [r["step"] for r in out["short"]] == [14375, 28750, 43125, 57500]
    assert out["wall_s_saved"] == 100000 and out["wall_ratio"] == .5


@pytest.mark.parametrize("fault", ["partial", "duplicate", "lr", "split", "nan", "wall",
                                  "recipe", "digest", "lookahead", "midpoint", "long", "too_short"])
def test_reject(fault):
    orig, rows = curve(115000), curve(57500)
    if fault == "partial":
        rows.pop()
    if fault == "duplicate":
        rows[2] = rows[1]
    if fault == "lr":
        rows[4]["lr"] = orig[4]["lr"]
    if fault == "split":
        rows[0]["val_eval"] = {}
    if fault == "nan":
        rows[1]["score"] = float("nan")
    if fault == "lookahead":
        rows[8]["val_per"] = {"1": .5}
    if fault == "midpoint":
        rows = orig[:10]
    if fault == "long":
        orig[-1]["step"] -= 1
    raw = lines(rows)
    info = evidence(raw)
    if fault == "wall":
        info["short_wall_s"] = False
    if fault == "too_short":
        info["short_wall_s"] = 1
    if fault == "recipe":
        info["recipe"]["train"]["batch"] = 96
    if fault == "digest":
        info["metrics_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        B.compare(lines(orig), raw, info)


@pytest.mark.parametrize("side", ["original", "short"])
@pytest.mark.parametrize("fault", ["decrease", "training_only", "below_bound", "at_bound", "zero_eval"])
def test_whole_run_lower_bound(side, fault):
    original, short = curve(115000), curve(57500)
    rows = original if side == "original" else short
    for row in rows:
        row["eval_sec"] = 100
    # The trainer rounds one cumulative train duration and 20 separate evals.
    wall = 73997.2
    if fault == "decrease":
        rows[10]["train_hours"] = 9
    elif fault == "training_only":
        wall = 72000
    elif fault == "below_bound":
        wall = 73997.199
    elif fault == "zero_eval":
        rows[0]["eval_sec"] = 0
        wall = 73897.2  # a zero-duration row cannot contribute negative time
    raw = lines(short)
    info = evidence(raw)
    info[side + "_wall_s"] = wall
    if fault == "at_bound":
        assert B.compare(lines(original), raw, info)[side + "_wall_s"] == wall
    else:
        with pytest.raises(ValueError, match="cumulative|wall"):
            B.compare(lines(original), raw, info)


def version():
    stamp = [1, 2, 3, 4, 5]
    return [stamp, stamp, [["B", stamp], ["A", stamp]]]


def metadata():
    return {s: dict(val_eval=['sealed "],{\\', "sealed"], train=["Hello!", "sealed"],
                    test=["sealed"], val_select=["Hello"]) for s in ("A", "B")}


def mask(name, part):
    assert part in ("train", "val_select")
    return (2, [True, False]) if part == "train" else (1, [True])


def test_skip_before_decode_and_keep_roster_order(monkeypatch):
    raw = json.dumps(metadata()).encode()
    decode = json.loads

    def limited(token):
        assert b"sealed" not in token
        return decode(token)

    monkeypatch.setattr(G.json, "loads", limited)
    parts = G.guarded_parts(version, lambda: raw, mask)
    assert parts == {p: [(f"{s}|{p}|0", s, text) for s in ("B", "A")]
                     for p, text in [("train", "Hello!"), ("val_select", "Hello")]}


def test_registered_group_exclusion():
    data = metadata()
    data["A"]["train"] = ["Hello!", "Other"]
    parts = G.guarded_parts(version, lambda: json.dumps(data).encode(),
                            lambda s, p: (2, [True, True]) if (s, p) == ("A", "train") else mask(s, p))
    tune, cal = G.H.split_tune_groups(parts["train"], n_tune=1,
                                      exclude=frozenset(G.H.pool_groups(parts["val_select"])))
    assert tune == ["A|train|1"]
    assert set(cal) == {"A|train|0", "B|train|0"}


def test_stamp_mutated_in_place():
    stamps = version()

    def read():
        stamps[1][2] += 1
        return json.dumps(metadata()).encode()

    with pytest.raises(ValueError):
        G.guarded_parts(lambda: stamps, read, mask)


def test_registered_reader_parity(tmp_path):
    import numpy as np

    data = metadata()
    data["B"]["train"][0] = "Known " + "".join(map(chr, range(128))) + " \u2603"
    raw = json.dumps(data).encode()
    (tmp_path / "sessions.json").write_text('["B","A"]', encoding="ascii")
    (tmp_path / "texts.json").write_bytes(raw)
    for name in data:
        np.savez(tmp_path / f"{name}.npz", train_n=2, train_known=[True, False],
                 val_select_n=1, val_select_known=[True])
    expected = G.H.load_parts(tmp_path, names=("train", "val_select"))
    assert G.guarded_parts(version, lambda: raw, mask) == expected


@pytest.mark.parametrize("fault", ["source", "roster", "alias", "missing", "duplicate", "unexpected",
                                  "shape", "type", "blank", "trailing", "malformed"])
def test_fail_closed(fault):
    before, after = version(), version()
    data = metadata()
    if fault == "source":
        after[1][-1] += 1
    if fault == "roster":
        del data["B"]
    if fault == "alias":
        before[2][0][0] = "a"
    if fault == "missing":
        del data["B"]["val_select"]
    if fault == "unexpected":
        data["A"]["features"] = []
    if fault == "shape":
        data["B"]["train"].pop()
    if fault == "blank":
        data["B"]["train"][0] = "123"
    raw = json.dumps(data).encode()
    if fault == "duplicate":
        raw = raw.replace(b'"train":', b'"train":["x","y"],"tr\\u0061in":', 1)
    if fault == "trailing":
        raw += b"[]"
    if fault == "malformed":
        raw = raw.replace(b'["sealed"]', b'["sealed",]')
    reader = (lambda *_: (2, [1, 0])) if fault == "type" else mask
    stamps = iter([before, after])
    with pytest.raises(ValueError, match="invalid or inconsistent"):
        G.guarded_parts(lambda: next(stamps), lambda: raw, reader)
