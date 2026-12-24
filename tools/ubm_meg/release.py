"""Private, in-memory P19-10 releases. No dataset scans, feature I/O or authorization.

An independent publisher pins inventory_digest and each Role.receipt outside this
module. A loader reconstructs Inventory with the trusted inventory pin and opens
only the requested role with its independently supplied receipt. Keep scoring
receipts and payloads out of the fitting process. Only text-free study metadata
spans roles. Feature digests identify immutable inputs, not mutable filenames.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re

from fidetype.streams.vocab import VOCAB

from . import study
from .study import check


def _digest(value):
    data = json.dumps(value, default=asdict, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode()).hexdigest()


def inventory_digest(index, blocks):
    """Bind the entire ordered, label-free SDK index and Block tuple, including unused roles."""
    return _digest(["ubm-inventory-v1", index, blocks])


@dataclass(frozen=True, repr=False)
class FeatureRef:
    scope: str
    ordinal: int
    trial_idx: int
    sha256: str

    def verify(self, payload):
        """Optional in-memory check of the referenced bytes before use."""
        check(sha256(payload).hexdigest() == self.sha256)


@dataclass(frozen=True, repr=False)
class _Segment:
    """Snapshot the SDK Segment fields without retaining the caller's mutable row."""
    subject: str
    participant: str
    session: str
    block: str
    npz: str
    trial_idx: int
    split: str
    start: int
    end: int
    target_text: str
    typed_text: str
    first_key: int
    last_key: int
    n_samples: int
    key_abs: tuple
    key_labels: tuple


@dataclass(frozen=True, repr=False)
class Receipt:
    """Both pins travel independently of the supplied SDK rows and feature references."""
    manifest: str
    sdk: str


@dataclass(frozen=True, repr=False)
class Released:
    items: tuple
    segments: tuple
    features: tuple


@dataclass(frozen=True, repr=False)
class Role:
    scope: str
    items: tuple[study.Item, ...]

    def _manifest(self, features):
        # References are manifest-ordered. Only SDK rows may arrive permuted.
        check(type(self.items) is tuple and len(features) == len(self.items))
        blocks, selected = {}, []
        refs = tuple(features)
        for item, ref in zip(self.items, refs, strict=True):
            check(type(ref) is FeatureRef and ref.scope == self.scope)
            check(type(ref.ordinal) is type(ref.trial_idx) is int)
            check((ref.ordinal, ref.trial_idx) == (item.ordinal, item.trial.trial_idx))
            check(type(ref.sha256) is str and re.fullmatch("[0-9a-f]{64}", ref.sha256))
            # study.folds shares one Block across many trials. Bind its full
            # metadata once, but also bind each actual selection in role order.
            block = blocks.setdefault(item.ordinal, item.block)
            check(block is item.block or block == item.block)
            selected.append((item.ordinal, item.person, item.trial))
        return _digest(["ubm-manifest-v2", self.scope, blocks, selected, refs]), refs

    def _segments(self, segments):
        check(len(segments) == len(self.items))
        segments = tuple(segments)
        order = study.bind_role(self.items, segments) if self.items else ()
        # bind_role verifies the full role before any label or text is read.
        rows = []
        for i in order:
            s = segments[i]
            row = _Segment(s.subject, s.participant, s.session, s.block, s.npz, s.trial_idx,
                           s.split, s.start, s.end, s.target_text, s.typed_text, s.first_key,
                           s.last_key, s.n_samples, tuple(s.key_abs), tuple(s.key_labels))
            check(len(row.key_labels) == len(row.key_abs) > 0)
            check(all(type(k) is int and 0 <= k < len(VOCAB) - 1 for k in row.key_labels))
            check(all(type(t) is str and t.strip() for t in (row.target_text, row.typed_text)))
            rows.append(row)
        return tuple(rows)

    def receipt(self, segments, features):
        """Publisher only. Pin both digests separately from the role payload."""
        manifest, _ = self._manifest(features)
        return Receipt(manifest, _digest([manifest, self._segments(segments)]))

    def open(self, segments, features, *, expected: Receipt):
        """Loader only. Reject a foreign manifest before reading any SDK payload."""
        check(type(expected) is Receipt)
        manifest, refs = self._manifest(features)
        check(manifest == expected.manifest)
        rows = self._segments(segments)
        check(_digest([manifest, rows]) == expected.sdk)
        return Released(self.items, rows, refs)


class Inventory:
    def __init__(self, index, blocks, *, expected):
        check(type(expected) is str and inventory_digest(index, blocks) == expected)
        self._pin = expected
        self._u1, folds = study.folds(index, blocks)
        self._u2 = {f.test[0].person: f for f in folds}

    def _role(self, role, arm, target, k):
        check(arm in ("raw", "raw_timing", "ubm", "ubm_timing"))
        check(target is None or target in self._u2)
        fold = self._u1 if target is None else self._u2[target]
        if role == "target_train":
            items = fold.calibration(k)
        else:
            if role == "test" and target is not None:
                check(type(k) is int and k in study.BUDGETS)
            else:
                check(k is None)
            items = getattr(fold, role)
        scope = _digest(["ubm-role-v1", self._pin, role, arm, target, k])
        return Role(scope, items)

    def fit(self, role, arm, *, target=None, k=None):
        """U1 or U2 source train/val, or just the target_train prefix for U2 adaptation."""
        check(role in ("train", "val", "target_train"))
        return self._role(role, arm, target, k)

    def scoring(self, arm, *, target=None, k=None):
        """Separate scoring stage only. U2 test receipts also bind the adaptation budget."""
        return self._role("test", arm, target, k)
