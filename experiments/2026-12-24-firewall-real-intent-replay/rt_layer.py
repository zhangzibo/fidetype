"""Prereg sections 3 and 6.1: the real-intent layer (RI1-RI12), the calibration slots and the D-fp items.

Reads the frozen F6.2.8 decoder outputs (pickles, hash-checked before the read) and decides each trial with the
frozen operating point of its decoder. It opens no ErrP score (IC5). Every trial reference stays in
<bci-data>/derived/2026-12-24-firewall-real-intent-replay/.
"""
from __future__ import annotations

import pickle

import numpy as np

from rt_common import (CONDITIONS, EI_OUT, MASTERS, MENUS, QNAME, SHAPE, TIER_OF, freeze, gen, sha256_file,
                       use_dirs)

use_dirs()
import ei_core as EC  # noqa: E402
import ei_eval as EE  # noqa: E402


# ---------------------------------------------------------------- F6.2.8 inputs

def load_pickle(name: str):
    want = freeze()["inputs"]["f628_derived_files"]["sha256"][name]
    path = EI_OUT / name
    if sha256_file(path) != want:
        raise SystemExit(f"{name}: SHA-256 differs from the freeze")
    with open(path, "rb") as f:
        return pickle.load(f)


def subset(sc: dict, mask: np.ndarray) -> dict:
    out = {}
    for k, v in sc.items():
        out[k] = v[mask] if isinstance(v, np.ndarray) and v.shape[:1] == mask.shape else v
    return out


def load_inputs(with_x: bool = False) -> dict:
    """Decoder outputs of the roles this card reads. P files hold block B only (P was fit on block A)."""
    inp = dict(sp=load_pickle("splits_epn.pkl"), spg=load_pickle("splits_grab.pkl"),
               pR=load_pickle("scored_p_R.pkl"), pK=load_pickle("scored_p_K.pkl"),
               gR=load_pickle("scored_xg_R.pkl"), opP=load_pickle("op_p.pkl"), opG=load_pickle("op_xg.pkl"))
    for u, sc in inp["pR"].items():
        if not np.all(sc["blk"] == 1):
            raise SystemExit("IC6: a P test trial of R is not in block B")
    for u, sc in inp["pK"].items():
        if not np.all(sc["blk"] == 1):
            raise SystemExit("IC6: a P calibration trial of K is not in block B")
    if with_x:
        xR, xK = load_pickle("scored_x_R.pkl"), load_pickle("scored_x_K.pkl")
        inp["xR"] = {u: subset(sc, sc["blk"] == 1) for u, sc in xR.items()}
        inp["xK"] = {u: subset(sc, sc["blk"] == 1) for u, sc in xK.items()}
        inp["opX"] = load_pickle("op_x.pkl")
    return inp


def decide_trials(sc: dict, menu: np.ndarray, op: dict, q: np.ndarray | None = None, qnames=None) -> dict:
    """F6.2.7 4.3 + 5: 5-class posterior [rest, sorted menu gestures], flag, call. Trials outside the menu dropped.
    q, qnames: flags of another input check (RS6); default the F6.2.8 flags of the frozen decoder."""
    cls = 1 + np.sort(np.asarray(menu))
    keep = np.isin(sc["label"], np.concatenate([[0], cls]))
    p5 = EE.post5(sc, op["T"], menu)
    if q is None:
        q = EE.flags(sc, op["z_hi"])
    u = 1 - p5[:, 0]
    called = (q == 0) & (u > op["tau"])
    out = dict(label=sc["label"][keep].astype(int), rank=sc["rank"][keep].astype(int), p5=p5[keep], q=q[keep],
               called=called[keep], cls=cls)
    if qnames is not None:
        out["qnames"] = qnames
    return out


# ---------------------------------------------------------------- slot builder (RI1-RI9)

