"""Generated metadata only. All cases run without trial files or a decoder."""
import hashlib
import itertools
import json
import string
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tune_smoke as smoke


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    out = tmp_path / "t15-calho"
    source = tmp_path / "m4-01-02-lookahead"
    source.mkdir()
    # Exactly 250 eligible held-out items; the other group occurs in val_select.
    words = ("generated " + c for c in string.ascii_lowercase)
    tune, excluded = itertools.islice((w for w in words if smoke.H.group_u(w) < smoke.H.Q), 2)
    texts = {"fixture": {"train": [tune] * 250 + [excluded] * 1966, "val_select": [excluded]}}
    (source / "sessions.json").write_text(json.dumps(["fixture"]), encoding="utf-8")
    (source / "texts.json").write_text(json.dumps(texts), encoding="utf-8")
    np.savez(source / "fixture.npz", train_n=2216, train_known=np.ones(2216, dtype=bool),
             val_select_n=1, val_select_known=np.ones(1, dtype=bool))
    monkeypatch.setattr(smoke.H, "DERIVED_ROOT", tmp_path)
    assert smoke.H.main(["write", "--derived", str(source), "--out", str(out), "--tune-labels"]) == 0
    path = out / "split.json"
    split = json.loads(path.read_bytes())
    assert len(split["tune"]) == 250
    # Only the separate preparation step may read source labels and archive members.
    monkeypatch.setattr(smoke.H, "load_parts", lambda *a, **kw: pytest.fail("opened trial partitions"))
    monkeypatch.setattr(np, "load", lambda *a, **kw: pytest.fail("opened a trial archive"))
    return split, path


def test_normal_entry_and_decoder_input_order(manifest, capsys):
    assert smoke.main([]) == 0
    assert capsys.readouterr().out == "validated 250 tune keys\n"
    subset = ["fixture|train|249", "fixture|train|1"]
    assert smoke.main(["--keys", *subset]) == 0
    assert capsys.readouterr().out == "validated 2 tune keys\n"
    assert smoke.validated_tune_keys(iter(subset)) == tuple(subset)


@pytest.mark.parametrize("keys", [
    ["fixture|val_eval|1"],
    ["fixture|train|0", "fixture|val_eval|1"],
    ["fixture|train|0", "fixture|val_select|1"],
    ["fixture|train|0", "fixture|train|250"],
    ["fixture|train|2216"],
    ["fixture|train|0", "fixture|train|0"],
])
def test_refuse_whole_batch_before_decode(manifest, keys, capsys):
    assert smoke.main(["--keys", *keys]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "refused" in captured.err
    decoded = []
    with pytest.raises(ValueError):
        for key in smoke.validated_tune_keys(keys):
            decoded.append(key)
    assert decoded == []


@pytest.mark.parametrize("change", ["legacy", "overlap", "evaluation", "missing"])
def test_refuse_inconsistent_split(manifest, change):
    split, path = manifest
    if change == "legacy":
        split["rule"]["tune_rule"] = 4
    elif change == "overlap":
        split["calibration_holdout"][0] = split["tune"][0]
    elif change == "evaluation":
        old = split["tune"][0]
        split["tune"][0] = "fixture|val_eval|0"
        split["holdout"][split["holdout"].index(old)] = split["tune"][0]
    else:
        split["tune"].pop()
    path.write_text(json.dumps(split), encoding="utf-8")
    assert smoke.main([]) == 2


def test_registered_pin_and_projection_reject_a_partition_swap(manifest, capsys):
    split, path = manifest
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    swapped = split["calibration_holdout"][0]
    assert smoke.main(["--split-sha256", expected]) == 0
    assert smoke.main(["--keys", swapped]) == 2
    capsys.readouterr()
    split["tune"][0], split["calibration_holdout"][0] = swapped, split["tune"][0]
    path.write_text(json.dumps(split), encoding="utf-8")
    for options in ([], ["--split-sha256", expected]):
        assert smoke.main([*options, "--keys", swapped]) == 2
        captured = capsys.readouterr()
        assert not captured.out and "refused" in captured.err and swapped not in captured.err
    with pytest.raises(ValueError, match="tune references"):
        smoke.validated_tune_keys([swapped])
    with pytest.raises(ValueError, match="verified SHA-256"):
        smoke.validated_tune_keys(expected_split_sha256=expected)


def test_split_only_requires_a_trusted_pin(manifest):
    split, path = manifest
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    (path.parent / "tune-labels.json").unlink()  # disposable generated fixture
    assert smoke.main([]) == 2
    assert smoke.validated_tune_keys(expected_split_sha256=expected) == tuple(split["tune"])
