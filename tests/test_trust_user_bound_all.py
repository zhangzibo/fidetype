"""Simultaneous per-user bounds and their refit checks."""

from __future__ import annotations

import pytest
from trust_user_data import _cal, check_full_recipe_matches_final_per_user_guard


def test_per_user_bound_needs_enough_items():
    with pytest.raises(ValueError, match="LTT items per user"):
        _cal("signal", m=100, user_bound="all")  # about 37 LTT items per user; 'all' needs 72


def test_full_recipe_matches_final_per_user_guard_all():
    check_full_recipe_matches_final_per_user_guard("all")
