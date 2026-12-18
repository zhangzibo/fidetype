"""Generated inventories only. No replay, held-out loader or card writer."""

from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
import sys

import pytest


api = runpy.run_path(str(Path(__file__).with_name("validate_inputs.py")))


def inventory(decoder):
    t12 = decoder == "t12"
    split = "trust_pool" if t12 else "val_select"
    real = []
    for i in range(480 if t12 else 722):
        role = ("fit_a" if i < 240 else "calibration") if t12 else "val_select"
        real.append([role, sha256(str(i).encode()).hexdigest(), i + 1, 41])
    expected = [row + [sha256(f"draw-{i}".encode()).hexdigest()] for i, row in enumerate(real)]
    pin = sha256(json.dumps([decoder, split, expected], separators=(",", ":")).encode()).hexdigest()
    tracks = {"real": real}
    for level in ("noise_mix_5", "noise_mix_10"):
        tracks[level] = [row.copy() for row in expected]
    return dict(decoder=decoder, split=split, tracks=tracks), pin


@pytest.mark.parametrize("decoder", ["t15", "m413", "t12"])
def test_metadata_only(decoder, monkeypatch, capsys, tmp_path):
    doc, pin = inventory(decoder)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(doc)))
    api["main"](["--roster-sha256", pin])
    assert json.loads(capsys.readouterr().out) == dict(
        decoder=decoder, split=doc["split"], paired_rows=480 if decoder == "t12" else 722,
        levels=["noise_mix_5", "noise_mix_10"], metadata_only=True)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("case", ["val_eval", "test", "mixed", "signal", "card", "missing",
                                  "old_level", "pin", "order", "shape", "draw", "repeat", "duplicate"])
def test_reject(case):
    doc, pin = inventory("t12" if case == "test" else "t15")
    tracks = doc["tracks"]
    if case in ("val_eval", "test"):
        doc["split"] = case
    elif case == "mixed":
        tracks["real"][0][0] = "val_eval"
    elif case in ("signal", "card"):
        doc[case] = "unexpected"
    elif case == "missing":
        tracks["noise_mix_10"].pop()
    elif case == "old_level":
        tracks["noise_mix_25"] = tracks.pop("noise_mix_5")
    elif case == "pin":
        pin = "0" * 64
    elif case == "order":
        tracks["noise_mix_5"].reverse()
    elif case == "shape":
        tracks["noise_mix_10"][0][2] = True
    elif case == "draw":
        tracks["noise_mix_5"][1][4] = "0" * 64
    elif case == "repeat":
        for level in ("noise_mix_5", "noise_mix_10"):
            tracks[level][1][4] = tracks[level][0][4]
    elif case == "duplicate":
        tracks["real"][1] = tracks["real"][0]
    with pytest.raises(ValueError):
        api["validate"](doc, pin)


def test_coordinated_draw_swap_rejected():
    doc, pin = inventory("t12")
    for level in ("noise_mix_5", "noise_mix_10"):
        a, b = doc["tracks"][level][:2]
        assert a[2] != b[2]
        a[4], b[4] = b[4], a[4]
    with pytest.raises(ValueError, match="draw digest mismatch"):
        api["validate"](doc, pin)


def test_no_destination_or_duplicate_split(monkeypatch, tmp_path, capsys):
    card = tmp_path / "old.json"
    card.write_bytes(b"generated")
    args = ["--roster-sha256", "0" * 64]
    with pytest.raises(SystemExit):
        api["main"]([*args, "--destination", str(card)])
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"split":"test","split":"val_select"}'))
    with pytest.raises(SystemExit):
        api["main"](args)
    assert card.read_bytes() == b"generated" and not capsys.readouterr().out
