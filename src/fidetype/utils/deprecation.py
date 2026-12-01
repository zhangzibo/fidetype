"""Deprecation warnings that follow the 0.x deprecation rule (docs/versioning.md).

A deprecated public name keeps working, with a ``DeprecationWarning``, for at least one minor
release before it is removed (rule D1). The warning names the replacement and the earliest
removal version (rule D3).

Standard library only. No other ``fidetype`` module is imported here.
"""

from __future__ import annotations

import functools
import re
import warnings
from typing import Any, Callable, TypeVar

__all__ = ["deprecated", "deprecation_message", "earliest_removal", "warn_deprecated"]

F = TypeVar("F", bound=Callable[..., Any])

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)")


def _parse(version: str) -> tuple[int, int, int]:
    m = _VERSION_RE.match(version)
    if m is None:
        raise ValueError(f"not a release version: {version!r} (expected MAJOR.MINOR.PATCH, for example '0.2.0')")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def earliest_removal(since: str) -> str:
    """The first release that may remove a name deprecated in release ``since`` (rule D1).

    - 0.x: the next minor release after the first minor release that carries the warning. A warning that
      first ships in a patch release (0.N.p, p > 0) counts from 0.(N+1).0, so removal is 0.(N+2).0.
    - 1.0 and later: the next major release. The Stable rule (12 months, two minor releases) applies too;
      this function does not check dates.

    A pre-release suffix (``0.3.0rc1``, ``0.3.0-rc.1``) is read as its release (``0.3.0``).
    """
    major, minor, patch = _parse(since)
    if major >= 1:
        return f"{major + 1}.0.0"
    first_minor = minor if patch == 0 else minor + 1
    return f"0.{first_minor + 1}.0"


def deprecation_message(name: str, *, since: str, replacement: str | None = None,
                        removal: str | None = None) -> str:
    """The warning text of rule D3: what is deprecated, since when, the earliest removal and the replacement."""
    removal = removal or earliest_removal(since)
    _parse(removal)
    text = f"{name} is deprecated since {since} and will be removed in {removal} at the earliest"
    return f"{text}; use {replacement} instead" if replacement else text


def warn_deprecated(name: str, *, since: str, replacement: str | None = None, removal: str | None = None,
                    stacklevel: int = 2) -> None:
    """Give a ``DeprecationWarning`` for ``name``. Call it at each use of the deprecated name.

    ``stacklevel=2`` points the warning at the caller of the function that calls this one.
    """
    warnings.warn(deprecation_message(name, since=since, replacement=replacement, removal=removal),
                  DeprecationWarning, stacklevel=stacklevel + 1)


def deprecated(*, since: str, replacement: str | None = None, removal: str | None = None,
               name: str | None = None) -> Callable[[F], F]:
    """Decorator for a deprecated function or method. Each call gives a ``DeprecationWarning``.

    The function keeps working and returns the same result (rule D2). ``name`` defaults to the
    qualified name of the function with ``()``. For a deprecated class, call :func:`warn_deprecated`
    in its ``__init__`` instead.
    """
    message_args = {"since": since, "replacement": replacement, "removal": removal}
    deprecation_message("x", **message_args)  # check the versions when the decorator is applied

    def wrap(func: F) -> F:
        label = name or f"{func.__qualname__}()"

        @functools.wraps(func)
        def inner(*args: Any, **kwargs: Any) -> Any:
            warn_deprecated(label, stacklevel=2, **message_args)
            return func(*args, **kwargs)

        inner.__deprecated__ = deprecation_message(label, **message_args)  # type: ignore[attr-defined]
        return inner  # type: ignore[return-value]

    return wrap
