"""Device profiles: consumer EEG and EMG devices through BrainFlow and LSL.

Fidetype reads devices through two popular open standards that it already
supports: BrainFlow (one API for many boards) and Lab Streaming Layer (LSL).
This package adds one *profile* per device on top of the existing adapters:
the path (BrainFlow board or LSL bridge), the channel map, the unit, the
sample rate, how to find the LSL stream, and the ``fidetype live`` defaults.
Devices that only a vendor SDK, a vendor account or a paid licence can read
are listed as "optional plugin, later" and have no code.

- :mod:`fidetype.devices.profiles`: the profile data (no optional package).
- :mod:`fidetype.devices.connect`: board ids, checks, LSL stream matching,
  ``fidetype live`` sources and arguments (``brainflow`` / ``pylsl`` load
  only when a function needs them).
- ``python -m fidetype.devices``: list, show, check, scan, live, table.

Docs: ``docs/consumer-devices.md``. Our own code (Apache-2.0).
"""

from fidetype.devices.profiles import ACCESS, PATHS, PROFILES, DeviceProfile, get_profile, list_profiles

__all__ = ["ACCESS", "PATHS", "PROFILES", "DeviceProfile", "get_profile", "list_profiles"]