def rest_tiers(g, n: int) -> np.ndarray:
    extra = g.choice(4, n % 4, replace=False) if n % 4 else np.array([], int)
    return g.permutation(np.concatenate([np.repeat(np.arange(4), n // 4), extra]).astype(int))


def build_subject(dt: dict, master: int, ci: int, key: tuple, n_tasks: int, n_active: int, suf: str = "") -> list[dict]:
    n = 5 * n_tasks
    cls = dt["cls"]
    rest_pos = gen("rest_slot" + suf, master, (ci,) + key).integers(0, 5, n_tasks)
    is_rest = np.zeros(n, bool)
    is_rest[np.arange(n_tasks) * 5 + rest_pos] = True
    t_act = gen("f729_tier" + suf, master, (ci,) + key).permutation(np.repeat(np.arange(4), n_active // 4))
    g_act = gen("f729_gesture" + suf, master, (ci,) + key).permutation(np.repeat(cls, n_active // 4))
    t_rest = rest_tiers(gen("f729_rest_tier" + suf, master, (ci,) + key), n_tasks)
    g_int = gen("intent_option" + suf, master, (ci,) + key)
    g_map = gen("option_map" + suf, master, (ci,) + key)
    g_ord = gen("menu_order" + suf, master, (ci,) + key)
    g_emg = gen("emg_draw" + suf, master, (ci,) + key)
    g_tie = gen("tie" + suf, master, (ci,) + key)   # prereg 6.2 (main): exact top ties broken at random
    qn = dt.get("qnames", QNAME)
    queues = {}
    for c in [0] + list(cls):
        idx = np.where(dt["label"] == c)[0]
        idx = idx[np.argsort(dt["rank"][idx], kind="stable")]
        queues[int(c)] = list(idx[g_emg.permutation(len(idx))])
    slots = []
    ia = ir = 0
    for k in range(n):
        rest = bool(is_rest[k])
        if rest:
            tier_int, gest, intended = int(t_rest[ir]), 0, 4
            ir += 1
        else:
            tier_int, gest = int(t_act[ia]), int(g_act[ia])
            ia += 1
            cand = [i for i, o in enumerate(MENUS[tier_int]) if o[1] == tier_int]
            intended = int(cand[int(g_int.integers(len(cand)))])
        # RI3: gesture -> option map
        opt_of = {}
        if rest:
            perm = g_map.permutation(4)
            for i, c in enumerate(cls):
                opt_of[int(c)] = int(perm[i])
        else:
            perm = g_map.permutation(3)
            og = [int(c) for c in cls if c != gest]
            oo = [o for o in range(4) if o != intended]
            opt_of[gest] = intended
            for i, c in enumerate(og):
                opt_of[c] = oo[int(perm[i])]
        order = [int(x) for x in g_ord.permutation(4)]
        if not queues[gest]:
            raise SystemExit("IC2: EMG test supply exhausted")
        j = int(queues[gest].pop(0))
        p5 = dt["p5"][j]
        post = [0.0] * 5
        for pos, c in enumerate(cls):
            post[opt_of[int(c)]] = float(p5[1 + pos])
        post[4] = float(p5[0])
        called = bool(dt["called"][j])
        tie = False
        if called:
            top = max(post[:4])
            tied = [i for i in range(4) if post[i] == top]
            tie = len(tied) > 1
            actual = int(tied[int(g_tie.integers(len(tied)))]) if tie else tied[0]
        else:
            actual = -1
        wrong = called and (rest or actual != intended)
        tier = int(TIER_OF[tier_int, actual]) if called else tier_int
        s = float(post[actual]) if called else None
        margin = float(s - max(x for i, x in enumerate(post) if i != actual)) if called else None
        slots.append(dict(k=k, task=k // 5, step=k % 5, is_rest=rest, tier_int=tier_int, intended=intended,
                          gesture=gest, trial=int(j), rank=int(dt["rank"][j]), posterior=post,
                          q_intent=qn[int(dt["q"][j])], called=called, tie=tie, actual=actual, s=s, margin=margin,
                          wrong=bool(wrong), tier=tier, order=order, opt_of=[int(opt_of[int(c)]) for c in cls]))
    return slots


def fp_items(dt: dict, master: int, ci: int, j: int) -> list[dict]:
    """Prereg 6.2 D-fp items: every menu-gesture or rest trial of a K person gets a T2 intended menu."""
    cls = dt["cls"]
    g_int = gen("intent_option_cal_fp", master, (ci, j))
    g_map = gen("option_map_cal_fp", master, (ci, j))
    g_tie = gen("tie_cal_fp", master, (ci, j))
    out = []
    order = np.argsort(dt["rank"], kind="stable")
    for i in order:
        lab = int(dt["label"][i])
        rest = lab == 0
        if rest:
            intended = 4
            perm = g_map.permutation(4)
            opt_of = {int(c): int(perm[n]) for n, c in enumerate(cls)}
        else:
            intended = int(g_int.integers(2))   # T2 menu: options 0, 1 have tier 2
            perm = g_map.permutation(3)
            og = [int(c) for c in cls if c != lab]
            oo = [o for o in range(4) if o != intended]
            opt_of = {lab: intended}
            for n, c in enumerate(og):
                opt_of[c] = oo[int(perm[n])]
        post = [0.0] * 5
        for pos, c in enumerate(cls):
            post[opt_of[int(c)]] = float(dt["p5"][i][1 + pos])
        post[4] = float(dt["p5"][i][0])
        if not dt["called"][i]:
            continue
        top = max(post[:4])
        tied = [n for n in range(4) if post[n] == top]
        actual = int(tied[int(g_tie.integers(len(tied)))]) if len(tied) > 1 else tied[0]
        out.append(dict(s=float(post[actual]), wrong=bool(rest or actual != intended), tier=int(TIER_OF[2, actual])))
    return out


# ---------------------------------------------------------------- the layer of one (replicate, condition)

def pairing(master: int) -> tuple[np.ndarray, np.ndarray]:
    g = gen("pair", master)
    errp = g.permutation(16)
    emg = g.permutation(16)
    return errp, emg


def decoders(inp: dict, spec: dict | None = None) -> dict:
    """spec overrides the clean decoder (RS rows): keys T, tau, z_hi, kind ('P' or 'X')."""
    spec = spec or {}
    kind = spec.get("kind", "P")
    base = dict(inp["opP"] if kind == "P" else inp["opX"])  # RS6 changes only the R flags and tau (build_layer)
    for k in ("T", "tau", "z_hi"):
        if k in spec:
            base[k] = spec[k]
    return dict(kind=kind, op=base, R=inp["pR"] if kind == "P" else inp["xR"],
                K=inp["pK"] if kind == "P" else inp["xK"])


def build_layer(inp: dict, r: str, c: str, spec: dict | None = None, rule_rest_top: bool = False) -> dict:
    master, ci = MASTERS[r], CONDITIONS[c]
    ri = int(r[1:])
    errp, emg = pairing(master)
    subjects, cal, fp = [], [], []
    if c == "clean":
        dec = decoders(inp, spec)
        sp = inp["sp"]
        n_tasks, n_act = SHAPE["clean"]
        for v in range(16):
            u = sp["R"][16 * ri + int(emg[v])]
            if "rs6" in (spec or {}):
                g6 = spec["rs6"]
                dt = decide_trials(dec["R"][u], sp["menus"][f"r{u}"], dict(dec["op"], tau=g6["tau"]),
                                   q=g6["q"][u], qnames=g6["qnames"])
            else:
                dt = decide_trials(dec["R"][u], sp["menus"][f"r{u}"], dec["op"])
            if rule_rest_top:
                dt = rest_top(dt)
            subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"r{u}",
                                 test=build_subject(dt, master, ci, (v,), n_tasks, n_act)))
        nt, na = SHAPE["cal_clean"]
        for j, u in enumerate(sp["K"]):
            dt = decide_trials(dec["K"][u], sp["menus"][f"k{u}"], dec["op"])
            if rule_rest_top:
                dt = rest_top(dt)
            for x in build_subject(dt, master, ci, (j,), nt, na, "_cal"):
                x["j"] = j
                cal.append(x)
            for x in fp_items(dt, master, ci, j):
                x["j"] = j
                fp.append(x)
    else:
        spg, opG = inp["spg"], inp["opG"]
        n_tasks, n_act = SHAPE["drift"]
        for v in range(16):
            p = spg["R"][int(emg[v])]
            dt = decide_trials(inp["gR"][p]["day29"], spg["menus"][f"rg{p}"], opG)
            if rule_rest_top:
                dt = rest_top(dt)
            subjects.append(dict(v=v, errp_person=int(errp[v]), emg_person=f"rg{p}",
                                 test=build_subject(dt, master, ci, (v,), n_tasks, n_act)))
        nt, na = SHAPE["cal_drift"]
        for j, p in enumerate(spg["R"]):
            dt = decide_trials(inp["gR"][p]["day1"], spg["menus"][f"rg{p}"], opG)
            if rule_rest_top:
                dt = rest_top(dt)
            for x in build_subject(dt, master, ci, (j,), nt, na, "_cal"):
                x["j"] = j
                cal.append(x)
    return dict(card="F7.2.9", replicate=r, master=master, condition=c, subjects=subjects, cal=cal, fp=fp,
                decoder=(spec or {}).get("kind", "P") if c == "clean" else "X_G")


def rest_top(dt: dict) -> dict:
    """RS4: no call if p(rest) >= the top option (margin <= 0)."""
    d = dict(dt)
    top = dt["p5"][:, 1:].max(1)
    d["called"] = dt["called"] & (top > dt["p5"][:, 0])
    return d


def check_layer(lay: dict) -> dict:
    """IC1-IC3 (IC4 by rebuild in run.py, IC5 by code: this module opens no ErrP score)."""
    c = lay["condition"]
    nt, na = SHAPE[c]
    ok1 = ok2 = ok3 = True
    for sub in lay["subjects"]:
        t = sub["test"]
        ok1 &= len(t) == 5 * nt and sum(not x["is_rest"] for x in t) == na
        ok1 &= all(sum((not x["is_rest"]) and x["tier_int"] == tt for x in t) == na // 4 for tt in range(4))
        trials = [x["trial"] for x in t]
        ok2 &= len(set(trials)) == len(trials)
        for x in t:
            if x["called"]:
                a = x["actual"]
                ok3 &= x["posterior"][a] == max(x["posterior"][:4]) and x["wrong"] == (x["is_rest"] or a != x["intended"]) and x["q_intent"] == "good"
                ok3 &= x["tier"] == MENUS[x["tier_int"]][a][1]
            else:
                ok3 &= not x["wrong"] and x["actual"] == -1
    return dict(IC1=bool(ok1), IC2=bool(ok2), IC3=bool(ok3))


def layer_counts(lay: dict) -> dict:
    t = [x for s in lay["subjects"] for x in s["test"]]
    act = [x for x in t if not x["is_rest"]]
    rest = [x for x in t if x["is_rest"]]
    return dict(n_slot_total=len(t), active=len(act), no_action=len(rest), called_active=sum(x["called"] for x in act),
                wrong_active=sum(x["wrong"] for x in act), lost=sum(not x["called"] for x in act),
                lost_by_flag={q: sum((not x["called"]) and x["q_intent"] == q for x in act) for q in QNAME.values()},
                spurious=sum(x["called"] for x in rest), cal_slots=len(lay["cal"]), fp_items=len(lay["fp"]),
                wrong_per_v_max=max(sum(x["wrong"] for x in s["test"]) for s in lay["subjects"]),
                exact_top_ties=sum(x.get("tie", False) for x in t),
                M6_down_tier_wrong_calls=sum(x["wrong"] and x["tier"] < x["tier_int"] for x in act),
                M6_up_or_same_tier_wrong_calls=sum(x["wrong"] and x["tier"] >= x["tier_int"] for x in act),
                M6_spurious_by_tier={str(tt): sum(x["called"] and x["tier"] == tt for x in rest) for tt in range(4)})


# ---------------------------------------------------------------- RS6: the input checks of the emg-gates card

def rs6_inputs(inp: dict, log=print) -> dict:
    """F6.2.10 rail rule + plausibility gate (V0 tau) on P for the R people, from that card's frozen files.
    Every file is hash-checked against amendment A1 of freeze.json. Flags by eg_feat.new_flags (by path, unchanged);
    the per-person span features are that card's own outputs. The R trials must equal scored_p_R exactly."""
    from rt_common import GATES_DIR, GATES_OUT, load_by_path
    a1 = [a for a in freeze().get("amendments", []) if a.get("id") == "A1"]
    if not a1:
        raise SystemExit("RS6: amendment A1 missing")
    pins = a1[0]["pins"]
    fe = load_by_path("rt_eg_feat", GATES_DIR / "eg_feat.py", pins["experiments/2026-12-24-firewall-emg-gates/eg_feat.py"])
    if sha256_file(GATES_OUT / "ops_epn.pkl") != pins["derived/ops_epn.pkl"]:
        raise SystemExit("RS6: ops_epn.pkl hash differs from A1")
    with open(GATES_OUT / "ops_epn.pkl", "rb") as f:
        ops = pickle.load(f)
    ops = ops.get("epn", ops) if isinstance(ops, dict) and "epn" in ops else ops
    tau = float(ops["P"]["tau_v0"])
    q = {}
    for u in inp["sp"]["R"]:
        name = f"derived/epn/R_{u}.pkl"
        path = GATES_OUT / "epn" / f"R_{u}.pkl"
        if sha256_file(path) != pins[name]:
            raise SystemExit(f"RS6: {name} hash differs from A1")
        with open(path, "rb") as f:
            s = pickle.load(f)["P"]
        ref = inp["pR"][u]
        for k in ("trials", "rank", "label", "miss", "fr"):
            if not np.array_equal(s[k], ref[k]):
                raise SystemExit(f"RS6: gate features of an R person differ from scored_p_R ({k})")
        if np.abs(s["Z"] - ref["Z"]).max() > 0:
            raise SystemExit("RS6: gate logits differ from scored_p_R")
        q[u] = fe.new_flags(s["miss"], s["fr"], s["rf"], s["pf"], ops["rail"], ops["plaus"], ops["theta"])
    allq = np.concatenate(list(q.values()))
    log(f"RS6 inputs: 80 R people hash-checked; tau_v0 {tau}; flag counts {np.bincount(allq, minlength=5).tolist()}; "
        f"T_P frozen (F6.2.8) {inp['opP']['T']!r} vs emg-gates refit T_P {float(ops['P']['T'])!r}")
    return dict(q=q, tau=tau, qnames=dict(enumerate(fe.FLAG_NAMES)))
