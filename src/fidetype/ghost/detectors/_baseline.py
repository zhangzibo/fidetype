"""Per-user (per-person) baseline normalisation shared by the ghost-layer detectors.

A detector with ``needs_baseline=True`` z-scores each feature with the mean and SD of
the user's own unlabelled windows. The SD is floored per feature at
max(SD, ``BASELINE_SD_REL`` x population SD, ``BASELINE_SD_ABS``), where the population
SD is the raw-feature SD over the fit rows. The floor keeps a feature that is flat in
one user's baseline from producing a huge z-score later.

Use :func:`normalise_per_person` to prepare pooled multi-person training rows, so
offline runs use the same floored path as the detector online.
"""

from __future__ import annotations

import numbers

import numpy as np

BASELINE_SD_REL = 0.1
BASELINE_SD_ABS = 1e-3


def check_min_rows(value: object) -> int:
    """Validate ``min_baseline_rows``: an integer (not bool) of at least 2."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Integral):
        raise ValueError("min_baseline_rows must be an integer")
    if int(value) < 2:
        raise ValueError("min_baseline_rows must be at least 2")
    return int(value)


def check_population_sd(population_sd: np.ndarray | None, width: int) -> np.ndarray | None:
    """Return ``population_sd`` as a float copy, or None. Raise ValueError on a wrong shape or value."""
    if population_sd is None:
        return None
    psd = np.asarray(population_sd, dtype=np.float64)
    if psd.shape != (width,) or not np.all(np.isfinite(psd)) or np.any(psd < 0):
        raise ValueError(f"population_sd must be a finite, non-negative vector of length {width}")
    return psd.copy()


def floored_sd(sd: np.ndarray, population_sd: np.ndarray | None = None) -> np.ndarray:
    """max(sd, BASELINE_SD_REL x population_sd, BASELINE_SD_ABS), per feature."""
    sd = np.asarray(sd, dtype=np.float64)
    floor = np.full_like(sd, BASELINE_SD_ABS)
    if population_sd is not None:
        floor = np.maximum(floor, BASELINE_SD_REL * np.asarray(population_sd, dtype=np.float64))
    return np.maximum(sd, floor)


def apply_baseline(F: np.ndarray, mu: np.ndarray, sd: np.ndarray,
                   population_sd: np.ndarray | None = None) -> np.ndarray:
    """(F - mu) / floored_sd(sd, population_sd)."""
    return (np.asarray(F, dtype=np.float64) - mu) / floored_sd(sd, population_sd)


def normalise_per_person(F: np.ndarray, groups: np.ndarray, population_sd: np.ndarray | None = None,
                         base: np.ndarray | None = None) -> np.ndarray:
    """Z-score the rows of each group (person) with that group's mean and floored SD.

    ``base`` (bool mask) selects the unlabelled rows that set each group's mean and SD
    (default: all rows of the group). If ``population_sd`` is None, the SD over the
    ``base`` rows of all groups is used. Labels are never used.
    """
    F = np.asarray(F, dtype=np.float64)
    groups = np.asarray(groups)
    base = np.ones(len(F), bool) if base is None else np.asarray(base, dtype=bool)
    psd = F[base].std(axis=0) if population_sd is None else np.asarray(population_sd, dtype=np.float64)
    out = np.full_like(F, np.nan)
    for g in np.unique(groups):
        rows = groups == g
        ref = rows & base
        if ref.sum() < 2:
            continue
        out[rows] = apply_baseline(F[rows], F[ref].mean(axis=0), F[ref].std(axis=0), psd)
    return out
