"""P14-27 CPU builders and selected best.pt bridge. No checkpoint deserialization.

The custodian verifies code, training, original file SHA256, extracted tensors,
ordered sessions and selection evidence independently. Keep inputs immutable. Retain binding() at
that trusted boundary, never issue an expected pin from the proposed load.
Use the same decoder for val_select calibration and val_eval inference. The
caller binds inputs to those roles, checks session indices against the roster
and carries checkpoint_sha256 into both paired.Arm checkpoint fields. Never
export the centered arm to the causal SDK. No execution approval here.
"""
from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256

from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model

from . import selection
from .comparison import centered_model, require
from .paired import _is_digest

_CFG = LookaheadGRUConfig(n_sessions=45)
# Canonical M4-13 config.json train section, including notes and fast_gru=false.
_TRAIN = "e4685a4dfe850a3bcbc513d5002d32fe7d23b4a2b077dad0d94cbf7dcefe5414"


def _model(smoothing):
    import torch

    require(type(smoothing) is str and smoothing in ("causal", "centered"))
    require(torch.get_default_device().type == "cpu" and torch.get_default_dtype() == torch.float32)
    if smoothing == "centered":
        return centered_model(_CFG)  # already enforces L=0
    model = build_torch_model(_CFG)
    forward = model.forward

    def dedicated(x, sess, la_bins, lengths):
        require(type(la_bins) is int and la_bins == 0)
        return forward(x, sess, la_bins, lengths)

    model.forward = dedicated
    return model


def build(smoothing, *, patch_model):
    """Trainer side only. Inject the verified M4-13 patch with original TC.

    As in train.py, seed the CPU generator and leave it after initialization.
    The patch checks fast GRU parity but the frozen recipe uses native GRUs.
    """
    import torch

    torch.random.default_generator.manual_seed(0)
    with torch.autocast("cpu", enabled=False):
        model = _model(smoothing)
        original = model.__dict__.get("features")
        diff = patch_model(model)
    require(type(diff) is float and 0 <= diff < 1e-4)
    require(model.__dict__.get("features") is not original and model.training)
    require(all("forward" not in g.__dict__ for g in model.grus))
    require(all(torch.isfinite(t).all() for t in model.state_dict().values()))
    # The patched forward can run under a different caller precision context.
    model.forward = torch.autocast("cpu", enabled=False)(model.forward)
    return model


def binding(checkpoint, *, winner, selection_sha256):
    """Bind selection (including file hash and arm), metadata and named CPU f32 bytes."""
    import torch

    state = checkpoint["model"]
    require(type(state) in (dict, OrderedDict) and all(type(k) is str for k in state))
    tensors = {}
    for key, t in state.items():
        require(type(t) is torch.Tensor and t.device.type == "cpu" and t.dtype == torch.float32
                and t.layout == torch.strided and t.is_contiguous() and not t.requires_grad
                and not t.is_neg() and torch.isfinite(t).all())
        tensors[key] = (tuple(t.shape), sha256(t.numpy()).hexdigest())
    meta = {k: v for k, v in checkpoint.items() if k != "model"}
    return selection._digest(["P14-27-best-v1", selection_sha256, winner, meta, tensors])


@dataclass(frozen=True, repr=False)
class Decoder:
    winner: selection.Point
    _model: object

    @property
    def future_ms(self):
        return 80 if self.winner.smoothing == "centered" else 0

    def log_probs(self, x, sess, lengths):
        """One decode.py batch. Return private unpadded float32 arrays in input order."""
        import torch

        cfg = self._model.cfg
        require(all(type(t) is torch.Tensor and t.layout == torch.strided and t.device.type == "cpu"
                    for t in (x, sess, lengths)))
        require(x.ndim == 3 and x.dtype == torch.float32 and x.size(2) == cfg.n_in and x.size(0) > 0
                and torch.isfinite(x).all() and sess.dtype == lengths.dtype == torch.long
                and sess.shape == lengths.shape == x.shape[:1])
        require(((0 <= sess) & (sess < cfg.n_sessions)).all()
                and ((cfg.patch <= lengths) & (lengths <= x.size(1))).all())
        with torch.no_grad(), torch.autocast("cpu", enabled=False):
            lp = self._model(x, sess, 0, lengths).log_softmax(-1)
            require(lp.dtype == torch.float32 and torch.isfinite(lp).all())
            return tuple(row[:n].numpy().copy() for row, n in zip(lp, self._model.n_frames(lengths), strict=True))


def load(checkpoint, *, smoothing, sessions, evidence, selection_sha256,
         checkpoint_sha256, expected_sha256):
    """Load only the selected arm, with independent file and in-memory pins."""
    import torch

    winners = selection.select(evidence, expected_sha256=selection_sha256)
    require(type(smoothing) is str and smoothing in ("causal", "centered"))
    winner = winners[0 if smoothing == "causal" else 1]
    require(_is_digest(checkpoint_sha256) and checkpoint_sha256 == winner.checkpoint_sha256
            and _is_digest(expected_sha256))
    require(type(sessions) is tuple and len(sessions) == _CFG.n_sessions
            and all(type(s) is str and s for s in sessions) and len(set(sessions)) == len(sessions))
    require(type(checkpoint) is dict and checkpoint.keys() == {
        "model", "sessions", "model_config", "train_config", "which", "step", "epoch", "val_per"})
    require(checkpoint["which"] == "dedicated_0" and checkpoint["epoch"] is None
            and type(checkpoint["step"]) is int and checkpoint["step"] == winner.step
            and checkpoint["sessions"] == list(sessions) and type(checkpoint["val_per"]) is dict
            and checkpoint["val_per"].keys() == {"0"} and type(checkpoint["val_per"]["0"]) is float
            and checkpoint["val_per"]["0"] == winner.per)
    require(type(checkpoint["model_config"]) is dict and type(checkpoint["train_config"]) is dict)
    require(selection._digest(checkpoint["model_config"]) == selection._digest(_CFG.to_dict())
            and selection._digest(checkpoint["train_config"]) == _TRAIN)
    require(binding(checkpoint, winner=winner, selection_sha256=selection_sha256) == expected_sha256)

    # decode.py builds unpatched, unlike train.py. Neither the shared L0
    # label nor arbitrary state keys may choose the smoothing implementation.
    with torch.random.fork_rng(devices=[]), torch.autocast("cpu", enabled=False):
        model = _model(smoothing)
    state = dict(checkpoint["model"])
    expected = model.state_dict()
    kernel = "kern" if smoothing == "causal" else "offline_centered_kernel"
    require(state.keys() == expected.keys() and kernel in expected)
    require(all(t.shape == expected[k].shape for k, t in state.items()))
    require(torch.equal(state[kernel], expected[kernel]))
    model.load_state_dict(state, strict=True)
    # Match decode.py: no_grad around inference, original parameter flags.
    # Disabling requires_grad on the parameters changes CPU GRU rounding.
    return Decoder(winner, model.eval())
