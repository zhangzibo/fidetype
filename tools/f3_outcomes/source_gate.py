"""P15-67 section 3. In-memory completion of a generated source fit only.

The caller authenticates the immutable latest SourceFit snapshot, code, factory,
data, admission and clock accounting. Pass only the source counts and config
digest from stage_zero.report, with independent admission_sha256 equal to
digest([source, config_sha256]). No H2 evidence enters this check.

complete returns (aggregate receipt, release). Only after independent review
and commitment pass the committed receipt digest to release. On 'save', call
snapshot, pin = release.snapshot(). Atomically publish the full checkpoint,
independently verify and retain its latest pin, then call
receipt = release.saved(expected_sha256=verified_pin, published=True).
The source pin covers the clock too. Review and commit the new receipt
before retrying release and use its source_sha256 for all transfer slots.
Never acknowledge a failed write or trust a candidate's self-reported pin.

The initializer belongs inside the caller's clock-gated target slot. Keep
the returned clock across slots. The caller owns durable clock evidence,
uncheckpointed active time, schedule, storage, pins and execution approval.
"""

from statistics import fmean

from . import session_target, source_fit, stage_zero
from .source_admission import digest
from .target_step import _slot


def complete(snapshot, *, expected_sha256, source, config_sha256, admission_sha256,
             new_model, lr_at, now_ns):
    fixed = dict(users=108, excluded_users=8, train_users=100, train_sessions=1036)
    if (type(source) is not dict or source.keys() != fixed.keys() | {"train_frames", "train_keys"}
            or any(type(k) is not str or type(v) is not int or v < 0 for k, v in source.items())
            or any(source[k] != v for k, v in fixed.items())
            or not 1036 * 413 <= source["train_frames"] <= 2**53
            or type(config_sha256) is not str or config_sha256 != stage_zero._CONFIG
            or type(admission_sha256) is not str or digest([source, config_sha256]) != admission_sha256):
        raise ValueError("unverified source admission")
    if (type(snapshot) is not dict or type(snapshot.get("losses")) is not list
            or len(snapshot["losses"]) != 30_000):
        raise ValueError("incomplete source schedule")

    # restore binds the completed count to history, Adam counters and rate,
    # and checks installed tensor bytes against the authenticated checkpoint.
    fit = source_fit.restore(snapshot, expected_sha256=expected_sha256, new_model=new_model,
                             sampler=None, lr_at=lr_at, now_ns=now_ns)
    receipt = dict(generated_only=True, source=source.copy(), steps=30_000,
                   final_train_loss=fmean(fit.losses[-100:]), config_sha256=config_sha256,
                   source_sha256=expected_sha256)
    return receipt, _Pending(fit, receipt)


class _Pending:
    def __init__(self, fit, receipt):
        self._fit = fit
        self._receipt = receipt
        self._receipt_pin = digest(receipt)
        self._save = None
        self._crt = fit.model.crt.state_dict()
        self._pins = {k: session_target._digest(t) for k, t in self._crt.items()}

    def _check(self):
        if self._fit is None or digest(self._receipt) != self._receipt_pin:
            raise ValueError("closed gate or changed receipt")

    def snapshot(self):
        """Take a detached source snapshot. Only the latest can be acknowledged."""
        self._check()
        # If capture fails, discard this gate and restore from trusted evidence.
        fit, self._fit = self._fit, None
        snapshot, pin = fit.snapshot()
        self._fit = fit
        self._save = (snapshot["clock"].copy(), pin)
        return snapshot, pin

    def saved(self, *, expected_sha256, published):
        """Acknowledge durable publication, without authorizing target work."""
        self._check()
        if (published is not True or self._save is None or type(expected_sha256) is not str
                or expected_sha256 != self._save[1]):
            raise ValueError("unverified source publication")
        self._fit.clock.saved(self._save[0])
        self._save = None
        self._receipt = dict(self._receipt, source=self._receipt["source"].copy(), source_sha256=expected_sha256)
        self._receipt_pin = digest(self._receipt)
        return self._receipt

    def __call__(self, *, expected_receipt_sha256, committed):
        self._check()
        if (committed is not True or type(expected_receipt_sha256) is not str
                or expected_receipt_sha256 != self._receipt_pin):
            raise ValueError("unverified source commitment")
        if self._save is not None:
            raise RuntimeError("save")
        clock = self._fit.clock
        clock.start_target(source_complete=True)
        self._fit = None
        return clock, _initializer(self._crt, self._pins, self._receipt["source_sha256"])


def _initializer(crt, pins, expected_sha256):
    def initialize(pending, source_sha256, *, f3):
        if not _slot(pending):
            raise ValueError("invalid target slot")
        arm = pending["arm"]
        if arm == "R":
            if source_sha256 is not None:
                raise ValueError("scratch takes no source")
            transfer = {}
        else:
            if type(source_sha256) is not str or source_sha256 != expected_sha256:
                raise ValueError("wrong transfer source")
            transfer = dict(source=crt, pins=pins)
        return session_target.init_target(arm, pending["seed"], pending["attempt"], f3=f3, **transfer)

    return initialize
