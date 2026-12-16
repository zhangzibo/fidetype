"""Injected preflight only. No data discovery, study entry point or publication path."""

from collections.abc import Callable
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite
from time import monotonic
from uuid import uuid4
from weakref import WeakValueDictionary

from fidetype.adapters import lsl
from fidetype.trust.frozen import FrozenTrustConfig

from parity import Fault, Reception, compare, require


@dataclass(frozen=True)
class Admission:
    """Pins supplied independently of the candidate inputs by the authorizing caller."""

    manifest_sha256: str
    config_id: str
    decoder_id: str
    authorized: bool
    cache_disabled: bool


@dataclass(frozen=True)
class Decoder:
    decoder_id: str
    decode: Callable
    cache_disabled: Callable[[], bool]


def manifest_digest(keys):
    return sha256(json.dumps(list(keys), separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class _Pair(lsl.LSLEventSource):
    """Own both inlets and the producer until parity.receive finishes or fails."""

    def __init__(self, frames, markers):
        super().__init__(frames, markers, mapping=lsl.LSLMapping(clock="sender"), clock=monotonic)

    def close(self):
        # No reconnectors. ExitStack also attempts the second close if the first raises.
        self.stack.close()


def _close(handle_close):
    try:
        handle_close()
    except Exception:
        raise Fault("cleanup") from None


def paired(events, network):
    """Synchronous finite producer. Inject the repository LSL interface at the call site."""
    # Stay inside the constructors so even a partial acquisition is visible to ExitStack.
    class Outlet(network.NTSOutlet):
        def __init__(self, *args, **kwargs):
            # The repository close method clears both references and this list.
            self.outlets = []
            opened.callback(_close, self.close)
            super().__init__(*args, **kwargs)

    class Inlet(network.PylslInlet):
        def __init__(self, *args, **kwargs):
            try:
                super().__init__(*args, **kwargs)
                if not hasattr(self, "_inlet"):
                    opened.callback(_close, self.close)
                    raise Fault("binding")
            finally:
                # The SDK assigns _inlet before info/open and suppresses close_stream
                # errors in its public close(). Register the native operation exactly once.
                if hasattr(self, "_inlet"):
                    opened.callback(_close, self._inlet.close_stream)

    source_id = "frame-parity-" + uuid4().hex
    with ExitStack() as opened:
        out = Outlet(events[0], name=source_id, source_id=source_id,
                     frames=True, events=True, channel_format="double64", heartbeat=False)
        inlets = []
        for sid in (out.frames_source_id, out.events_source_id):
            resolved = network.resolve(source_id=sid, timeout=3.0)
            inlet = Inlet(resolved, open_timeout=3.0)
            require(inlet.info().source_id == sid, "binding")
            inlets.append(inlet)
        require(out.wait_for_consumers(3.0) is True, "consumers")
        src = _Pair(*inlets)
        # All sends finish before the first poll. Keep the outlet alive for pending delivery.
        for event in events[1:]:
            out.push(event)
        count = len(events) - 2
        require(out.frames == count and out.events == 1 and out.heartbeats == 0, "send_count")

        def exhausted():
            # Require exact producer/receiver counts AND an empty tail on each inlet.
            if src.stats.frames != count or src.stats.markers != 1 or src.stats.heartbeats:
                return False
            for inlet in inlets:
                samples, times = inlet.pull_chunk(timeout=0.0, max_samples=1)
                if len(samples) or len(times):
                    return False
            return True

        rx = Reception(src, polls=32 + count // src.mapping.max_chunk, timeout=0.01, exhausted=exhausted)
        src.stack = opened.pop_all()
        return rx


def _reference_row(row):
    # Original batch_decisions JSON schema. Reject bool-as-number and nonfinite values.
    for field in ("guard_risk", "p_top1"):
        require(type(row[field]) in (int, float) and isfinite(row[field]), "reference")
    require(type(row["action"]) is str and type(row["top"]) is str, "reference")
    require(type(row["shown"]) is list and all(type(x) is str for x in row["shown"]), "reference")
    require(type(row["set"]) is list and all(type(i) is int and i >= 0 for i in row["set"]), "reference")
    return (row["action"], tuple(row["shown"]), row["p_top1"], row["guard_risk"],
            tuple(row["set"]), row["top"])


def _references(keys, keyed_reference):
    rows = {}
    for key, row in keyed_reference:
        require(type(key) is tuple and len(key) == 2 and type(key[0]) is str
                and type(key[1]) is int and key not in rows, "reference")
        rows[key] = _reference_row(row)
    require(rows.keys() == set(keys), "reference")

    def check(key, batch):
        decision, inputs, risk = batch
        return rows[key] == (decision.action.value, tuple(decision.shown_candidates), inputs.p_top1,
                             risk, tuple(inputs.set_indices), inputs.texts[0] if inputs.texts else "")
    return check


def _fresh_factory(factory, admission):
    # Remember live instances without retaining an entire study's decoders.
    seen = WeakValueDictionary()

    def fresh():
        binding = factory()
        decode = binding.decode
        owner = getattr(decode, "__self__", decode)
        require(type(binding) is Decoder and type(binding.decoder_id) is str
                and binding.decoder_id == admission.decoder_id and callable(decode)
                and id(owner) not in seen, "decoder_provenance")
        seen[id(owner)] = owner
        used = False

        def once(stream):
            nonlocal used
            require(not used and binding.cache_disabled() is True, "decoder_provenance")
            used = True
            result = decode(stream)
            require(binding.cache_disabled() is True, "decoder_provenance")
            return result
        return once
    return fresh


def preflight(*, admission, manifest, batch_streams, event_files, config, decoder_factory,
              keyed_reference, network):
    """Return aggregate engineering checks only. There is no measured mode or size override."""
    scope = {"scope": "preflight", "measured": False}
    stage = "admission"
    try:
        require(type(admission) is Admission and admission.authorized is True
                and admission.cache_disabled is True and type(admission.decoder_id) is str
                and admission.decoder_id.strip() and type(admission.config_id) is str
                and type(config) is FrozenTrustConfig and type(admission.manifest_sha256) is str, stage)
        # FrozenTrustConfig contains mutable dictionaries. Isolate them before any
        # supplied iterator, factory or probe can run, then pin the object actually used.
        snapshot = deepcopy(config)
        pinned_id = admission.config_id
        require(snapshot.config_id == pinned_id, stage)
        keys = list(manifest)
        require(keys and len(set(keys)) == len(keys) and manifest_digest(keys) == admission.manifest_sha256,
                stage)
        stage = "reference"
        check = _references(keys, keyed_reference)
        stage = "preflight"
        result = compare(keys, batch_streams, event_files, snapshot,
                         _fresh_factory(decoder_factory, admission), lambda ev: paired(ev, network),
                         check_batch=check)
        require(snapshot.config_id == pinned_id, stage)
        return {**result, **scope}
    except Exception:
        return {**scope, "pass": False, "faults": {stage: 1}}
