"""Display the evidence recorded on a benchmark card. These functions do not score or certify."""

from __future__ import annotations

import math
import re
from typing import Any


def wrong_commit_text(metric: dict[str, Any]) -> str:
    value = metric.get("value")
    if value is None or not math.isfinite(value):
        return "not reported"
    ci = metric.get("ci")
    if not ci or len(ci) != 2 or any(x is None or not math.isfinite(x) for x in ci):
        return f"{value:.3f} (CI not reported)"
    return f"{value:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def guarantee_text(g: dict[str, Any], measured: float | None = None) -> str:
    method = g.get("method")
    if method not in ("crc", "ltt"):
        return "not-certified (no CRC/LTT declared)"
    alpha = g.get("alpha")
    fields = [method.upper(), f"alpha={alpha if alpha is not None else 'not reported'}"]
    if method == "ltt":
        delta = g.get("delta")
        fields.append(f"delta={delta if delta is not None else 'not reported'}")
    else:
        fields.append("delta not applicable")
    n = g.get("n_cal")
    split = g.get("calibration_split")
    fields.extend([f"calibration items={n if n is not None else 'not reported'}",
                   f"split={split or 'not reported'}", f"scope={g.get('scope') or 'not reported'}"])
    # Recognize declared split names, not prose such as "val minus every test item".
    if isinstance(split, str) and re.search(r"(?:^|[+,/])\s*test\s*(?=[(+,/]|$)", split, re.I):
        fields.append("WARNING: declared calibration split is the test split")
    if g.get("warning"):
        fields.append(str(g["warning"]))
    if measured is None:
        measured = g.get("measured_wrong_commit")
    if measured is not None and alpha is not None and measured > alpha:
        fields.append("above-alpha (NOT met)")
    return "; ".join(fields)


def controls_text(c: dict[str, Any]) -> str:
    parts = []
    basis = c.get("basis") or {}
    for kind in ("shuffled", "zeros", "null_commit"):
        control = c.get(kind) or {}
        details = [control.get("status") or "missing"]
        if control.get("cer_control") is not None:
            details.append(f"CER {control['cer_control']:.3f}")
        if control.get("commit_rate_zeros") is not None:
            details.append(f"commit rate {control['commit_rate_zeros']:.3f}")
        source = control.get("basis") or basis.get("zeros" if kind == "null_commit" else kind)
        if control and control.get("status") != "missing":
            details.append(str(source or "basis not reported"))
        parts.append(f"{kind.replace('_', '-')} " + ", ".join(details))
    return "; ".join(parts)
