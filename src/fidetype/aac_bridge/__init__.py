"""AAC bridge: send committed text, and only committed text, to an AAC app in another process.

The bridge is a small program of its own (``python -m fidetype.aac_bridge``).
It reads trust decisions from a decision log or a ``/decisions`` WebSocket
channel, keeps only final text ``COMMIT`` decisions, and serves the
committed text on a local, read-only HTTP endpoint. An AAC app reads that
endpoint over its own public interface. For Asterics Grid this is a live
element that polls a URL and extracts a value from JSON. See
``docs/aac-bridge.md``.

Rules:

- Offers, abstentions, questions and previews never go out.
- A prefix commit goes out with ``partial = true`` (and ``shown`` ends with
  ``" …"``). The bridge never completes a partial sentence.
- The bridge listens on, and reads from, this computer only, unless you
  give an explicit opt-in (``--allow-remote``).

The bridge contains no code of any AAC app.
"""

from fidetype.aac_bridge.core import SCHEMA, BridgeState, Segment, committed_segment, licence_verdict
from fidetype.aac_bridge.server import DEFAULT_ORIGINS, DEFAULT_PORT, AACServer
from fidetype.aac_bridge.sources import DecisionFileSource, DecisionsWebSocketSource, RemoteRefused

__all__ = ["SCHEMA", "BridgeState", "Segment", "committed_segment", "licence_verdict", "AACServer",
           "DEFAULT_ORIGINS", "DEFAULT_PORT", "DecisionFileSource", "DecisionsWebSocketSource", "RemoteRefused"]
