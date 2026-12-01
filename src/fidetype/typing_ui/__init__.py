"""The typing page: a local web page that shows what the trust guard typed, and lets the user fix it.

Start it with ``fidetype ui`` (see docs/typing-ui.md). Parts:

- :mod:`fidetype.typing_ui.session`: the state (decisions in, the user's text out); no web code.
- :mod:`fidetype.typing_ui.sources`: demo, decision log, NTS stream + guard, ``fidetype live``.
- :mod:`fidetype.typing_ui.server`: the local HTTP server (standard library only).
"""

from __future__ import annotations

from fidetype.typing_ui.session import ActionError, Entry, TypingSession

__all__ = ["ActionError", "Entry", "TypingSession"]
