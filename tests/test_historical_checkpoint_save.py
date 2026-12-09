"""Windows readers of historical model files can outlive one training checkpoint."""

import os
from types import SimpleNamespace

import pytest

from fidetype.utils import atomic
from fidetype.utils.torch_save import save_checkpoint


@pytest.mark.skipif(os.name != "nt", reason="requires native Windows file sharing")
@pytest.mark.parametrize("exhaust", [False, True])
def test_checkpoint_reader(tmp_path, monkeypatch, capsys, exhaust):
    torch = pytest.importorskip("torch")
    target = tmp_path / "latest.pt"
    old = {"step": 1, "model": torch.tensor([1.])}
    new = {"step": 2, "model": torch.tensor([2.])}
    torch.save(old, target)
    previous = target.read_bytes()
    elapsed = [0.]
    with target.open("rb") as reader:
        def sleep(delay):
            assert delay > 0 and target.read_bytes() == previous
            if exhaust:
                elapsed[0] += atomic.DEFAULT_TIMEOUT_S
            else:
                reader.close()
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
        if exhaust:
            with pytest.raises(PermissionError):
                save_checkpoint(new, target)
            assert target.read_bytes() == previous
        else:
            save_checkpoint(new, target)
            loaded = torch.load(target, weights_only=True)
            assert loaded["step"] == 2 and torch.equal(loaded["model"], new["model"])
    assert ": retry 1 " in capsys.readouterr().err
