"""Private draft U1/U2 pairing. No training, storage or test release.

Call capture once per released role with selected.scores arguments. Discard
models after each call. An independent observer must verify those calls and
retain release._digest(["ubm-paired-v1", {b.scope: receipt(b) for b in batches}])
as one study pin. Pass that trusted pin separately to summarize. Never mint
it from candidate rows. Only the summary is public. Inputs must be immutable.
Hashes cannot establish custody, independent fits, fresh starts or approval.
"""
from dataclasses import dataclass
from itertools import product
from math import isfinite
import re

from . import release, score, selected, study
from .study import check


@dataclass(frozen=True, slots=True, repr=False)
class Batch:
    scope: str
    evidence: selected.Evidence
    features: release.Receipt
    logits: release.Receipt
    origins: tuple[tuple[str, str], ...]
    rows: tuple[score.Score, ...]


def capture(inventory, arm, *, evidence, inputs, expected_logits, target=None, k=None, **kwargs):
    """Keep only private digests, selection evidence and scored rows for one role."""
    rows = selected.scores(inventory, arm, evidence=evidence, inputs=inputs, target=target, k=k,
                           expected_logits=expected_logits, **kwargs)
    role = inventory.scoring(arm, target=target, k=k)
    # Role receipts include scope. Also compare the underlying ordered SDK
    # rows across arms and the unaugmented feature bytes within each arm.
    data = role.open(inputs.segments, inputs.features, expected=inputs.expected)
    origins = tuple((release._digest(s), ref.sha256)
                    for s, ref in zip(data.segments, data.features, strict=True))
    return Batch(role.scope, evidence, inputs.expected, expected_logits, origins, rows)


def receipt(batch):
    """Publisher's compact binding. Scope and position identify full inventory items."""
    rows = [(r.item.ordinal, r.item.trial.trial_idx, r.target, r.k, r.arm, r.head, r.mode, r.cer)
            for r in batch.rows]
    return release._digest(["ubm-scored-v1", batch.scope, batch.evidence, batch.features,
                            batch.logits, batch.origins, rows])


def _sha(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value)


def _source(inventory, arm, target, k, e):
    # selected.scores checked the actual decoder, plateau and updates at capture.
    check(type(e) is selected.Evidence and type(e.typed_cer) is tuple
          and type(e.best_epoch) is int and 0 <= e.best_epoch < len(e.typed_cer)
          and all(type(x) is float and isfinite(x) and x >= 0 for x in e.typed_cer)
          and _sha(e.best_sha256)
          and e.train_scope == inventory.fit("train", arm, target=target).scope
          and e.val_scope == inventory.fit("val", arm, target=target).scope)
    if target is None:
        check(e.prefix_scope is e.adapt_epochs is e.adapt_steps is e.adapted_sha256 is None)
    else:
        check(e.prefix_scope == inventory.fit("target_train", arm, target=target, k=k).scope
              and type(e.adapt_epochs) is type(e.adapt_steps) is int and _sha(e.adapted_sha256)
              and e.adapt_epochs == (10 if k else 0) and e.adapt_steps == 10 * ((k + 15) // 16))
    return release._digest([e.train_scope, e.val_scope, e.typed_cer, e.best_epoch, e.best_sha256])


def summarize(inventory, batches, *, expected_sha256):
    """Check one independently pinned complete set, then apply the protocol unchanged."""
    check(type(inventory) is release.Inventory and _sha(expected_sha256))
    # Reuse the exact folds behind Inventory.scoring, never a second supplied roster.
    u1, u2 = inventory._u1, inventory._u2
    pending = {}
    for target in (None, *u2):
        for arm, k in product(score.ARMS, (None,) if target is None else study.BUDGETS):
            role = inventory.scoring(arm, target=target, k=k)
            pending[role.scope] = (arm, target, k, role.items)

    pins, sources, segments, features = {}, {}, {}, {}
    rows = []
    for b in batches:
        check(type(b) is Batch and type(b.scope) is str and b.scope in pending)
        arm, target, k, items = pending.pop(b.scope)
        source = _source(inventory, arm, target, k, b.evidence)
        check(sources.setdefault((arm, target), source) == source)
        check(type(b.features) is type(b.logits) is release.Receipt
              and all(_sha(p.manifest) and _sha(p.sdk) for p in (b.features, b.logits))
              and b.features.manifest != b.logits.manifest
              and type(b.rows) is type(b.origins) is tuple and len(b.origins) == len(items))
        for item, origin in zip(items, b.origins, strict=True):
            check(type(origin) is tuple and len(origin) == 2 and all(map(_sha, origin)))
            segment, feature = origin
            key = item.ordinal, item.trial.trial_idx
            check(segments.setdefault(key, segment) == segment
                  and features.setdefault((arm, key), feature) == feature)
        order = product(items, score.HEADS, score.MODES)
        for r, (item, head, mode) in zip(b.rows, order, strict=True):
            check(type(r) is score.Score and r.item == item and type(r.k) is type(k)
                  and (r.arm, r.target, r.k, r.head, r.mode) == (arm, target, k, head, mode)
                  and type(r.cer) is float and isfinite(r.cer) and r.cer >= 0)
        pins[b.scope] = receipt(b)
        rows.extend(b.rows)
    check(not pending and release._digest(["ubm-paired-v1", pins]) == expected_sha256)
    return score.summarize(u1, tuple(u2.values()), rows)
