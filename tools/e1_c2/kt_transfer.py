"""Generated CPU check of the K -> Willett interface. No recording or model I/O.

Supply trusted isolated E1a definitions at 10cfa34a, the ordered plain dict
from trunk_state, and the source's declared TrunkCfg fields as a plain dict.
Pin each name to SHA-256 of its contiguous little-endian float32 bytes before
handoff. Keep the generated donor fixed across fits. The caller authenticates
the code, layout, token order, frame clock and pins together, and supplies
pooled training-prefix mean and floored SD vectors. A matching state cannot
prove how it was produced. No KT front end, training or clearance here.
"""
from dataclasses import asdict
from hashlib import sha256
import sys


_TOKENS = ("<blank>", *(chr(i) for i in range(32, 127)), "⌫", "⏎")
_LAYOUT = dict(d=512, kernel=5, dilations=(1, 2, 4, 8)*2, ff_mult=2,
               dropout=0.1, vocab=98, conv_impl="torch")


def _require(ok):
    if not ok:
        raise ValueError("incompatible generated K transfer")


def _layout(fields):
    _require(type(fields) is dict and all(type(k) is str for k in fields)
             and fields.keys() == _LAYOUT.keys()
             and all(type(fields[k]) is type(v) for k, v in _LAYOUT.items())
             and all(type(n) is int for n in fields["dilations"]) and fields == _LAYOUT)


def _tensor(t, shape, torch):
    _require(type(t) is torch.Tensor and t.device.type == "cpu" and t.layout == torch.strided
             and t.dtype == torch.float32 and tuple(t.shape) == shape and t.is_contiguous()
             and not t.requires_grad and not t.is_neg() and not t.is_inference()
             and not t.has_names() and torch.isfinite(t).all().item())


def transfer(state, *, rate_hz, tokens, layout, pins, seed, mean, std, e1):
    """Return a new trainable XBody. Only its 68 shared tensors come from K."""
    import torch

    _require(not torch.version.hip and not torch.version.cuda and sys.byteorder == "little"
             and torch.get_default_device().type == "cpu" and torch.get_default_dtype() == torch.float32
             and not torch.is_inference_mode_enabled())
    _require(type(seed) is int and seed in (0, 1) and type(rate_hz) is int and rate_hz == 100
             and type(tokens) is tuple and all(type(t) is str for t in tokens) and tokens == _TOKENS)
    _layout(layout)
    cfg = e1.TrunkCfg()
    _layout(asdict(cfg))
    _require(type(state) is dict and type(pins) is dict and len(state) == len(pins) == 68
             and all(type(k) is str for k in (*state, *pins)) and state.keys() == pins.keys())
    _tensor(mean, (192,), torch)
    _tensor(std, (192,), torch)
    _require((std >= 0.1).all().item())

    # Same construction order as E1a scratch, without advancing caller RNG.
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        model = e1.XBody(cfg, "willett", n_sessions=10)
    expected = e1.trunk_state(model.state_dict())
    _require(tuple(state) == tuple(expected) and sum(t.numel() for t in expected.values()) == 8484962)
    spans = [(t.data_ptr(), t.data_ptr() + t.nbytes) for t in (mean, std)]
    for name, dst in expected.items():
        t = state[name]
        _tensor(t, tuple(dst.shape), torch)
        _require(type(pins[name]) is str and sha256(t.numpy()).hexdigest() == pins[name])
        spans.append((t.data_ptr(), t.data_ptr() + t.nbytes))
    spans.sort()
    _require(all(end <= start for (_, end), (start, _) in zip(spans, spans[1:])))

    with torch.no_grad():
        _require(e1.load_trunk(model, state) == 68)
        model.mean.copy_(mean)
        model.std.copy_(std)
    # Check installed bytes, including blank bias and all LayerNorm parameters.
    for name, t in e1.trunk_state(model.state_dict()).items():
        _require(sha256(t.numpy()).hexdigest() == pins[name])
    return model
