"""Generated processor and MEG configuration doubles only."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base


@pytest.fixture
def release(monkeypatch):
    signal = dict(name="MegExtractor", event_types="Meg", frequency=200, mne_cpus=-1, notch_filter=50)
    geometry = dict(name="MegChannelPositions", neuro=dict(signal))
    meg = dict(extractor=signal, patchifiers={"space": {"position_extractor": geometry}})
    cfg = {"brain_model_config": {"tokenizers": {"meg": meg, "eeg": {}}}}
    raw = json.dumps(cfg).encode()
    monkeypatch.setattr(base, "CONFIG_SHA256", hashlib.sha256(raw).hexdigest())
    monkeypatch.setattr(Path, "read_bytes", lambda path: raw)
    for k, v in base.LIMITS.items():
        monkeypatch.setenv(k, v)
    torch = NS(version=NS(cuda=None, hip=None), get_num_threads=lambda: 1)
    processor = NS(from_tokenizer=lambda t: NS(neuro=NS(**t["extractor"]),
                                            positions=t["patchifiers"]["space"]["position_extractor"]))
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "neuraltrain.pretrain.encoder", NS(upgrade_config=lambda c: c))
    monkeypatch.setitem(sys.modules, "universal_brain.processor", NS(Processor=processor))
    return cfg, torch, processor


def test_serial_without_changing_filter_or_release(release):
    cfg, _, _ = release
    old = json.dumps(cfg)
    t = base._tokenizer(cfg)
    assert json.dumps(cfg) == old
    assert t["extractor"]["mne_cpus"] == 1
    p = base.load_meg_processor("generated")
    assert p.neuro.mne_cpus == 1 and p.neuro.notch_filter == 50 and p.neuro.frequency == 200
    assert p.positions == {"name": "MegChannelPositions"}


@pytest.mark.parametrize("key", tuple(base.LIMITS))
def test_environment_required(release, monkeypatch, key):
    monkeypatch.delenv(key)
    with pytest.raises(RuntimeError):
        base.load_meg_processor("generated")


def test_wrong_config(release, monkeypatch):
    monkeypatch.setattr(base, "CONFIG_SHA256", "0" * 64)
    with pytest.raises(ValueError):
        base.load_meg_processor("generated")


def test_wrong_library_or_unapplied_override(release):
    _, torch, processor = release
    torch.version.hip = "enabled"
    with pytest.raises(RuntimeError):
        base.load_meg_processor("generated")
    torch.version.hip = None
    torch.get_num_threads = lambda: 4
    with pytest.raises(RuntimeError):
        base.load_meg_processor("generated")
    torch.get_num_threads = lambda: 1
    processor.from_tokenizer = lambda t: NS(neuro=NS(mne_cpus=-1), positions={})
    with pytest.raises(RuntimeError):
        base.load_meg_processor("generated")
