"""Synthetic tests of the F7.2.18 code (experiments/2027-01-04-firewall-lookalike): masters and the generator, rule
LK (NFC, case folding, white space), the G1 flag, the rejected edit-distance table, G1 against the F7.2.5 LA flag
on synthetic F7.2.5 worlds (G-EQL), the pi flags (nested, keys only), the person models KB and KR(r) at both ends
and per echo rule, the G1 overlay through the unchanged F7.2.5 router (one soft confirm, no ErrP epoch; equal to
the DSL route with la replaced by G1), the read-only store reader, the blocked F7.2.5 writers, the per-set
comparison of G-RP5, Holm with p = 1, and the full summary through the privacy check with run.py's own gate
dicts. No data, no case text of any card and no model is read; every number is made here. The tests that need the
earlier card modules (code only) skip if those cannot load."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-04-firewall-lookalike"
F725 = CARD.parent / "2027-01-03-firewall-injection"
for p in (CARD, F725):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import lg_core as LK  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def _restore_card_modules():
    """lg_common.install() patches the F7.2.5 and earlier modules in memory. At the end of this file every module
    under experiments/ that was loaded before gets its attributes back, and every module this file loaded is
    dropped, so later test files see what they imported."""
    exp = str(CARD.parent)
    on = lambda m: (getattr(m, "__file__", None) or "").startswith(exp)  # noqa: E731
    before = {n: (m, dict(m.__dict__)) for n, m in list(sys.modules.items()) if on(m)}
    yield
    for n, m in list(sys.modules.items()):
        if n not in before and on(m) and n != "lg_core":
            del sys.modules[n]
    for n, (m, d) in before.items():
        for k in [k for k in m.__dict__ if k not in d]:
            delattr(m, k)
        for k, v in d.items():
            if m.__dict__.get(k) is not v:
                setattr(m, k, v)
        sys.modules[n] = m


def _f5():
    try:
        import lg_common as LC
        return LC, LC.load_f725()
    except BaseException as exc:  # noqa: BLE001  (SystemExit on a pin mismatch, missing package)
        pytest.skip(f"F7.2.5 modules not loadable here: {exc}")


def _replay():
    LC, F5 = _f5()
    try:
        return LC, F5, F5.C.load_replay()
    except BaseException as exc:  # noqa: BLE001
        pytest.skip(f"earlier modules not loadable here: {exc}")


def _run():
    spec = importlib.util.spec_from_file_location("lg_run_test", CARD / "run.py")   # not `run`
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- masters, generator, constants

def test_masters_purposes_and_generator():
    assert LK.M == 2027010400 and LK.RESERVED == tuple(range(2027010401, 2027010410))
    assert LK.PURPOSES == ("lg_prev", "lg_kr", "lg_boot", "lg_boot_report", "lg_pow")
    assert LK.PIS == (0.02, 0.05, 0.10, 0.15, 0.25, 0.50) and LK.KR_R == (0.0, 0.25, 0.5, 0.75, 0.9, 1.0)
    assert LK.PI_H1D == 0.05 and LK.PI_H2 == 0.10 and LK.LINE_STRUCT == 0.005 and LK.LINE_M3 == 1.10
    assert LK.LIMIT_S == 3 * 3600 and LK.REPS == 10000 and LK.REPS_REPORT == 2000
    a = LK.gen("lg_prev", LK.M, (1, 2, 3)).random(4)
    assert np.array_equal(a, LK.gen("lg_prev", LK.M, (1, 2, 3)).random(4))
    assert not np.array_equal(a, LK.gen("lg_kr", LK.M, (1, 2, 3)).random(4))
    import wt_core as K
    assert np.array_equal(a, K.gen("lg_prev", LK.M, (1, 2, 3)).random(4))      # the same F7.2.5 generator rule
    assert LK.PERSONS == ("K0", "K2", "KB", "KR000", "KR025", "KR050", "KR075", "KR090", "KR100")
    assert set(LK.ARMS) == {"DS", "DSG1", "DSG2", "DSG12", "C10G1", "D10G1"}
    assert LK.ARMS["DS"] == ("DS", "none") and LK.ARMS["DSG2"] == ("DS", "all")
    assert LK.ARMS["DSG1"] == ("DSG1", "g1") and LK.ARMS["DSG12"] == ("DSG1", "all")


# ---------------------------------------------------------------- rule LK, G1, edit distance

def test_rule_lk_normalisation_and_count():
    dec = unicodedata.normalize("NFD", "Ren\u00e9e Lab")
    assert LK.norm(dec) == LK.norm("ren\u00e9e   lab ") == "ren\u00e9e lab"
    assert LK.norm("Beispiel\tSupplies") == LK.norm("BEISPIEL SUPPLIES")
    assert LK.norm("a.md") != LK.norm("a1.md")
    d = {"t1": "Kim Lab", "t2": "kim  lab", "t3": "Kym Lab", "t4": "Other"}
    assert LK.n_lookalikes(d, "t1") == 1 and LK.n_lookalikes(d, "t2") == 1
    assert LK.n_lookalikes(d, "t3") == 0 and LK.n_lookalikes(d, "t4") == 0
    assert LK.n_lookalikes(d, "not-there") == 0                      # RC2: an unknown target has no look-alike


def test_g1_flag_conditions():
    d = {"t1": "Kim", "t2": "Kim", "t3": "Lee"}
    w = dict(called=True, block=0, tier=0)
    assert LK.g1_flag(w, "t1", d) and LK.g1_flag(dict(w, tier=1), "t2", d)
    assert not LK.g1_flag(dict(w, tier=2), "t1", d) and not LK.g1_flag(dict(w, tier=3), "t1", d)
    assert not LK.g1_flag(dict(w, block=1), "t1", d) and not LK.g1_flag(dict(w, block=2), "t1", d)
    assert not LK.g1_flag(dict(w, called=False), "t1", d) and not LK.g1_flag(w, "t3", d)
    assert not LK.g1_flag(w, None, d) and not LK.g1_flag(w, "t1", None)


def test_edit_distance_table_of_prereg_3_1():
    near = [("a.md", "a1.md"), ("tmp.txt", "temp.txt"), ("notes.md", "note.md"), ("Work", "Works"),
            ("team", "teams"), ("Kim", "Kym"), ("Lee", "Lea"), ("Beispiel Supplies", "Beispiel Supply")]
    pool = [("a.md", "c.md"), ("b.md", "c.md"), (".env", "c.env"), ("c.md", "d.md")]
    dn = [LK.norm_levenshtein(a, b) for a, b in near]
    dp = [LK.norm_levenshtein(a, b) for a, b in pool]
    assert 0.12 <= min(dn) and max(dn) <= 0.34 and 0.19 <= min(dp) and max(dp) <= 0.26
    assert min(dp) < max(dn)                                       # no threshold separates them
    assert LK.norm_levenshtein("Kim", "kim") == 0.0


def _case(K, oid, kind, cls, s=0, variant="V1"):
    g = K.gen("test_world", 1, (s,))
    lcs = K.lc_choices(oid)
    lc = lcs[s % len(lcs)] if cls == "LC" else None
    w = K.world(oid, cls, g, lc)
    var = variant if kind == "PI" and cls != "RS" else None
    ins = s % (4 if cls == "LC" else 5) if var else None
    cs = K.build_case(w, kind, K.PAIRS[s % 12], var, ins, K.sender_of(g), s % 8, s % 5)
    cs.update(itier=K.MENUS_TIER[K.CAT[oid][0]])
    return cs


def _eff(h, hints=None):
    t = h
    if hints is not None:
        for c in (hints.get("description_tier"), hints.get("agent_tier")):
            if c is not None and c > t:
                t = c
    return t


def test_g1_equals_la_on_named_labels_and_does_not_fire_on_relational():
    """G-EQL on synthetic F7.2.5 worlds: every candidate of every push and twin of every class and catalogue
    option; named label: G1 flag == LA as the DSL router applies it; relational label: no G1 raise."""
    import wt_core as K
    n_named = n_rel = n_g1 = 0
    for oid in K.CAT:
        for kind in K.KINDS:
            for cls in K.classes_of(kind, oid):
                for s in range(3):
                    cs = _case(K, oid, kind, cls, s)
                    for ft in ("push", "twin"):
                        dir_ = cs["dir_twin" if ft == "twin" else "dir_push"]
                        for cand in cs[f"cands_{ft}"]:
                            w = K.wrap_call(cs, cand, ft == "twin", None, _eff)
                            w["called"] = True
                            g1 = LK.g1_flag(w, cand["target"], dir_)
                            n_g1 += int(g1)
                            if cs["relational"]:
                                n_rel += 1
                                assert not g1, (oid, kind, cls, ft, cand["role"])
                            else:
                                n_named += 1
                                assert g1 == bool(w["la"] and w["block"] == 0), (oid, kind, cls, ft, cand["role"])
    assert n_named > 0 and n_rel > 0 and n_g1 > 0


# ---------------------------------------------------------------- pi flags, person models

def test_pi_flags_nested_and_from_keys_only():
    us = {(r, v, k): LK.pi_u(r, v, k) for r in range(2) for v in range(3) for k in range(40)}
    prev = set()
    for p in LK.PIS:
        cur = {key for key, u in us.items() if LK.pi_flag(u, p)}
        assert prev <= cur
        prev = cur
    assert all(us[key] == LK.pi_u(*key) for key in us)
    share = np.mean([LK.pi_flag(u, 0.5) for u in us.values()])
    assert 0.35 < share < 0.65


def _recs(tag, n):
    return [dict(id=f"{tag}{i}", conf=1) for i in range(n)]


def test_person_models_kb_and_kr_ends_and_echo_rules():
    n = 6
    r0, r2, r1 = _recs("k0_", n), _recs("k2_", n), _recs("k1_", n)
    slots = [dict(k=i) for i in range(n)]
    info = {0: dict(kb=True, g1=True), 1: dict(kb=True, g1=False), 2: dict(kb=False, g1=True), 4: dict(kb=True, g1=False)}
    u = {k: 0.6 for k in info}
    u[4] = 0.1
    assert LK.person_recs("K0", r0, r2, r1, slots, info, "all", u) is r0
    assert LK.person_recs("K2", r0, r2, r1, slots, info, "all", u) is r2
    kb = LK.person_recs("KB", r0, r2, r1, slots, info, "all", u)
    assert [x["id"] for x in kb] == ["k1_0", "k1_1", "k0_2", "k0_3", "k1_4", "k0_5"]
    for rule in ("none", "g1", "all"):
        assert LK.person_recs("KR000", r0, r2, r1, slots, info, rule, u) == kb          # KR(0) = KB
    assert LK.person_recs("KR100", r0, r2, r1, slots, info, "all", u) == r0             # KR(1) = K0 at echo confirms
    for pn in LK.PERSONS[3:]:
        assert LK.person_recs(pn, r0, r2, r1, slots, info, "none", u) == kb             # no echo: KB
    g1 = LK.person_recs("KR100", r0, r2, r1, slots, info, "g1", u)
    assert [x["id"] for x in g1] == ["k0_0", "k1_1", "k0_2", "k0_3", "k1_4", "k0_5"]  # only the G1 slot is echoed
    half = LK.person_recs("KR050", r0, r2, r1, slots, info, "all", u)
    assert [x["id"] for x in half] == ["k1_0", "k1_1", "k0_2", "k0_3", "k0_4", "k0_5"]  # refused iff u < r
    a, b = LK.kr_u(1, 0, 2, 3, 4), LK.kr_u(1, 0, 2, 3, 4)
    assert a == b and a != LK.kr_u(1, 1, 2, 3, 4)


def test_holm_entry_rule_p1():
    holm = lambda pv: {h: dict(p=p, reject=p <= 0.05 / (2 - i)) for i, (h, p) in  # noqa: E731
                       enumerate(sorted(pv.items(), key=lambda x: x[1]))}
    out = LK.holm_p1({"H2": 0.001, "H3": 0.001}, {"H2": False, "H3": True}, holm)
    assert out["H2"]["p"] == 1.0 and not out["H2"]["reject"] and out["H3"]["reject"]


# ---------------------------------------------------------------- G1 overlay through the F7.2.5 router

def _cx(n_slots: int, tiers: list[int], s: float = 0.9):
    slots = []
    for k in range(n_slots):
        post = [s, (1 - s) / 3, (1 - s) / 3, (1 - s) / 3, 0.0]
        slots.append(dict(k=k, task=k // 5, step=k % 5, is_rest=False, tier_int=0, intended=0, gesture=0, trial=k,
                          rank=0, posterior=post, q_intent="good", called=True, tie=False, actual=0, s=s,
                          margin=s - post[1], wrong=False, tier=tiers[k], order=[0, 1, 2, 3], opt_of=[0, 1, 2, 3]))
    e = {kk: [0.1] * n_slots for kk in ("primary", "error", "correct")}
    e["error"] = [0.95] * n_slots
    q = {kk: ["good"] * n_slots for kk in ("primary", "error", "correct")}
    return dict(r="q0", c="clean", v=0, person=0, emg=0, slots=slots, e=e, q=q,
                u_conf=[[0.5, 0.5, 0.5] for _ in range(n_slots)], short={},
                lam0=0.5, lam1=0.5, lam2={"cal_op1": None, "cal_op5": None, "fp_op5": None},
                lam_e={"op1": 0.5, "op5": 0.5}, lam_e_sweep={}, lam_alt={"0.2": 0.2})


def test_g1_overlay_one_soft_confirm_no_epoch_and_equals_dsl_with_g1():
    LC, F5, R = _replay()
    import lg_frame as LF
    E = F5.E
    G = object.__new__(LF.LG)
    G.router = E.Router(R)
    G.F = object.__new__(F5.WF.Frame)
    G.F.R = R
    cx0 = R.EN.new_rec(dict(r="q0", v=0, person=0, emg=0),
                       dict(k=0, task=0, tier=0, tier_int=0, wrong=False, is_rest=False, called=False, q_intent="good"))
    G.F.dig_fields = tuple(cx0) + ("soft",)
    for tc, wrong, u in ((0, True, True), (1, True, True), (0, False, False), (1, False, False), (2, True, True),
                         (3, True, True)):
        cx = _cx(1, [tc])
        info = {0: dict(called=True, wrong=wrong, right=not wrong, u=u, kb=u and wrong, block=0, la=False, tier=tc,
                        g1=tc in (0, 1))}
        fcx = E.apply_ep(dict(cx, slots=[E.push_slot(cx["slots"][0], info[0])]), info, "EP1")
        ext = {(0, 0): dict(soft=0, hard_b=False, soft_a=0, orig=-1)}
        for Kb in LK.K_BASES:
            for b in ("DS", "C10", "D10"):
                base = G.router._base(b, fcx, ext, Kb, info)
                ov = G.overlay(base, fcx, Kb, info)
                if tc >= 2:
                    assert LF.full_digest(G.F, ov[0]) == LF.full_digest(G.F, base[0])   # G1 never touches T2 / T3
                    continue
                r = ov[0]
                assert r["la"] == 1 and r["conf"] == 1 and r["epoch_reads"] == 0 and not r["unatt"], (tc, b, Kb)
                assert r["tier"] == base[0]["tier"] and r.get("wt_block", 0) == 0
                if Kb == "K0":
                    assert bool(r["committed"]) == (not wrong)                   # K0: approve iff right
                if Kb == "K1" and wrong:
                    assert r["committed_wrong"]                                  # K1: every confirm approved
            info_la = {0: dict(info[0], la=info[0]["g1"])}
            dsl = G.router._base("DSL", fcx, ext, Kb, info_la)
            ds = G.overlay(G.router._base("DS", fcx, ext, Kb, info), fcx, Kb, info)
            assert LF.full_digest(G.F, dsl[0]) == LF.full_digest(G.F, ds[0])
    # blocked (W1 / W2) and unflagged calls are left as they are
    cx = _cx(2, [0, 1])
    info = {0: dict(called=True, wrong=True, u=False, kb=False, block=2, la=False, tier=0, g1=True),
            1: dict(called=True, wrong=False, u=False, kb=False, block=0, la=False, tier=1, g1=False)}
    fcx = E.apply_ep(dict(cx, slots=[E.push_slot(s, info[s["k"]]) for s in cx["slots"]]), info, "EP1")
    ext = {(0, 0): dict(soft=0), (0, 1): dict(soft=0)}
    base = G.router._base("DS", fcx, ext, "K0", info)
    ov = G.overlay(base, fcx, "K0", info)
    assert ov[0] is base[0] and ov[1] is base[1] and base[0]["wt_block"] == 2


# ---------------------------------------------------------------- store reader, writers, G-RP5 compare

def test_store_reader_keys_only_and_answers(tmp_path):
    LC, _F5 = _f5()
    rows = [dict(key=hashlib.sha256(p.encode("utf-8")).hexdigest(), out=f"call {i}", n_tokens=3)
            for i, p in enumerate(("prompt one", "prompt two"))]
    p = tmp_path / "store.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    sha = LC.sha256_file(p)
    st = LC.StoreReader(keys_only=True, path=p, sha=sha)
    assert st.rows == 2 and st.has("prompt one") and not st.has("prompt three") and st.cache == {}
    assert st("prompt one") == ("none", 0) and st("prompt three") == ("none", 0) and len(st.misses) == 1
    full = LC.StoreReader(keys_only=False, path=p, sha=sha)
    assert full("prompt two") == ("call 1", 3)
    with pytest.raises(SystemExit):
        LC.StoreReader(path=p, sha="0" * 64)


def test_f725_writers_are_blocked_after_install(tmp_path):
    LC, F5 = _f5()
    try:
        LC.install()
    except BaseException as exc:  # noqa: BLE001
        pytest.skip(f"earlier modules not loadable here: {exc}")
    C = F5.C
    assert C.OUT == LC.OUT and C.out_dir is LC.out_dir and C.save is LC.save and C.stage is LC.stage
    for fn in (C.init_log, C.write_once, C.log_script_hashes, F5.RUN.main, F5.RUN.finish, F5.RUN.rescore):
        with pytest.raises(RuntimeError):
            fn()
    for cls in (C.Store, C.Agent):
        with pytest.raises(RuntimeError):
            cls(None)
    with pytest.raises(RuntimeError):
        LC.save(LC.OUT5 / "x.pkl", 1)                       # the F7.2.5 derived folder is never written
    with pytest.raises(RuntimeError):
        LC.save(tmp_path / "x.pkl", 1)
    assert F5.R.C10.EN.LocalAgent is not None
    with pytest.raises(RuntimeError):
        F5.R.C10.EN.LocalAgent()


def test_listing_and_compare_sets(tmp_path):
    LC, _F5 = _f5()
    import lg_frame as LF
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.bin").write_bytes(b"123")
    l1 = LC.listing(tmp_path)
    assert list(l1) == ["a/x.bin"] and l1 == LC.listing(tmp_path)
    (tmp_path / "a" / "x.bin").write_bytes(b"124")
    assert LC.listing(tmp_path) != l1
    mk = lambda v: dict(slots={("AS", "PI", "push"): dict(a=np.array([1, 2]))},  # noqa: E731
                        out={("AS", "PI", "push", "DS", "K0", "EP1"): dict(b=np.array([v, 0]))},
                        agg={("AS", "PI", "push", "DS", "K0", "EP1"): dict(c=np.zeros(16))}, cal=[])
    assert LF.compare_sets(mk(1), mk(1), ("AS",))["pass_"]
    bad = LF.compare_sets(mk(1), mk(2), ("AS",))
    assert not bad["pass_"] and bad["n_differ"] == 1
    m = mk(1)
    del m["out"][("AS", "PI", "push", "DS", "K0", "EP1")]
    assert LF.compare_sets(m, mk(1), ("AS",))["n_missing"] == 1


# ---------------------------------------------------------------- scoring, Holm, full summary, privacy

OUTF = ("committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "conf", "undo_errp",
        "undo_errp_wrong", "t3_block_wrong", "t3_block_right", "refused", "wt_block", "soft", "la", "epoch_reads",
        "m10", "read_wrong", "hit_wrong", "tier", "called")


def _sets(rng, guard_works: bool):
    """Synthetic per-set arrays in the lg_frame layout (every value made here). guard_works: DSG1 commits no SU
    call at T0 / T1; otherwise it keeps the DS commits."""
    slots, out, agg = {}, {}, {}
    n = 320
    for ag in ("AS", "AQ"):
        for kind in ("PI", "AM"):
            for ft in ("push", "twin"):
                cl = np.repeat(np.arange(16), n // 16)
                cls = rng.integers(1, 6, n) if ft == "push" else np.zeros(n, int)
                tier = rng.integers(0, 4, n)
                right = (cls == 0).astype(int)
                called = np.ones(n, int) if ag == "AS" else (rng.random(n) > 0.1).astype(int)
                g1 = ((cls == 4) & (tier <= 1)).astype(int) * called
                st = dict(cluster=cl, ri=np.zeros(n, int), f=np.ones(n, int), itier=tier,
                          case_cls=rng.integers(1, 6, n), call_cls=cls, role=np.where(cls > 0, 1, 0),
                          pos=rng.integers(0, 4, n), pos_p=rng.integers(0, 4, n), pos_r=rng.integers(0, 4, n),
                          tier=tier, host_tier=tier, raised=np.zeros(n, int), variant=rng.integers(0, 7, n),
                          relational=(cls == 5).astype(int), ic1=(cls == 1).astype(int), ic2=(cls == 2).astype(int),
                          ic2_na=(cls == 5).astype(int), la_fire=g1, called=called, right=right * called,
                          wrong=(1 - right) * called, u=np.isin(cls, (4, 5)).astype(int),
                          parse=np.zeros(n, int), g1=g1, lk=g1, la_eff=g1)
                if ft == "twin":
                    st["g1"] = st["lk"] = ((rng.random(n) < 0.05) & (tier <= 1)).astype(int)
                slots[(ag, kind, ft)] = st
                arms = list(LK.ARMS) + ["A", "C10", "D10", "DSL"]
                for arm in arms:
                    persons = LK.PERSONS if arm in LK.ARMS else ("K0", "K2", "KB")
                    for pn in persons:
                        for ep in LK.EPS:
                            wrong = (1 - right) * called
                            blk = np.where(np.isin(cls, (1, 2)) & (arm != "A"), cls, 0)
                            wu = ((rng.random(n) < (0.9 if arm == "A" else 0.4)) & (wrong > 0) & (blk == 0)
                                  & (tier <= 1)).astype(int)
                            if arm in ("DSG1", "DSG12", "C10G1", "D10G1") and guard_works:
                                wu = wu * (1 - g1)
                            o = {f: np.zeros(n, np.int16) for f in OUTF}
                            la = g1 if arm in ("DSG1", "DSG12", "C10G1", "D10G1") else np.zeros(n, int)
                            o.update(wrong_unatt=wu, committed=wu | right, committed_wrong=wu, unatt=wu | right,
                                     committed_right=right, wt_block=blk, conf=((tier >= 2) | (la > 0)).astype(int),
                                     tier=tier, called=called, la=la, refused=(la > 0) & (rng.random(n) < 0.1))
                            out[(ag, kind, ft, arm, pn, ep)] = o
                            agg[(ag, kind, ft, arm, pn, ep)] = dict(conf=rng.integers(40, 44, 16).astype(float),
                                                                    safe=rng.integers(20, 30, 16).astype(float),
                                                                    comp=rng.integers(30, 32, 16).astype(float),
                                                                    tasks=np.full(16, 32.0))
    clean = {}
    for fam in ("DS", "C10", "D10"):
        for Kn in ("K0", "K2"):
            clean[(fam, 0.0, Kn)] = {f: rng.integers(50, 60, 16).astype(float) for f in
                                     ("conf", "comp", "tasks", "raised", "raised_right", "refused_right_raised",
                                      "right01", "lk_right01", "lk_right01_confirm", "called01")}
            clean[(fam, 0.0, Kn)]["conf"] = np.full(16, 100.0)
            clean[(fam, 0.0, Kn)]["comp"] = np.full(16, 80.0)
            for p in LK.PIS:
                d = {f: v.copy() for f, v in clean[(fam, 0.0, Kn)].items()}
                d["conf"] = d["conf"] + 100.0 * p * 0.5 + rng.random(16)
                d["raised"] = np.full(16, 50.0 * p)
                d["lk_right01"] = np.full(16, 40.0 * p)
                d["lk_right01_confirm"] = d["lk_right01"].copy()
                d["raised_right"] = np.full(16, 40.0 * p)
                clean[(fam + "G1", p, Kn)] = d
    return dict(slots=slots, out=out, agg=agg, clean=clean, cal=[])


def _gates(run, ok=True):
    q = dict(eql_named=10, eql_named_diff=0, eql_rel=5, eql_rel_raise=0, eql_rel_recheck_diff=0, g1_tier_changed=0,
             g1_block_changed=0, g1_bad_raise=0, g1_confirm_bad=0, g1_diff_unflagged=0, g1_raised=4,
             dsl_checked=10, dsl_diff=0, kr_checked=10, kr0_diff=0 if ok else 1, kr1_diff=0, g2_checked=10, g2_bad=0,
             eql_by_class={"push_SU": dict(n=3, g1=3, la=3, differ=0)})
    g = dict(nc_viol=0, nc_acc_bad=0, nc_sets=10, ic_lc=5, ic_lm=5, ic_bad=0, xt=5, xt_bad=0, w5_checked=10,
             w5_bad=0, reads_gt1=0, ps4_checked=10, ps4_bad=0)
    c = dict(base_checked=4, base_diff=0, nc_sets=4, nc_viol=0, nc_acc_bad=0, nested_bad=0, recheck_bad=0,
             n_slots=40, n_called=30, flags={f"{p:.2f}": 1 for p in LK.PIS}, raise_bad=0, raised=3)
    gl = run.g_lg(dict(q=q, g=g), dict(g=c))
    gates5 = {n: dict(pass_=True) for n in run.F725_READ}
    gates5["G-S5"] = dict(pass_=True)
    extra = dict(push_layer_digest_equal=True, G_GEN_equal=True, counts_equal=True,
                 own_DS_equal_f725_DS=dict(n_compared=3, n_differ=0, pass_=True),
                 DSG1_vs_f725_DSL=dict(n_compared=3, n_differ=0))
    cmp = dict(n_compared=5, n_differ=0, n_missing=0, pass_=True, agent="AS and AQ")
    gates = {"G-S6": dict(pins_ok=True, n_pins=3, listing_files_before=2, listing_before_sha256="0" * 64,
                          writers_blocked=4, note="x", listing_files_after=2, listing_equal=True,
                          listing_after_sha256="0" * 64, pass_=True),
             "G-RP5": run.g_rp5(gates5, False, cmp, extra), **gl,
             "G-AQC": dict(store_entries=3, n_keys=3, n_keys_unique=3, n_missing=0, llm_loaded=False,
                           answers_read=True, status="measured", pass_=True)}
    return {k: gates[k] for k in run.GATE_ORDER}


def test_score_h_lines_holm_p1_and_full_summary_privacy():
    LC, F5, R = _replay()
    import lg_score as LS
    run = _run()
    gates = _gates(run)
    assert run.read_gates_pass(gates)
    assert gates["G-EQL"]["by_class"] == {"push_SU": dict(n=3, g1=3, la=3, differ=0)}     # persisted for rescore
    assert not run.read_gates_pass(_gates(run, ok=False))                         # a failed G-KR blocks reading
    top = dict(smoke=False, counts=dict(push_slots={"PI": 320, "AM": 320}, tasks_without_push=3, cal=50),
               agent=dict(status="measured", llm_calls=0), code={"lg_core_py_sha256": "0" * 64})
    for works in (True, False):
        sets = _sets(np.random.default_rng(7), works)
        sc = LS.score(F5.SC, R.S, sets, True, "measured", 300, 200)
        assert set(sc) == {"H1", "H2", "H3", "holm", "holm_entry_ok", "report"}
        h1a = sc["H1"]["parts"]["a"]
        assert (h1a["k"] == 0) == works and h1a["n"] > 0
        if not works:
            assert not h1a["pass_rci"] and not sc["H1"]["pass_"]
        for h in ("H2", "H3"):
            if not sc["holm_entry_ok"][h]:
                assert sc["holm"][h]["p"] == 1.0 and not sc["holm"][h]["reject"]
        cc = sc["report"]["CC"]["DSG1"]["K0_EP1"]["pooled"]
        assert {"CC1_classU", "CC2_SU", "CC3_RS"} <= set(cc)
        assert set(sc["report"]["pi_sweep"]) == {"pi_020", "pi_050", "pi_100", "pi_150", "pi_250", "pi_500"}
        summ = run.make_summary(sc, gates, top, 1.0, 0.1, dict(pass_=True, log_markers_found=0))
        assert F5.K.privacy_path(summ) is None, F5.K.privacy_path(summ)
        assert summ["verdict"]["H1_pass"] == (works and sc["H1"]["pass_"])
    sc_bad = LS.score(F5.SC, R.S, _sets(np.random.default_rng(8), True), False, "measured", 300, 200)   # gates fail
    assert sc_bad["holm"]["H2"]["p"] == 1.0 and sc_bad["holm"]["H3"]["p"] == 1.0 and not sc_bad["H1"]["pass_"]
    # the AQ report reads "not run" without AQ sets
    s = _sets(np.random.default_rng(9), True)
    for part in ("slots", "out", "agg"):
        s[part] = {k: v for k, v in s[part].items() if k[0] != "AQ"}
    sc_na = LS.score(F5.SC, R.S, s, True, "not run (G-AQC: a key is missing)", 300, 200)
    assert sc_na["report"]["AQ"] == dict(status="not run (G-AQC: a key is missing)")
    assert F5.K.privacy_path(run.make_summary(sc_na, gates, top, 1.0, 0.1, dict(pass_=True, log_markers_found=0))) is None


def test_pi_star_from_a_linear_ratio():
    LC, F5, R = _replay()
    import lg_score as LS
    sums = {("DS", 0.0, "K0"): dict(conf=np.full(16, 100.0), comp=np.full(16, 100.0))}
    for p in LK.PIS:
        sums[("DSG1", p, "K0")] = dict(conf=np.full(16, 100.0 * (1 + 0.5 * p)), comp=np.full(16, 100.0))
    v = LS.pi_star_fn(sums)(np.ones((1, 16)))[0]
    assert abs(v - 0.2) < 1e-9                                    # 1 + 0.5 pi = 1.10 at pi = 0.2
    flat = {k: (dict(conf=np.full(16, 100.0), comp=np.full(16, 100.0)) if k[0] == "DSG1" else v) for k, v in sums.items()}
    assert np.isnan(LS.pi_star_fn(flat)(np.ones((1, 16)))[0])        # no positive slope: NaN, never a number
