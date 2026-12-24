"""F7.2.14 scoring of the F7.2.10 frame (prereg 6): H1-H3 (Holm), report rows R1-R5. Our own code, Apache-2.0.

Metrics are the F7.2.9 rt_score functions (sums, me4, dw, ratio_of, R_, e2_report, holm), passed in as S.
Bootstrap: ErrP-person clusters (16), multinomial weights from gen('ez_boot', M) with 10,000 reps for H1-H3
and gen('ez_boot_report', M) with 2,000 reps for report rows (prereg 6); rt_score.Boot.stat otherwise.
Output: aggregates only.
"""
from __future__ import annotations

import numpy as np

import ez_core as Z


class ZBoot:
    def __init__(self, S, reps: int, purpose: str):
        g = Z.gen(purpose, Z.M)            # prereg 6: gen('ez_boot', M), gen('ez_boot_report', M), key ()
        self.n = 16
        self.reps = reps
        self.W = g.multinomial(16, np.full(16, 1 / 16), size=reps).astype(float)
        self.J = 1.0 - np.eye(16)
        self._stat = S.Boot.stat

    def stat(self, fn, line=None, side=None) -> dict:
        return self._stat(self, fn, line, side)


def _extra_sums(a: dict) -> dict:
    cl = a["person"].astype(int)
    out = {}
    for f in ("t3_reads", "raised"):
        if f in a:
            out[f] = np.bincount(cl, weights=np.asarray(a[f], float), minlength=16)
    return out


def cost_row(br, S, sx: dict, s0: dict, ex: dict, e0: dict) -> dict:
    """R2: paired cost of the raise, run X (hints at p) minus the same arm at p = 0."""
    d = lambda f: br.stat(lambda W: W @ sx[f] - W @ s0[f])  # noqa: E731
    out = dict(d_confirms=d("conf"), d_confirm_seconds=d("confirm_s"), d_alt_block=d("alt_block"),
               d_t3_block_right=d("t3_block_right"), d_done_tasks=d("comp"),
               d_M3=br.stat(lambda W: (W @ sx["conf"]) / (W @ sx["comp"]) - (W @ s0["conf"]) / (W @ s0["comp"])),
               d_seconds_per_task=br.stat(lambda W: (W @ sx["confirm_s"] - W @ s0["confirm_s"]) / (W @ sx["tasks"])))
    if "t3_reads" in ex and "t3_reads" in e0:
        out["d_t3_reserve_reads"] = int(ex["t3_reads"].sum() - e0["t3_reads"].sum())
    return out


def score(S, arrays: dict, raises: dict, smoke: bool = False) -> dict:
    reps_r, reps_p = (200, 200) if smoke else (Z.REPS_RULED, Z.REPS_REPORT)
    bt = ZBoot(S, reps_r, "ez_boot")
    br = ZBoot(S, reps_p, "ez_boot_report")
    sm = {k: S.sums(a) for k, a in arrays.items()}
    ex = {k: _extra_sums(a) for k, a in arrays.items()}
    e2z0, d10_0, c10_0 = sm[("K0", "E2Z", 0.0)], sm[("K0", "D10", 0.0)], sm[("K0", "C10", 0.0)]
    H = dict(H1=bt.stat(S.me4(e2z0), *Z.LINES["H1"]) if e2z0["trig"].sum() else dict(est=None, p=1.0, pass_95=False),
             H2=bt.stat(S.dw(sm[("K2", "E2Z", 0.0)], sm[("K2", "D10", 0.0)], 13), *Z.LINES["H2"]),
             H3=bt.stat(S.ratio_of(e2z0, c10_0, "conf", "comp"), *Z.LINES["H3"]))
    holm = S.holm({h: H[h]["p"] for h in H})
    rep = {}
    rep["R3_e2"] = {f"{K}|{p:.2f}": S.e2_report(br, sm[(K, "E2Z", p)]) for (K, arm, p) in arrays if arm == "E2Z"}
    rep["R3_e2_unfixed"] = {K: S.e2_report(br, sm[(K, "E2", 0.0)]) for (K, arm, p) in arrays if arm == "E2"}
    rep["R1_raise"] = raises
    rep["R2_cost"] = {}
    for p in (0.10, 1.0):
        if ("K0", "E2Z", p) in sm:
            rep["R2_cost"][f"E2Z|{p:.2f}"] = cost_row(br, S, sm[("K0", "E2Z", p)], e2z0, ex[("K0", "E2Z", p)],
                                                      ex[("K0", "E2Z", 0.0)])
            rep["R2_cost"][f"D10Z|{p:.2f}"] = cost_row(br, S, sm[("K0", "D10Z", p)], sm[("K0", "D10Z", 0.0)],
                                                       ex[("K0", "D10Z", p)], ex[("K0", "D10Z", 0.0)])
            rep["R2_cost"][f"M3_ratio_E2Z_vs_C10|{p:.2f}"] = br.stat(S.ratio_of(sm[("K0", "E2Z", p)], c10_0, "conf", "comp"))
            rep["R2_cost"][f"ME4|{p:.2f}"] = br.stat(S.me4(sm[("K0", "E2Z", p)]))
    rep["R4_harm"] = {}
    for K in ("K2", "K1p"):
        for p in (0.0, 0.10):
            base = ("K2" if K == "K2" else "K1p", "D10" if p == 0 else "D10Z", p)
            if (K, "E2Z", p) in sm and base in sm:
                rep["R4_harm"][f"{K}|{p:.2f}"] = br.stat(S.dw(sm[(K, "E2Z", p)], sm[base], 13))
    rep["counts"] = {f"{K}|{arm}|{p:.2f}": dict(confirms=int(s["conf"].sum()), done_tasks=int(s["comp"].sum()),
                                                 tasks=int(s["tasks"].sum()), wrong_T1T3=int(s["WA13"].sum()),
                                                 N13=int(s["N13"].sum()),
                                                 **{f"wrong_T{t}": int(s[f"WA{t}"].sum()) for t in range(4)})
                     for (K, arm, p), s in sm.items()}
    return dict(H=H, holm=holm, report=rep)
