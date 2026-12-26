"""P15-67 section 4. Generated CPU target initialization only.

Inject the verified f22fb254 F3 definitions. Upstream authenticates the source
fit, checkpoint step, vocabulary and original unwrapped P11-01 CRT state.
Supply independent name -> SHA-256 pins for *all* its tensors (C-order, little
endian float32 bytes), and keep the source fixed. Never derive trusted pins
from the candidate. These checks establish consistency, not training provenance.
No cache, historical checkpoint loader, optimizer or training is needed.
"""

from collections.abc import Mapping
from hashlib import sha256
from types import SimpleNamespace


def _digest(t):
    return sha256(t.detach().contiguous().numpy()).hexdigest()


def _transfer(model, arm, source, pins, torch):
    if not isinstance(source, Mapping) or not isinstance(pins, Mapping):
        raise ValueError("expected CRT state and independent tensor pins")
    state, hashes = dict(source), dict(pins)
    target = model.state_dict()
    trunk = ("blocks.", "out_norm.")
    shapes = {k: tuple(t.shape) for k, t in target.items() if k.startswith(trunk + ("head.",))}
    shapes.update(mean=(1, 1, 32, 12), std=(1, 1, 32, 12))
    for side in ("left", "right"):
        shapes.update({side + ".conv.weight": (32, 12, 5), side + ".conv.bias": (32,),
                       side + ".proj.weight": (256, 512), side + ".proj.bias": (256,)})
    if (any(type(k) is not str for k in (*state, *hashes))
            or state.keys() != shapes.keys() or hashes.keys() != shapes.keys()):
        raise ValueError("expected exactly the original CRT state")
    for k, shape in shapes.items():
        t = state[k]
        if (type(t) is not torch.Tensor or t.device.type != "cpu" or t.layout != torch.strided
                or t.dtype != torch.float32 or tuple(t.shape) != shape
                or type(hashes[k]) is not str or not torch.isfinite(t).all() or _digest(t) != hashes[k]):
            raise ValueError("invalid or unverified CRT tensor")

    # Copy into existing parameters, preserving the target front end and
    # trainability. Check the bytes actually installed, including E's blank.
    prefixes = trunk if arm == "E0" else trunk + ("head.",)
    with torch.no_grad():
        for key, dst in target.items():
            if key.startswith(prefixes):
                dst.copy_(state[key])
                if _digest(dst) != hashes[key]:
                    raise ValueError("transferred tensor mismatch")


def init_target(arm, seed, attempt=0, *, f3, source=None, pins=None):
    """Build a fresh five-session H2 Net for one normal or deranged slot."""
    if (type(arm) is not str or arm not in ("R", "E0", "E")
            or type(seed) is not int or seed not in range(60, 65)
            or type(attempt) is not int or attempt not in range(3)):
        raise ValueError("invalid target slot")
    if arm == "R" and (source is not None or pins is not None):
        raise ValueError("scratch takes no source")

    import torch

    if (torch.version.cuda or torch.version.hip or torch.get_default_device().type != "cpu"
            or torch.get_default_dtype() != torch.float32 or torch.is_inference_mode_enabled()):
        raise ValueError("expected CPU float32 parameter initialization")
    cfg = dict(model=dict(n_h2=192, adapter_dropout=0.1), stability=dict(blank_bias=9.6), sources={})
    env = SimpleNamespace(cfg=cfg, trunk=f3.e1.TrunkCfg(), device="cpu")
    # R builds every layer in the frozen order, including the fresh head.
    # Isolate the initializer's manual_seed from the caller's CPU generator.
    with torch.random.fork_rng(devices=[]):
        model = f3.init_target(env, "R", seed + 1000 * attempt, 5)
    if arm != "R":
        _transfer(model, arm, source, pins, torch)
    return model
