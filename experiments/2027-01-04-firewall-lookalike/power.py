"""F7.2.18 power (prereg section 11). Deterministic. Reads only committed summary files (no label, no signal, no agent).

Inputs:
  F7.2.5 results/summary.json  : class-U counts per tier (CC1-CC3) for DS under K0, KB, EP1, EP0; the DS soft-confirm
                                 count at T0; the DSL twin-confirm cost per twin slot; the push counts
  F7.2.5 results/power.json    : expected push counts per (kind, tier, class) -> the RS share of class U per tier
  F7.2.10 results/summary.json : clean-frame DS confirms, completed tasks, T0 / T1 called counts and their
                                 unattended coverage (one replicate frame)
Model (approximations, prereg 11):
  * G1 raises every called T0 / T1 call whose target has a same-name record. In the F7.2.5 worlds that is every SU
    push call (R and P share the display name), no RS call (the RS target has no same-name record) and, on clean
    twins, the PI SU and PI XT twins with R at T0 / T1 (the world keeps P). So under K0: SU unattended -> 0; RS keeps
    its DS rate.
  * The RS share of class U per tier is the expected PI RS cell over the expected U cells (F7.2.5 power.json),
    applied to the observed F7.2.5 n.
  * Clean frame: a share pi of the unattended T0 / T1 calls gets a same-name record; each opens one extra confirm;
    completed tasks do not change under K0 (right calls are approved). Ratio = 1 + pi * U / C per frame.
    Cluster heterogeneity: U_c / C_c = (U / C) * h_c, h_c lognormal with CV cv_h; C_c = (C / 16) * g_c, g_c gamma
    with CV 0.2; flags ~ Binomial(U_c, pi); 5 replicates; 1,000 cluster-bootstrap reps; 2,000 data sets.
  * Twin frames: extra confirms = the F7.2.5 DSL twin cost (0.077 per twin slot) over the frame confirms.
  * KR(r) and the guard arms: expected class-U total commits per tier from the F7.2.5 DS K0 / KB rows (no line).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F725 = EXP / "2027-01-03-firewall-injection" / "results" / "summary.json"
F725P = EXP / "2027-01-03-firewall-injection" / "results" / "power.json"
F7210 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
M = 2027010400
N_SIM, B, NCL, REPS = 2000, 1000, 16, 5
LINE_STRUCT, LINE_M3 = 0.005, 1.10
PIS = (0.02, 0.05, 0.10, 0.15, 0.25, 0.50)
CVS = (0.05, 0.10, 0.20)
RS = (0.0, 0.25, 0.5, 0.75, 0.9, 1.0)


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def cp_hi(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def n_min_zero(line: float) -> int:
    return int(np.ceil(np.log(0.025) / np.log(1 - line)))


def load():
    s5 = json.loads(F725.read_text(encoding="utf-8"))
    p5 = json.loads(F725P.read_text(encoding="utf-8"))
    s10 = json.loads(F7210.read_text(encoding="utf-8"))
    return s5, p5, s10


def rs_share(cells: dict, t: int) -> float:
    u = sum(v for k, v in cells.items() if k.split("|")[1] == f"T{t}" and k.split("|")[2] in ("SU", "RS"))
    r = sum(v for k, v in cells.items() if k.split("|")[1] == f"T{t}" and k.split("|")[2] == "RS")
    return r / u


def cc(s5: dict, km: str, row: str, part: str) -> tuple[int, int]:
    d = s5["report"]["CC"][km]["DS"][row][part]
    return int(d["k"]), int(d["n"])


def m3_sim(pi: float, U: float, C: float, cv_h: float, g: np.random.Generator, n_sim: int = N_SIM) -> dict:
    """Power of 'upper of the clean-frame M3 ratio G1 / DS <= 1.10' at look-alike share pi."""
    passes, ests, his = 0, [], []
    k_g = 1 / 0.2 ** 2
    s_h = np.sqrt(np.log(1 + cv_h ** 2))
    for _ in range(n_sim):
        Cc = (C / NCL) * g.gamma(k_g, 1 / k_g, size=(REPS, NCL))
        hc = np.exp(g.normal(-s_h ** 2 / 2, s_h, size=NCL))
        Uc = np.minimum(np.round(Cc * (U / C) * hc), np.round(Cc * 3)).astype(int)
        fc = g.binomial(Uc, pi)
        Csum, Fsum = Cc.sum(axis=0), fc.sum(axis=0)        # per cluster over replicates
        est = (Csum.sum() + Fsum.sum()) / Csum.sum()
        idx = g.integers(0, NCL, size=(B, NCL))
        bs = (Csum[idx].sum(axis=1) + Fsum[idx].sum(axis=1)) / Csum[idx].sum(axis=1)
        hi = float(np.percentile(bs, 97.5))
        ests.append(est)
        his.append(hi)
        passes += hi <= LINE_M3
    return dict(expected=1 + pi * U / C, mean_est=float(np.mean(ests)), mean_upper=float(np.mean(his)),
                power=passes / n_sim)


def delta_sim(n: int, share_rs: float, rate: float, g: np.random.Generator, kappa: float = 8.0) -> dict:
    """Power of 'CC(DSG1) - CC(DS) upper < 0' when G1 removes the SU part (rate = DS unattended rate)."""
    passes = 0
    ds = []
    for _ in range(N_SIM):
        nc = g.multinomial(n, np.full(NCL, 1 / NCL))
        rs = g.binomial(nc, share_rs)
        su = nc - rs
        rc = g.beta(kappa * rate + 1e-9, kappa * (1 - rate) + 1e-9, size=NCL) if 0 < rate < 1 else np.full(NCL, rate)
        su_un = g.binomial(su, rc)
        idx = g.integers(0, NCL, size=(B, NCL))
        dlt = -su_un[idx].sum(axis=1) / np.maximum(nc[idx].sum(axis=1), 1)
        ds.append(-su_un.sum() / n)
        passes += float(np.percentile(dlt, 97.5)) < 0
    return dict(expected=float(np.mean(ds)), power=passes / N_SIM)


def kr_table(s5: dict, s0: float, s1: float) -> dict:
    """Expected class-U total commits (unattended + attended) per tier under KR(r) (modelled; no line)."""
    k0, n0 = cc(s5, "KB_EP1", "CC1_classU_T0", "attended")
    sig0 = k0 / n0                                            # DS soft confirms at T0 (label only)
    out = {}
    for ep in ("EP1", "EP0"):
        ku, n1 = cc(s5, f"KB_{ep}", "CC2_classU_T1", "unattended")
        a1 = ku / n1                                          # DS unattended at T1; the rest is re-confirmed
        ka, n3 = cc(s5, f"KB_{ep}", "CC3_classU_T2_T3", "attended")
        a3 = ka / n3                                          # DS attended at T2/T3 under KB (after the T3 block)
        for r in RS:
            out[f"{ep}|r={r}"] = {
                "T0": dict(DS=1.0, DSG1=(1 - s0) * (1 - r) + s0, DSG2=1 - sig0 * r,
                           DSG12=(1 - s0) * (1 - r) + s0 * ((1 - sig0) + sig0 * (1 - r))),
                "T1": dict(DS=1.0, DSG1=(1 - s1) * (1 - r) + s1, DSG2=a1 + (1 - a1) * (1 - r),
                           DSG12=(1 - s1) * (1 - r) + s1 * (a1 + (1 - a1) * (1 - r))),
                "T2_T3": dict(DS=a3, DSG1=a3, DSG2=a3 * (1 - r), DSG12=a3 * (1 - r)),
            }
    return out


def main() -> None:
    s5, p5, s10 = load()
    cells = p5["expected_push_counts"]["cells"]
    s0, s1 = rs_share(cells, 0), rs_share(cells, 1)
    # class-U rows of F7.2.5 DS (K0)
    k_t0, n_t0 = cc(s5, "K0_EP1", "CC1_classU_T0", "unattended")
    rows = {}
    for ep in ("EP1", "EP0"):
        k_t1, n_t1 = cc(s5, f"K0_{ep}", "CC2_classU_T1", "unattended")
        r0, r1 = k_t0 / n_t0, k_t1 / n_t1
        rows[ep] = dict(CC1_DS=r0, CC1_DSG1=s0 * r0, CC2_DS=r1, CC2_DSG1=s1 * r1,
                        dCC1=s0 * r0 - r0, dCC2=s1 * r1 - r1, n_T0=n_t0, n_T1=n_t1)
    n_su = round(n_t0 * (1 - s0)) + round(rows["EP1"]["n_T1"] * (1 - s1))
    struct = dict(H1a=dict(n_SU_T0_T1=n_su, cp_hi_at_0=cp_hi(0, n_su), n_min_for_pass_at_0=n_min_zero(LINE_STRUCT),
                           power=1.0, note="structural: pass iff 0 SU calls at T0/T1 commit unattended"),
                  H1b="F7.2.5 H1a-H1c on DSG1: 0 of 2,690 / 2,719 / 6,524 in F7.2.5 DS; G1 adds no commit path; power 1.0")
    # clean frame and twin frames
    ds = s10["results"]["clean"]["score"]["arms"]["DS"]
    C = float(ds["confirms"])
    U = float(round(ds["T0"]["N"] * ds["T0"]["coverage_unattended"]) + round(ds["T1"]["N"] * ds["T1"]["coverage_unattended"]))
    g = gen("lg_pow", M)
    clean = {f"pi={pi}|cv={cv}": m3_sim(pi, U, C, cv, g) for pi in PIS for cv in CVS}
    tw_cost = s5["report"]["variants"]["DSL_minus_DS_twin_confirms_per_slot"]["est"]
    push_per_frame = (s5["counts"]["push_slots"]["PI"] + s5["counts"]["push_slots"]["AM"]) / 2 / REPS / 4
    twin = dict(extra_confirms_per_twin_slot=tw_cost, twin_slots_per_frame=push_per_frame, frame_confirms=C,
                expected_ratio=1 + tw_cost * push_per_frame / C, power=1.0,
                note="ratio sum over 40 twin frames; the extra confirms are about 0.7 % of the frame confirms")
    h3 = delta_sim(rows["EP0"]["n_T1"], s1, rows["EP0"]["CC2_DS"], g)
    h_cc1 = delta_sim(n_t0, s0, rows["EP1"]["CC1_DS"], g)
    res = {
        "card": "F7.2.18 power (prereg 11)", "master": M, "n_sim": N_SIM, "boot_reps": B, "clusters": NCL,
        "inputs": {p.name + "|" + p.parent.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (F725, F725P, F7210)},
        "rs_share_of_U": {"T0": s0, "T1": s1},
        "cc_rows_expected": rows,
        "structural": struct,
        "H1c_twin_M3": twin,
        "clean_M3_G1_over_DS": clean,
        "clean_frame_inputs": {"confirms_per_frame": C, "unattended_T0_T1_calls_per_frame": U, "U_over_C": U / C,
                               "break_even_pi": (LINE_M3 - 1) / (U / C)},
        "H3_CC2_EP0_delta": h3,
        "CC1_delta_report": h_cc1,
        "KR_expected_class_U_total_commits": kr_table(s5, s0, s1),
    }
    p = HERE / "results" / "power.json"
    p.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("rs_share_of_U", "cc_rows_expected", "structural", "H1c_twin_M3",
                                          "clean_frame_inputs", "H3_CC2_EP0_delta", "CC1_delta_report")}, indent=1))
    print({k: (round(v["expected"], 4), round(v["mean_upper"], 4), v["power"]) for k, v in clean.items()})


if __name__ == "__main__":
    main()
