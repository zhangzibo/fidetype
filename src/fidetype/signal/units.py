"""Physical units of a signal stream, and the conversion to the working unit of a preset.

The thresholds of the stages (the flat-channel limit of the artifact flags,
the smallest standard deviation of the z-score) are absolute numbers. They
make sense only in a known unit. So each preset works in a fixed unit
(microvolts for EMG and EEG, femtotesla for MEG) and converts the input to it
with a :class:`~fidetype.signal.stages.Scale` stage.

:func:`parse_unit` reads the usual spellings (``"uV"``, ``"µV"``,
``"microvolts"``, ``"V"``, ``"T"``, ``"fT"``, ``"T/m"``, ``"fT/cm"``, ...).
A unit that it does not know (for example ``"ADC counts"``) gives ``None``:
then nothing is converted. Our own code (Apache-2.0).
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

import numpy as np

__all__ = ["parse_unit", "unit_factors", "declared_units", "same_unit"]

_PREFIX = {"": 1.0, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
_WORD_PREFIX = {"": "", "milli": "m", "micro": "u", "nano": "n", "pico": "p", "femto": "f"}
_BASE = {"v": ("V", 1.0), "t": ("T", 1.0), "t/m": ("T/m", 1.0), "t/cm": ("T/m", 100.0)}
_SYMBOL = re.compile(r"^(m|u|µ|μ|n|p|f)?(v|t|t/m|t/cm)$")
_WORD = re.compile(r"^(milli|micro|nano|pico|femto)?(volt|volts|tesla|teslas)$")


def parse_unit(unit: Any) -> tuple[str, float] | None:
    """``(dimension, factor to SI)`` for a unit string, or ``None`` when it is not known.

    The dimension is ``"V"``, ``"T"``, ``"T/m"`` or ``"mol/L"``. Example: ``"uV"`` gives
    ``("V", 1e-6)``, ``"fT/cm"`` gives ``("T/m", 1e-13)``.
    """
    if not isinstance(unit, str):
        return None
    # Molarity uses a capital M. A lower-case m alone denotes a metre.
    symbol = unit.strip()
    concentration = re.fullmatch(r"(m|u|µ|μ|n)?(?:M|mol/[Ll])", symbol)
    if concentration:
        return "mol/L", _PREFIX[concentration.group(1) or ""]
    s = symbol.lower().replace(" ", "")
    m = _SYMBOL.match(s)
    if m:
        dim, f = _BASE[m.group(2)]
        return dim, f * _PREFIX[m.group(1) or ""]
    m = _WORD.match(s)
    if m:
        dim = "V" if m.group(2).startswith("volt") else "T"
        return dim, _PREFIX[_WORD_PREFIX[m.group(1) or ""]]
    return None


def _parse_channels(units: Sequence[str]) -> list[tuple[str, float] | None]:
    parsed = [parse_unit(u) for u in units]
    if any(p is None for p in parsed) and any(p is not None for p in parsed):
        raise ValueError("mixed physical and unknown channel units: calibrate the unknown channels "
                         "or select channels with known units before applying a preset")
    return parsed


def unit_factors(unit: str | Sequence[str], channels: int, dims: dict[str, float]) -> np.ndarray | None:
    """Per-channel factors that convert ``unit`` to the working unit, or ``None`` when a unit is not known.

    ``unit``: one unit for all channels, or one per channel. ``dims``: the
    allowed dimensions and the working-unit factor of each (for example
    ``{"V": 1e6}`` for microvolts). A known unit of another dimension raises
    :class:`ValueError`. Mixing known and unknown units also raises: skipping
    conversion would leave the known channels on different scales.
    """
    units = [unit] * channels if isinstance(unit, str) else list(unit)
    if len(units) != channels:
        raise ValueError(f"unit: give 1 or {channels} units, not {len(units)}")
    out = np.empty(channels)
    for i, p in enumerate(_parse_channels(units)):
        if p is None:
            return None
        dim, f = p
        if dim not in dims:
            raise ValueError(f"unit {units[i]!r} ({dim}) does not fit this preset (expects {', '.join(dims)})")
        out[i] = f * dims[dim]
    return out


def declared_units(info: Mapping[str, Any], source: Any = None, *, channels: int | None = None,
                   strict: bool = False) -> list[str] | None:
    """The channel units that a live source declares, or ``None``.

    Looks at ``info["channel_units"]`` (the EDF and OpenBCI GUI readers set
    it), ``info["meta"]["unit"]``, an MNE file header's selected channels,
    then the LSL stream description of an
    :class:`~fidetype.live.sources.LSLSource` (``<unit>`` of each channel,
    with the rule of ``LSLSource.info``: one unit per channel or one for all).

    A list with an empty entry is a partial description: it gives ``None``, so
    that one unit is never applied to channels that did not declare it.
    """
    units = info.get("channel_units") or (info.get("meta") or {}).get("unit")
    chs = info.get("chs")
    if not units and isinstance(chs, list) and chs and all(isinstance(ch, Mapping) for ch in chs):
        expected = info.get("channels") if channels is None else channels
        if expected is not None and len(chs) != expected:
            raise ValueError("FIFF metadata must describe the selected sample columns in order")
        # MNE's get_data() returns calibrated SI samples in the order of its picks.
        # FIFF unit codes from fiff_constants.h: volt, tesla, tesla per metre.
        si_units = {107: "V", 112: "T", 201: "T/m"}
        if any("unit" in ch for ch in chs):
            if any(ch.get("unit") not in si_units for ch in chs):
                raise ValueError("unsupported FIFF channel unit: select the signal channels in sample-column order")
            units = [si_units[ch["unit"]] for ch in chs]
    if not units and source is not None and getattr(source, "inlet", None) is not None:
        from fidetype.live.sources import _desc_units

        try:
            stream_info = source.inlet.info()
            units = getattr(stream_info, "channel_units", None) if strict else _desc_units(stream_info)
        except Exception:  # noqa: BLE001 - a closed or odd inlet has no description
            units = None
    if isinstance(units, str):
        units = [units]
    units = [str(u).strip() for u in (units or [])]
    if strict and any(units) and (not all(units) or len(units) not in (1, channels)):
        raise ValueError("partially declared channel units: supply complete physical dimensions at the source")
    if not units or not all(units):
        return None
    return units


def same_unit(a: str | Sequence[str] | None, b: str | Sequence[str] | None) -> bool | None:
    """True / False when both units are known and equal / different (per channel); ``None`` when one is unknown."""
    if a is None or b is None:
        return None
    la = [a] if isinstance(a, str) else list(a)
    lb = [b] if isinstance(b, str) else list(b)
    n = max(len(la), len(lb))
    if len(la) == 1:
        la = la * n
    if len(lb) == 1:
        lb = lb * n
    if len(la) != len(lb):
        return False
    for px, py in zip(_parse_channels(la), _parse_channels(lb)):
        if px is None or py is None:
            return None
        if px[0] != py[0] or abs(px[1] - py[1]) > 1e-9 * max(px[1], py[1]):
            return False
    return True
