"""Private P14-27 replay in memory. Only the aggregate comparison leaves this route.

The custodian authenticates immutable selection, checkpoint files and tensor
bindings, session order, word assets, roles and batch joins independently.
Supply the ordered val_select trials and only opaque val_eval roster metadata
up front. Each batch provider must read exclusively its own partition on
request, with no prefetch between arms. The caller must verify producer
provenance and isolation. Direct alias checks cannot establish what wrappers
or arbitrary callbacks read. The centered arm is offline (+80 ms).
No admission, training, storage or execution authorization here.
"""
from types import BuiltinMethodType, MethodType

import numpy as np

from . import calibration, checkpoint, paired, scoring, selection
from .comparison import require


def _batches(provider, arm):
    # Even opening the provider waits until the consumer starts iterating.
    yield from provider(arm)


def evaluate(*, evidence, selection_sha256, sessions, trials, roster, bindings,
             checkpoint_for, make_words, val_select, val_eval):
    """Return selection.compare aggregates or fail without a partial report.

    bindings maps smoothing names to independently retained checkpoint.binding
    digests. checkpoint_for(name) returns the corresponding in-memory dict.
    make_words() builds a fresh scoring.Words with the same frozen assets.
    val_select(name) and val_eval(name) yield calibration.py batches in order.
    """
    try:
        winners = selection.select(evidence, expected_sha256=selection_sha256)
        v = evidence.validation
        require(type(trials) is tuple and all(type(t) is paired.Trial for t in trials)
                and tuple(t.unit for t in trials) == v.units
                and selection._digest(trials) == v.references_sha256
                and sum(t.phones for t in trials) == v.phones)
        order = tuple(v.units[i] for i in np.random.default_rng(0).permutation(722))
        split = order[:180], order[180:451], order[451:]
        paired._roster(roster, split)
        require(type(bindings) is dict and bindings.keys() == {"causal", "centered"}
                and all(map(paired._is_digest, bindings.values())) and len(set(bindings.values())) == 2)
        pins = bindings.copy()
        require(callable(val_select) and callable(val_eval) and val_select is not val_eval)
        if type(val_select) is type(val_eval) is MethodType:
            require(val_select.__self__ is not val_eval.__self__ or val_select.__func__ is not val_eval.__func__)
        elif type(val_select) is type(val_eval) is BuiltinMethodType:
            # Built-ins lack __func__. Compare their names only on the same receiver.
            require(val_select.__self__ is not val_eval.__self__ or val_select.__name__ != val_eval.__name__)
        decoders = []
        for point in winners:
            name = point.smoothing
            decoder = checkpoint.load(checkpoint_for(name), smoothing=name, sessions=sessions,
                                      evidence=evidence, selection_sha256=selection_sha256,
                                      checkpoint_sha256=point.checkpoint_sha256, expected_sha256=pins[name])
            require(type(decoder) is checkpoint.Decoder and decoder.winner == point)
            decoders.append(decoder)

        routes = make_words(), make_words()
        require(all(type(w) is scoring.Words for w in routes) and routes[0] is not routes[1])
        readers = []
        for point, decoder, words in zip(winners, decoders, routes, strict=True):
            readers.append(calibration.calibrate(
                decoder, checkpoint_sha256=point.checkpoint_sha256, validation=v, trials=trials,
                batches=_batches(val_select, point.smoothing), words=words, roster=roster))
        require(all(map(callable, readers)) and readers[0] is not readers[1])

        causal = readers[0](_batches(val_eval, "causal"))
        # _score checks historical counts, costs and controls. Check the
        # selection metadata here too, before opening centered val_eval.
        require(type(causal) is paired.Arm and causal.split == split
                and causal.checkpoint_sha256 == causal.calibrated_checkpoint_sha256 == winners[0].checkpoint_sha256)
        paired._score(causal, "causal", roster)
        centered = readers[1](_batches(val_eval, "centered"))
        return selection.compare(causal, centered, evidence=evidence, expected_sha256=selection_sha256,
                                 roster=roster)
    except Exception:
        pass
    raise ValueError("smoothing replay refused")
