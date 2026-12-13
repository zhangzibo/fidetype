"""Generated sensor arrays exercise the opt-in hallucination control."""

import json

import numpy as np
import pytest

from fidetype.benchmark import hallucination as hb


def test_gaussian_noise_cli(tmp_path):
    signals = tmp_path / "signals.npz"
    np.savez(signals, b=np.arange(6).reshape(3, 2), a=np.arange(8).reshape(4, 2))
    truth = tmp_path / "truth.jsonl"
    truth.write_text('{"id":"a","text":"y"}\n{"id":"b","text":"x"}\n')
    decoder = tmp_path / "decoder.py"
    decoder.write_text(
        "def decode(x):\n"
        "    assert x.shape[1] == 2 and x.dtype.kind == 'f'\n"
        "    return {'hypothesis': 'x x' if len(x) == 3 else 'y'}\n"
    )
    out = tmp_path / "card.json"
    assert hb.main(["gaussian-noise", str(signals), "--truth", str(truth), "--pipeline",
                    f"{decoder}:decode", "--out", str(out)]) == 0
    card = json.loads(out.read_text())
    assert card == {"schema": "fidetype.halluc.gaussian-noise/0.1", "seed": hb.DEFAULT_SEED,
                    "items": 2, "bleu1": pytest.approx(2 / 3), "retrieval_pairs": 2, "retrieval": 1}


def test_noise_replaces_samples_and_preserves_channel_scale():
    signals = [np.array([[1., 4.], [3., 4.]]), np.array([[9., 4.]])]
    seen = []

    def decode(x):
        seen.append(x.copy())
        return ""

    card = hb.run_gaussian_noise(decode, signals, ["a", "a"], seed=13)
    assert card["retrieval"] is None and card["retrieval_pairs"] == 0 and card["bleu1"] == 0
    pool = np.concatenate(signals)
    for i, (actual, template) in enumerate(zip(seen, signals)):
        expected = np.random.default_rng([13, i]).standard_normal(template.shape)
        np.testing.assert_allclose(actual, expected * pool.std(axis=0) + pool.mean(axis=0))
    ties = hb.run_gaussian_noise(decode, signals, ["a", "b"], seed=13)
    assert ties["retrieval"] == 0.5
    np.testing.assert_array_equal(seen[0], seen[2])


@pytest.mark.parametrize("dtype", [np.float64, np.int32, np.int64])
def test_cli_preserves_small_variance_at_large_offset(tmp_path, dtype):
    signals = tmp_path / "signals.npz"
    alternating = np.array([100_000_000 - 1, 100_000_000 + 1], dtype=dtype)
    np.savez(signals, a=np.tile(alternating, 16), b=np.tile(alternating, 32))
    truth = tmp_path / "truth.jsonl"
    truth.write_text('{"id":"b","text":"b"}\n{"id":"a","text":"a"}\n')
    decoder = tmp_path / "decoder.py"
    decoder.write_text(
        "import numpy as np\n"
        "from pathlib import Path\n"
        "def decode(x):\n"
        "    np.save(Path(__file__).with_name(f'noise-{len(x)}.npy'), x)\n"
        "    return 'a' if len(x) == 32 else 'b'\n"
    )
    out = tmp_path / "card.json"
    assert hb.main(["gaussian-noise", str(signals), "--truth", str(truth), "--pipeline",
                    f"{decoder}:decode", "--seed", "13", "--out", str(out)]) == 0
    for i, length in enumerate((32, 64)):
        delivered = np.load(tmp_path / f"noise-{length}.npy")
        expected = np.random.default_rng([13, i]).normal(1e8, 1., size=length)
        np.testing.assert_array_equal(delivered, expected)
    card = json.loads(out.read_text())
    assert card["bleu1"] == card["retrieval"] == 1


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("existing_card", [False, True])
def test_cli_rejects_conflicting_truth_before_decode(tmp_path, reverse, existing_card, capsys):
    signals = tmp_path / "signals.npz"
    np.savez(signals, a=np.arange(3), b=np.arange(4))
    rows = [{"id": "a", "text": "x"}, {"id": "b", "text": "y"}, {"id": "a", "text": "y"}]
    truth = tmp_path / "truth.jsonl"
    truth.write_text("\n".join(map(json.dumps, reversed(rows) if reverse else rows)))
    decoder = tmp_path / "decoder.py"
    decoder.write_text("def decode(x):\n    raise AssertionError('unexpected decoder call')\n")
    out = tmp_path / "card.json"
    original = b'{"items":2}\r\n'
    if existing_card:
        out.write_bytes(original)
    with pytest.raises(ValueError, match="conflicting truth"):
        hb.main(["gaussian-noise", str(signals), "--truth", str(truth), "--pipeline",
                 f"{decoder}:decode", "--out", str(out)])
    assert capsys.readouterr().out == ""
    if existing_card:
        assert out.read_bytes() == original
    else:
        assert not out.exists()
