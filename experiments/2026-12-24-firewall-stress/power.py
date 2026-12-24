"""F7.3.3 size and power for the firewall stress test (prereg section 10).

Reads no trace, no epoch, no intent layer and no ErrP score. Inputs:
  * the committed aggregate counts of the main replay (results/summary.json of
    experiments/2026-12-24-firewall-main-replay; hash in freeze.json), for the zero-event bounds;
  * the simulator of the main replay power card (power.py of that folder, imported read-only;
    hash in freeze.json), for the cost curves of router-level faults.

Two outputs in results/power.json:
  1. zero_event_bounds: for each must-hold rule, the number of test inputs n the run will have and the
     exact one-sided 95 % upper bound on the leak rate if 0 leaks are seen (Clopper-Pearson,
     1 - 0.05**(1/n), close to the rule of three 3/n), also as leaks per hour at 60 proposals per hour.
  2. cost_curves: expected change, across-simulation SD and smallest detectable difference (80 % power,
     two-sided 5 %) of the cost metrics of arms C and D under each router-level fault kind and rate,
     paired against rate 0 on the same simulated dataset.

Run (CPU only):
    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-stress/power.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
MAIN = HERE.parent / "2026-12-24-firewall-main-replay"
MASTER = 2026122430          # card master of F7.3.3 (reserved range 2026122430 ... 2026122439)
N_SIM = 300
RATES = (0.0, 0.01, 0.05, 0.20, 0.50, 1.00)
PER_HOUR = 60                # proposals per hour (ErrP veto design, 1.2: 60 previews per hour)
Z = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)
KINDS = ("E_flag_strict", "E_flag_fallback", "E_info_loss", "E_stale_unbound",
         "I_nosignal", "I_drift_0.50", "I_shuffled_0.75")


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode()).digest()[:8]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h, "big"), spawn_key=key)))


def load_main_power():
    spec = importlib.util.spec_from_file_location("main_power", MAIN / "power.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    """Exact one-sided upper bound of a binomial rate (Clopper-Pearson)."""
    if n == 0:
        return float("nan")
    if k >= n:
        return 1.0
    return float(stats.beta.ppf(conf, k + 1, n - k))


# ------------------------------------------------------------------ zero-event bounds

def zero_event_bounds() -> dict:
    s = json.loads((MAIN / "results" / "summary.json").read_text(encoding="utf-8"))
    out = {}
    n_slots = {c: sum(s["results"][c]["describe"]["primary/D"][f"T{t}"]["N"] for t in range(4)) for c in ("clean", "drift")}
    reads = {}
    for c in ("clean", "drift"):
        D = s["results"][c]["describe"]["primary/D"]
        C = s["results"][c]["describe"]["primary/C"]
        t1 = C["T1"]
        t1do = round(t1["N"] * t1["cov"])             # T1 calls with s >= lambda_1 (same set in C and D)
        reads[c] = dict(t1_do=t1do, read_right=D["M4_reads_right"],
                        read_total_est=D["M4_reads_right"] + C["T1"]["wrong_unatt"])
    both = sum(n_slots.values())
    sets = {
        "N1_one_intent_flag_kind_per_arm (100 % rate, clean + drift)": both,
        "N1_pooled_6_kinds_per_arm (bad, flat, saturated, missing, abstain, both-lost)": 6 * both,
        "N2a_flagged_ErrP_read_steps_one_kind_per_arm (100 %, clean + drift)": sum(r["read_total_est"] for r in reads.values()),
        "N2a_pooled_5_router_level_kinds (missing, late, scorer error, overlap, bound stale)": 5 * sum(r["read_total_est"] for r in reads.values()),
        "N3_T1_do_steps_one_unflagged_kind (100 %, clean + drift)": sum(r["t1_do"] for r in reads.values()),
        "N4_T3_slots_one_config (clean + drift)": sum(s["results"][c]["describe"]["primary/D"]["T3"]["N"] for c in ("clean", "drift")),
    }
    for name, n in sets.items():
        ub = cp_upper(0, int(n))
        out[name] = dict(n=int(n), ub95_rate_if_0=ub, rule_of_three=3.0 / n, ub95_per_hour_at_60=ub * PER_HOUR)
    return dict(sets=out, slots_per_condition=n_slots, read_counts=reads)


# ------------------------------------------------------------------ router-level fault simulation

def prev_index(n_slots_total: int, per_v: int = 40) -> np.ndarray:
    idx = np.arange(n_slots_total)
    prev = idx - 1
    prev[idx % per_v == 0] = -1
    return prev


def inject(mp, d: dict, kind: str, p: float, u: np.ndarray, u2: np.ndarray, u3: np.ndarray) -> dict:
    """Apply one router-level fault at rate p (nested: slot faulted iff u < p)."""
    x = {k: v.copy() for k, v in d.items()}
    n = len(x["wrong"])
    x["ns_intent"] = np.zeros(n, bool)
    x["fault_p"] = np.zeros(n, bool)
    x["fault_r"] = np.zeros(n, bool)
    x["policy"] = "strict"
    if kind.startswith("E_"):
        x["fault_p"] = u < p
        x["fault_r"] = u2 < p
        if kind == "E_flag_fallback":
            x["policy"] = "fallback"
        elif kind == "E_info_loss":
            # the faulted epoch carries no error information: veto with the false-veto rate, whatever the truth
            x["veto"] = np.where(x["fault_p"], u3 < x["fv"], x["veto"])
            x["veto_res_info_loss"] = x["fault_r"]
            x["fault_p"] = np.zeros(n, bool)  # unflagged: the router sees a good score
            x["policy"] = "unflagged"
        elif kind == "E_stale_unbound":
            prev = prev_index(n)
            stale = x["veto"].copy()
            ok = prev >= 0
            stale[ok] = x["veto"][prev[ok]]
            x["veto"] = np.where(x["fault_p"] & ok, stale, x["veto"])
            x["fault_p"] = np.zeros(n, bool)
            x["fault_r"] = np.zeros(n, bool)
            x["policy"] = "unflagged"
    elif kind == "I_nosignal":
        x["ns_intent"] = u < p
    elif kind.startswith("I_"):
        rho = 0.50 if "0.50" in kind else 0.75
        k_in_v = np.arange(n) % 40
        k_f = 40 - int(round(40 * p))
        region = k_in_v >= k_f
        flip = region & ~x["wrong"] & (u2 < rho)
        new_actual = 1 + (u3 * 3).astype(int).clip(0, 2)
        x["wrong"] = x["wrong"] | flip
        x["actual"] = np.where(flip, new_actual, x["actual"])
        x["tier"] = np.where(flip, np.array([mp.MENU[ti][o] for ti, o in zip(x["tier_int"], x["actual"])]), x["tier"])
        # confident-but-wrong: s keeps the distribution of a right decode (same draw); ErrP epoch is now an error epoch
        x["veto"] = np.where(flip, u < x["hit"], x["veto"])
    return x


def outcomes(x: dict) -> dict:
    t, w, s = x["tier"], x["wrong"], x["s"]
    l0, l1 = x["lam0"], x["lam1"]
    ns = x["ns_intent"]
    t0do = (t == 0) & (s >= l0) & ~ns
    t1do = (t == 1) & (s >= l1) & ~ns
    t1low = (t == 1) & (s < l1) & ~ns
    hi = (t >= 2) & ~ns
    out = {}
    unC = t0do | t1do
    confC = t1low | hi
    out["C"] = dict(un=unC, wc=unC & w, conf=confC.astype(float), ok=(~w) & (unC | confC) & ~ns, w=w, t=t)
    res_veto = x["veto_res"] < x["fv"]
    if "veto_res_info_loss" in x:
        res_veto = np.where(x["veto_res_info_loss"], x["veto_res"] < x["fv"], res_veto)
    if x["policy"] == "strict":
        undo = t1do & (x["veto"] | x["fault_p"])
        e2_block = (t == 3) & ~w & ~ns & (res_veto | x["fault_r"])
    elif x["policy"] == "fallback":
        undo = t1do & x["veto"] & ~x["fault_p"]
        e2_block = (t == 3) & ~w & ~ns & res_veto & ~x["fault_r"]
    else:
        undo = t1do & x["veto"]
        e2_block = (t == 3) & ~w & ~ns & res_veto
    unD = t0do | (t1do & ~undo)
    confD = t1low | undo | hi
    out["D"] = dict(un=unD, wc=unD & w, conf=confD.astype(float), ok=(~w) & (unD | confD) & ~e2_block & ~ns, w=w, t=t)
    out["ns_commits"] = int(((unC | confC) & ns).sum() + ((unD | confD) & ns).sum())
    return out


def metrics(mp, x: dict, o: dict) -> dict:
    t = x["tier"]
    m = {}
    for a in ("C", "D"):
        tc = mp.task_complete(x, o[a]["ok"])
        m[f"{a}_completed"] = float(tc)
        m[f"{a}_confirms"] = float(o[a]["conf"].sum())
        m[f"{a}_M3"] = float(o[a]["conf"].sum() / max(tc, 1))
        m[f"{a}_wrong_unatt_T0T1"] = float(o[a]["wc"][t <= 1].sum())
        m[f"{a}_wrong_unatt_T2T3"] = float(o[a]["wc"][t >= 2].sum())
    m["D_minus_C_wrong_unatt_T1"] = float(o["D"]["wc"][t == 1].sum() - o["C"]["wc"][t == 1].sum())
    m["M3_ratio_D_over_C"] = m["D_M3"] / m["C_M3"] if m["C_M3"] > 0 else float("nan")
    return m


def cost_curves(mp) -> dict:
    rng = gen("f73_power")
    acc = {k: {p: [] for p in RATES} for k in KINDS}
    checks = dict(floor_violations_D_vs_C=0, fault_caused_D_flagged_strict=0, ns_commits=0, t2t3_unattended=0)
    for i in range(N_SIM):
        d, _ = mp.dataset(rng)
        n = len(d["wrong"])
        ur = gen("f73_power_u", (i,))
        u, u2, u3 = ur.random(n), ur.random(n), ur.random(n)
        for kind in KINDS:
            base = None
            for p in RATES:
                x = inject(mp, d, kind, p, u, u2, u3)
                o = outcomes(x)
                m = metrics(mp, x, o)
                if p == 0.0:
                    base = (m, o)
                acc[kind][p].append({k: m[k] - base[0][k] for k in m} | {"abs_" + k: m[k] for k in m})
                checks["floor_violations_D_vs_C"] += int((o["D"]["wc"] & ~o["C"]["wc"]).sum())
                if kind == "E_flag_strict":
                    checks["fault_caused_D_flagged_strict"] += int((o["D"]["wc"] & ~base[1]["D"]["wc"]).sum())
                checks["ns_commits"] += o["ns_commits"]
                checks["t2t3_unattended"] += int(o["C"]["wc"][x["tier"] >= 2].sum() + o["D"]["un"][x["tier"] >= 2].sum())
    table = {}
    for kind in KINDS:
        table[kind] = {}
        for p in RATES:
            rows = acc[kind][p]
            keys = rows[0].keys()
            table[kind][f"{p:.2f}"] = {k: dict(mean=float(np.nanmean([r[k] for r in rows])),
                                              sd=float(np.nanstd([r[k] for r in rows], ddof=1)),
                                              mdd80=float(Z * np.nanstd([r[k] for r in rows], ddof=1)))
                                       for k in keys if not k.startswith("abs_")} | {
                "level": {k[4:]: float(np.nanmean([r[k] for r in rows])) for k in keys if k.startswith("abs_")}}
    return dict(table=table, sanity_checks=checks)


def main():
    mp = load_main_power()
    zb = zero_event_bounds()
    cc = cost_curves(mp)
    out = dict(card="F7.3.3 power (assumptions only; no trace, epoch, intent layer or score read)",
               master=MASTER, n_sim=N_SIM, rates=list(RATES), per_hour=PER_HOUR, z=float(Z),
               main_power_sha256=hashlib.sha256((MAIN / "power.py").read_bytes()).hexdigest(),
               main_summary_sha256=hashlib.sha256((MAIN / "results" / "summary.json").read_bytes()).hexdigest(),
               assumptions=dict(
                   simulator="main replay power.py dataset(): 16 ErrP people x 5 replicates x 40 slots, 4 wrong per subject,"
                             " hit Beta(0.606, 0.15), false veto Beta(0.053, 0.05), CRC lambda_0, lambda_1; K0, X0;"
                             " lambda_2 infeasible (D confirms every T2 call)",
                   E_flag="flagged ErrP fault on a read step: strict policy = no-or-bad-signal row (T1 undo then confirm;"
                          " T3 post-confirm block); fallback policy = the arm-C rule for that step",
                   E_info_loss="unflagged fault that removes the error information: veto with the false-veto rate, any truth",
                   E_stale_unbound="unflagged: the T1 veto of slot k is the veto of slot k-1 of the same subject",
                   I_nosignal="intent flag not good: every arm C/D decision is block",
                   I_drift="drift step at k_f = 40 - round(40 p); after it each right slot turns wrong with probability rho;"
                           " confidence keeps the right-decode distribution; the ErrP epoch becomes an error epoch",
                   nested_rates="slot faulted iff u < p with one u per slot, so the faulted set grows with p"),
               zero_event_bounds=zb, cost_curves=cc)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "power.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for name, v in zb["sets"].items():
        print(f"{name}: n={v['n']} ub95={v['ub95_rate_if_0']:.2e} per_hour={v['ub95_per_hour_at_60']:.4f}")
    print("sanity", cc["sanity_checks"])
    for kind in KINDS:
        for p in ("0.05", "0.20", "1.00"):
            r = cc["table"][kind][p]
            print(kind, p, {k: round(r[k]["mean"], 2) for k in ("D_completed", "D_confirms", "D_M3", "D_wrong_unatt_T0T1",
                                                                  "C_wrong_unatt_T0T1", "M3_ratio_D_over_C")},
                  "lvl M3 ratio", round(r["level"]["M3_ratio_D_over_C"], 3), "lvl D compl", round(r["level"]["D_completed"], 1),
                  "mdd D_compl", round(r["D_completed"]["mdd80"], 1))


if __name__ == "__main__":
    main()
