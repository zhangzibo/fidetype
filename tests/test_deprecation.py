"""fidetype.utils.deprecation follows the 0.x deprecation rule of docs/versioning.md."""

from __future__ import annotations

import warnings

import pytest

from fidetype.utils.deprecation import deprecated, deprecation_message, earliest_removal, warn_deprecated


@pytest.mark.parametrize("since, want", [
    ("0.2.0", "0.3.0"),      # first minor release with the warning -> the next minor release
    ("0.2.3", "0.4.0"),      # a patch release counts from the next minor release
    ("0.3.0rc1", "0.4.0"),   # a pre-release reads as its release
    ("0.3.0-rc.1", "0.4.0"),
    ("1.4.0", "2.0.0"),      # Stable: only a new major version removes a name
])
def test_earliest_removal(since, want):
    assert earliest_removal(since) == want


@pytest.mark.parametrize("bad", ["0.2", "v0.2.0", "", "latest"])
def test_bad_version_is_refused(bad):
    with pytest.raises(ValueError):
        earliest_removal(bad)
    with pytest.raises(ValueError):
        deprecated(since=bad)


def test_message_names_replacement_and_removal():
    msg = deprecation_message("decode(path)", since="0.2.0", replacement="decode_file(path)")
    assert msg == ("decode(path) is deprecated since 0.2.0 and will be removed in 0.3.0 at the earliest; "
                   "use decode_file(path) instead")
    assert deprecation_message("old", since="0.2.0", removal="0.5.0").endswith("removed in 0.5.0 at the earliest")


def test_warn_points_at_the_caller():
    def old_api():
        warn_deprecated("old_api()", since="0.2.0", replacement="new_api()")
        return 7

    with pytest.warns(DeprecationWarning, match="use new_api") as rec:
        assert old_api() == 7
    assert rec[0].filename == __file__


def test_decorator_keeps_the_result_and_warns_each_call():
    @deprecated(since="0.2.3", replacement="add()")
    def plus(a, b=1):
        """Old name of add()."""
        return a + b

    assert plus.__name__ == "plus" and plus.__doc__ == "Old name of add()."
    assert "0.4.0" in plus.__deprecated__
    with warnings.catch_warnings(record=True) as rec:
        warnings.simplefilter("always")
        assert plus(1) == 2
        assert plus(1, b=5) == 6
    assert [w.category for w in rec] == [DeprecationWarning, DeprecationWarning]
    assert all(w.filename == __file__ for w in rec)
    assert "plus() is deprecated since 0.2.3" in str(rec[0].message)


def test_decorator_on_a_method():
    class Thing:
        @deprecated(since="0.2.0", replacement="Thing.new()")
        def old(self):
            return "ok"

    with pytest.warns(DeprecationWarning, match=r"Thing\.old\(\) is deprecated"):
        assert Thing().old() == "ok"
