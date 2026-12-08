"""Generated KT-sEMG burst through the preparation and replay entries."""

from pathlib import Path

import numpy as np
import pytest

from fidetype import pretrained
from test_kt_count_items import _run


def test_prepare_preserves_burst_scores_and_oracle_times(tmp_path, monkeypatch):
    examples = Path(__file__).resolve().parents[1] / "examples" / "three-device-replay"
    monkeypatch.syspath_prepend(str(examples))
    import prepare_wrist
    import replay

    run = _run(tmp_path / "inputs")
    weights = tmp_path / "toy"
    model = pretrained.toy_model("key-lda", folder=weights)
    expected = model.decode_file(run, limit=2)[1]

    def load(name, *, weights, download):
        assert name == "kt-semg-lda" and weights == tmp_path / "toy" and download is False
        return model

    monkeypatch.setattr(pretrained, "load", load)
    args = ["--run", str(run), "--weights", str(weights), "--burst", "1"]
    out = tmp_path / "private" / "burst.npz"
    prepare_wrist.main([*args, "--out", str(out)])
    actual, _ = replay.decode_segment(out, "wrist")
    np.testing.assert_array_equal(actual.frame_times, expected.frame_times)
    np.testing.assert_allclose(actual.log_probs, expected.log_probs, atol=1e-6)
    for key in ("decoder.weights_sha256", "fidetype.replay", "fidetype.timing", "stream.id", "data.licence"):
        assert actual.meta[key] == expected.meta[key]
    assert actual.latency == expected.latency
    assert actual.meta["fidetype.upstream_adapter"] == expected.meta["adapter.name"]
    with pytest.raises(FileExistsError):
        prepare_wrist.main([*args, "--out", str(out)])

    # Change the reference characters while keeping every time and boundary.
    keylog = run.with_name("run3_keys.txt")
    lines = keylog.read_text().splitlines()
    keylog.write_text("\n".join("z " + line.split()[1] for line in lines) + "\n")
    other = out.with_name("other.npz")
    prepare_wrist.main([*args, "--out", str(other)])
    changed, _ = replay.decode_segment(other, "wrist")
    np.testing.assert_array_equal(changed.frame_times, actual.frame_times)
    np.testing.assert_array_equal(changed.log_probs, actual.log_probs)
