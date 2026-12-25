"""Private CPU session recovery. No admission, base restart, clock or launch path.

Wrap a new Replay in Sessions and advance only through Sessions.day. Save in
a private directory. Keep the returned digest and ledger.anchor() separately
from the file. The caller authenticates the grid, base and input/decoder asset
manifests and supplies a factory for a fresh, identically admitted Replay.
Timing and attempt logs stay with the caller, outside rollback state.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import file_digest, sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import numpy as np
from fidetype.trust.adaptive import ChallengerTest, UpdateRecord
from fidetype.trust.dropin import ControlResult
from fidetype.trust.online_risk import OnlineCommitRiskControl
from fidetype.trust.session_risk import SessionRiskMonitor
from fidetype.trust.update_hooks import GuardUpdateOutcome

if __package__:
    from . import audit, labels, optimizer, replay, stage2 as s
else:
    import audit
    import labels
    import optimizer
    import replay
    import stage2 as s


@dataclass(frozen=True, repr=False)
class Pins:
    name: str
    lr: float
    grid: str
    base: str
    assets: str

    def __post_init__(self):
        s.require(self.lr in s.LR and all(re.fullmatch("[0-9a-f]{64}", x)
                                         for x in (self.grid, self.base, self.assets)), "missing replay pins")


# Only values cross the boundary. Never import classes named by the archive.
_RECORDS = {cls.__name__: cls for cls in (
    replay.Day, labels.Example, UpdateRecord, ChallengerTest, ControlResult,
    GuardUpdateOutcome, SessionRiskMonitor, OnlineCommitRiskControl,
)}


def _pack(x):
    if isinstance(x, np.generic):
        x = x.item()
    if type(x) in _RECORDS.values():
        return {"@": type(x).__name__, "v": _pack(vars(x))}
    if type(x) in (set, frozenset, tuple):
        return {"@": type(x).__name__, "v": _pack(list(x) if type(x) is tuple else sorted(x))}
    if type(x) is list:
        return [_pack(v) for v in x]
    if type(x) is dict:
        s.require("@" not in x and all(type(k) is str for k in x), "invalid record keys")
        return {k: _pack(v) for k, v in x.items()}
    if type(x) is float and not math.isfinite(x):
        return {"@": "float", "v": x.hex()}
    return x


def _unpack(obj):
    if "@" not in obj:
        return obj
    tag, value = obj["@"], obj["v"]
    if tag in _RECORDS:
        return _RECORDS[tag](**value)
    return {"tuple": tuple, "set": set, "frozenset": frozenset, "float": float.fromhex}[tag](value)


def _json(data):
    return json.dumps(_pack(data), sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def _initial(b):
    # Also bind actual fresh inputs, even if a caller supplies stale manifest pins.
    h = sha256(_json((b.start.to_dict(), b.run.labels.cmu)))
    for name, tensor in b.live.model.state_dict().items():
        a = tensor.detach().numpy()
        h.update(_json((name, a.dtype.str, a.shape)))
        h.update(np.ascontiguousarray(a))
    return h.hexdigest()


def _loop_state(loop):
    # The fresh constructor provides the gate policy and bound updater listener.
    return {k: v for k, v in vars(loop).items() if k not in ("ledger", "listeners", "commit_gate")}


def _check_buffers(history, days):
    # Replay selection in stream order. SH shuffles only the fit, never the pool.
    selector = labels.ReplayLabels(history.arm, history.seed, history.cmu)
    pool, held = [], []
    for d, day in enumerate(days, 8):
        selector.day_index = d
        observations = (labels.Observation(
            e["id"], e["n_bins"], e["label"], e["top1"],
            replay.s7._phones(e["truth"], history.cmu) if history.arm == "OR" else None,
        ) for e in day.events)
        rows, validation = selector._select(observations, tuple(e["id"] for e in day.events), 0)
        pool.extend(x for x in rows if labels._fits(x))
        held.extend(validation)
    s.require(_json((history._pool, history._held)) == _json((tuple(pool), tuple(held))),
              "inconsistent replay label buffers")


def _version(version, prefix, arrays):
    if version is None:
        return None
    grads = None
    if not version.broken:
        model = version.model
        s.require(not model.training, "expected completed fit")
        grads = [n for n, p in model.named_parameters() if p.requires_grad]
        for name, tensor in model.state_dict().items():
            s.require(tensor.isfinite().all(), "invalid recovery tensor")
            arrays[prefix + name] = tensor.detach().numpy()
    return version.trained_on, grads


def _load_version(state, prefix, arrays, model, torch):
    if state is None:
        return None
    trained, grads = state
    if grads is None:
        return optimizer.Version(None, trained)
    if prefix == "night.":
        model = deepcopy(model)
    for name, tensor in model.state_dict().items():
        value = torch.from_numpy(arrays[prefix + name])
        s.require(value.shape == tensor.shape and value.dtype == tensor.dtype and torch.isfinite(value).all(),
                  "invalid recovery tensor")
        tensor.copy_(value)
    for name, p in model.named_parameters():
        p.requires_grad_(name in grads)
    return optimizer.Version(model.eval(), trained)


def _publish(directory, arrays):
    # Immutable generations keep the old pin usable even if receipt publication fails.
    tmp = NamedTemporaryFile(dir=directory, delete=False)
    try:
        with tmp as f:
            np.savez(f, **arrays)
            f.flush()
            os.fsync(f.fileno())
            f.seek(0)
            digest = file_digest(f, "sha256").hexdigest()
        os.replace(tmp.name, Path(directory) / digest)
        return digest
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class Sessions:
    def __init__(self, fresh, pins: Pins):
        b = fresh.b
        s.require(type(fresh) is replay.Replay and type(b.run) is optimizer.ReplayOptimizer
                  and type(pins) is Pins and b.name == pins.name and b.run.lr == pins.lr
                  and fresh.ready and b.day == b.run.labels.day_index == 8 and b.run.phase == "A"
                  and b.run.live is b.live and b.run.night is b.run.challenger is b.run.labels._pending is None
                  and not b.run.labels._pool and not b.run.labels._held and b.loop.ledger.path is None
                  and not b.loop.updates and len(b.loop.ledger.entries) == 1, "expected pinned fresh replay")
        self.replay, self.pins, self.days = fresh, pins, ()
        self._completed = ()
        self._initial = _initial(b)

    def day(self, row, checks, predict):
        day = self.replay.day(row, checks, predict)
        # Day is frozen but its private event dictionaries are mutable.
        self._completed += (sha256(_json(day)).hexdigest(),)
        self.days += (day,)
        return day

    def _boundary(self, anchor):
        r, d = self.replay, 8 + len(self.days)
        b, run, loop = r.b, r.b.run, r.b.loop
        s.require(8 < d <= 24 and r.ready and d == b.day == run.labels.day_index
                  and run.phase == ("done" if d == 24 else "A") and run.labels._pending is None
                  and b.live is run.live and not run.live.broken and run.challenger is None
                  and (run.night is None) == (b.arm == "F")
                  and self.days[-1].nightly_broken is (None if run.night is None else run.night.broken)
                  and b.name == self.pins.name == f"{run.labels.arm}-U{b.uid}-s{run.labels.seed}"
                  and (b.arm, b.seed, run.lr) == (run.labels.arm, run.labels.seed, self.pins.lr)
                  and b.up._pending is loop.open_update is None and not loop.aci.pending and not r.shadow.pending
                  and loop.session == f"S{d-1:02d}" and loop.champion_trained_on == run.live.trained_on
                  and self._completed == tuple(sha256(_json(day)).hexdigest() for day in self.days)
                  and loop.updates == [u for day in self.days for u in day.selection["proposals"]]
                  and len(audit._entries(loop.ledger, anchor)) == 2 * len(loop.updates)
                  and loop.ledger.chain_head(loop.ledger_chain) == loop.config_id, "incomplete session")
        _check_buffers(run.labels, self.days)

    def save(self, directory):
        b = self.replay.b
        run, up = b.run, b.up
        self._boundary(b.loop.ledger.anchor())
        arrays = {"torch_rng": run.kw["torch"].get_rng_state().numpy()}
        state = dict(schema=1, pins=vars(self.pins), initial=self._initial, days=self.days, completed=self._completed,
                     live=_version(run.live, "live.", arrays), night=_version(run.night, "night.", arrays),
                     pool=run.labels._pool, held=run.labels._held, entries=b.loop.ledger.entries,
                     loop=_loop_state(b.loop), shadow=self.replay.shadow, rng=up.rng.bit_generator.state,
                     outcomes=up.outcomes, guard=up.guard.to_dict(), log=up.guard.audit_log, seq=up.guard._seq,
                     calls=b.start._user_decode.n_calls)
        arrays["state"] = np.frombuffer(_json(state), dtype=np.uint8)
        return _publish(directory, arrays)


def restore(directory, *, digest, anchor, pins: Pins, fresh):
    """Authenticate one immutable generation. fresh() binds new callbacks, tap and start guard."""
    s.require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest)
              and type(pins) is Pins and type(anchor) is dict, "missing recovery pins")
    raw = (Path(directory) / digest).read_bytes()
    s.require(sha256(raw).hexdigest() == digest, "checkpoint mismatch")
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        state = json.loads(arrays["state"].tobytes(), object_hook=_unpack)
        s.require(state["schema"] == 1 and state["pins"] == vars(pins), "replay identity mismatch")
        audit._entries(state["entries"], anchor)
        result = Sessions(fresh(), pins)
        s.require(result._initial == state["initial"], "fresh inputs changed")
        r = result.replay
        b, run, up = r.b, r.b.run, r.b.up
        torch = run.kw["torch"]
        base = run.live.model
        run.night = _load_version(state["night"], "night.", arrays, base, torch)
        run.live = b.live = _load_version(state["live"], "live.", arrays, base, torch)
        cpu_rng = torch.from_numpy(arrays["torch_rng"])

    result.days, result._completed = state["days"], state["completed"]
    b.day = run.labels.day_index = 8 + len(result.days)
    run.phase = "done" if b.day == 24 else "A"
    run.labels._pool, run.labels._held = state["pool"], state["held"]
    ledger = b.loop.ledger
    ledger.entries = state["entries"]
    ledger.ledger_id = anchor["ledger_id"]
    for entry in ledger.entries:
        ledger._index(entry)
    s.require(state["loop"].keys() == _loop_state(b.loop).keys(), "loop schema mismatch")
    vars(b.loop).update(state["loop"])
    r.shadow = state["shadow"]
    up.rng.bit_generator.state = state["rng"]
    up.outcomes, up.draws = state["outcomes"], result.days[-1].selection["control_draws"]
    # Every proposal starts from S7. Only the SDK threshold raise can alter it.
    guard = state["guard"]
    if guard != up.guard.to_dict():
        up.guard = up._raised(b.start, float(guard["config"]["policy"]["commit_p"]))
    s.require(up.guard.to_dict() == guard, "live guard mismatch")
    up.guard.audit_log, up.guard._seq = state["log"], state["seq"]
    b.start._user_decode.n_calls = state["calls"]
    result._boundary(anchor)
    torch.set_rng_state(cpu_rng)
    return result
