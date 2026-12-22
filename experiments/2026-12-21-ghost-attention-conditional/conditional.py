"""In-memory conditional scalp controls. The caller owns folds, seeds and scoring."""
from dataclasses import dataclass

import numpy as np

from fidetype.ghost.detectors import attention, errp


@dataclass(frozen=True, repr=False)
class _Role:
    x: np.ndarray
    y: np.ndarray
    bins: list[np.ndarray]
    mean: np.ndarray
    r: np.ndarray


@dataclass(frozen=True, repr=False)
class Fold:
    test: np.ndarray
    eye: np.ndarray
    both: np.ndarray
    er: np.ndarray | None
    residual: np.ndarray | None
    dropped: int
    mix: np.ndarray
    _roles: tuple[_Role, ...]


def _checked(q, n):
    if q.shape != (n,) or not np.all((q >= 0) & (q <= 1)):
        raise ValueError("invalid lapse probabilities")
    return q


def _predict(xs, roles):
    train, cal, test = xs
    y, yc = roles[0].y, roles[1].y
    if train.shape[1] in (28, 92):
        model = attention.AttentionDetector.fit(train, y, cal, yc)
        q = model.probabilities(test)
    else:
        # S2 can have other widths. Match the pinned detector's scaling and
        # score checks, without extending its public feature schema.
        center = train.mean(axis=0)
        scale = np.maximum(train.std(axis=0), 1e-6)
        z, zc, zt = ((x - center) / scale for x in xs)
        attention._finite(center, scale, z, zc, zt)
        w, b = errp.logistic_fit(z, y, lam=0.1, balanced=True)
        scores = errp.logistic_score(zc, w, b)
        attention._finite(w, b, errp.logistic_score(z, w, b), scores)
        a, c = errp.platt_fit(scores, yc, lam=0.001)
        attention._calibrate(scores, a, c)
        q = attention._calibrate(errp.logistic_score(zt, w, b), a, c)
    return _checked(q, len(test))


def _prepare_fold(X, y, row_fold, k):
    test, cal = row_fold == k, row_fold == (k + 1) % 7
    rows = [np.flatnonzero(mask) for mask in (~(test | cal), cal, test)]
    fit, calibration, held = rows
    eye = attention.AttentionDetector.fit(X[fit, :28], y[fit], X[calibration, :28], y[calibration])
    scores = [_checked(eye.probabilities(X[idx, :28]), len(idx)) for idx in rows]
    design = np.column_stack((np.ones(len(X)), X[:, :28]))
    beta = np.linalg.lstsq(design[fit], X[fit, 28:], rcond=None)[0]
    attention._finite(beta)
    mix = np.empty((3, 10, 2), dtype=np.int64)
    roles = []
    for j, (idx, q) in enumerate(zip(rows, scores, strict=True)):
        x, labels = X[idx], y[idx]
        bins = np.array_split(np.argsort(q, kind="stable"), 10)
        mix[j] = [(labels[group].sum(), len(group)) for group in bins]
        mean = design[idx] @ beta
        r = x[:, 28:] - mean
        attention._finite(mean, r)
        roles.append(_Role(x, labels, bins, mean, r))

    both = _predict([role.x for role in roles], roles)
    sd, original = roles[0].r.std(axis=0), roles[0].x[:, 28:].std(axis=0)
    attention._finite(sd, original)
    keep = sd >= 1e-6 * original
    er = residual = None
    if keep.any():
        # Keep the full residual block above for CP, even when S2 drops columns.
        blocks = [np.ascontiguousarray(role.r[:, keep]) for role in roles]
        er = _predict([np.column_stack((role.x[:, :28], block))
                       for role, block in zip(roles, blocks, strict=True)], roles)
        residual = _predict(blocks, roles)
    return Fold(held, scores[2], both, er, residual, int((~keep).sum()), mix, tuple(roles))


def prepare(X, y, row_fold):
    """Prepare seven folds in order. Input rows must already be in parent order."""
    if (X.ndim != 2 or X.shape[1] != 92 or X.dtype != np.float64
            or y.shape != (len(X),) or row_fold.shape != y.shape
            or y.dtype.kind not in "iu" or row_fold.dtype.kind not in "iu"
            or any(np.ma.isMaskedArray(a) for a in (X, y, row_fold))
            or not np.isfinite(X).all() or not np.isin(y, [0, 1]).all()
            or not np.array_equal(np.unique(row_fold), np.arange(7))):
        raise ValueError("invalid features, labels or fold assignments")
    # Each test fold is also the calibration fold in another split.
    if any(np.unique(y[row_fold == k]).size != 2 for k in range(7)):
        raise ValueError("missing class in calibration fold")
    return [_prepare_fold(X, y, row_fold, k) for k in range(7)]


def permuted(fold, rng, raw=False):
    """Refit CP or S1 (raw) using the caller's generator in fit/cal/test order."""
    xs = []
    for role in fold._roles:
        source = np.empty(len(role.x), dtype=np.intp)
        for group in role.bins:
            order = np.asarray(rng.permutation(len(group)))
            if (order.shape != group.shape or order.dtype.kind not in "iu"
                    or not np.array_equal(np.sort(order), np.arange(len(group)))):
                raise ValueError("invalid within-bin permutation")
            source[group] = group[order]
        x = role.x.copy()
        if raw:
            x[:, 28:] = role.x[source, 28:]
        else:
            np.add(role.mean, role.r[source], out=x[:, 28:])
        xs.append(x)
    return _predict(xs, fold._roles)
