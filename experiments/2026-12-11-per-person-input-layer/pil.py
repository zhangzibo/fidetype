r"""P19-06 (EXPLORATORY): a per-person input layer on the frozen T15 base decoder, fitted on 5 % of T12 data.

Our own code, Apache-2.0. CPU only (one thread per process). See plan.md in this folder.

Subcommands (repo root; torch venv; set HIP_VISIBLE_DEVICES=-1, CUDA_VISIBLE_DEVICES=-1, OMP_NUM_THREADS=1)::

    python -I pil.py select                      # draw the 5 % fit set (seed 0) -> <out>/fit_set.json
    python -I pil.py check                       # fast forward vs torch model; gradient check; timing
    python -I pil.py fit <variant>               # variant = layer | shuffled ; checkpoints every epoch, resumes
    python -I pil.py decode <variant> <a> <b>    # variant = none | layer | shuffled ; sessions a..b-1 (0-based)
    python -I pil.py score <variant>             # variant = none | layer | shuffled | own (the T12 decoder)
    python -I pil.py report                      # aggregates -> results/summary.json (no text)

Reads (read only): <bci-data>/derived/2026-11-13-confirmatory-t12-v2 (T12 features, texts, T12 decoder log-probs),
<bci-data>/derived/p15-49/base/final.pt (E2 base decoder, hash-checked), <bci-data>/derived/p15-cg/guard (frozen
guard, hash-checked). Writes only <bci-data>/derived/2026-12-11-per-person-input-layer and results/summary.json.
"""
from __future__ import annotations

import os
import sys

for _v in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[_v] = "-1"
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"

import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from runpy import run_path as _run_path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "2026-12-04-commit-guard-v2"))
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

import cg2  # noqa: E402

torch.set_num_threads(1)  # train.py (imported by e2) sets 4 threads on import
E = cg2.E
M = E.M
OUT = cg2.bci_data() / "derived" / "2026-12-11-per-person-input-layer"
T12D = cg2.bci_data() / "derived" / "2026-11-13-confirmatory-t12-v2"
SLOT = 8          # unused day-layer slot of the base decoder; holds the T12 input layer
SRC_DAY = 7       # last base day layer (the "no input layer" baseline copies it, as the earlier T15 decodes did)
PER_SESSION = 20  # 24 x 20 = 480 fit items = 4.97 % of the 9,660 labelled T12 trials
N_STOP = 48       # of the 480: early-stopping items (CTC loss only)
FIT = dict(lr=1e-3, batch=16, max_epochs=40, patience=5, seed=0)
CFG = cg2.merged_config()


_replace = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["replace"]  # Windows retry


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def texts():
    return json.loads((T12D / "texts.json").read_text(encoding="utf-8"))


class T12:
    """T12 items of the confirmatory-t12-v2 derived folder (read only)."""

    def __init__(self):
        self.t = texts()
        self.names = sorted(self.t)
        self._z = {}

    def z(self, j):
        if j not in self._z:
            self._z = {j: np.load(T12D / f"{self.names[j]}.npz")}  # keep one session open (memory)
        return self._z[j]

    def item(self, j, part, i):
        z = self.z(j)
        X = z[f"{part}_X{i}"].astype(np.float32)
        return {"key": f"{self.names[j]}|{part}|{i}", "j": j, "part": part, "i": i, "X": X, "n_bins": X.shape[0],
                "ph": z[f"{part}_ph{i}"].astype(np.int64), "known": bool(z[f"{part}_known"][i]),
                "text": self.t[self.names[j]][part][i]}


def ctx_model():
    ctx = cg2.Ctx(CFG, OUT, "cpu", log)
    ctx.ensure_model(cg2.resolve(CFG["frozen"]["base_ckpt"]))
    torch.set_num_threads(1)
    return ctx


# --- fast CPU forward ---------------------------------------------------------------------------------------------------
# The torch build in the ROCm venv has a slow CPU BLAS (about 3.5 GFLOPS on one thread); NumPy's OpenBLAS is about
# 60x faster on one thread. NpLinear runs the matrix products in NumPy inside torch autograd. FastNet repeats the
# eval-mode maths of LookaheadGRU.forward at lookahead 0 (checked against the torch model: cmd_check).


class NpMM(torch.autograd.Function):
    """y = x @ W (+ b). W is (in, out). Gradient for x always; for W and b only if they require it."""

    @staticmethod
    def forward(ctx, x, W, b):
        xn = x.detach().numpy()
        Wn = W.detach().numpy()
        y = xn.reshape(-1, xn.shape[-1]) @ Wn
        if b is not None:
            y += b.detach().numpy()
        ctx.save_for_backward(x, W)
        ctx.has_b = b is not None
        return torch.from_numpy(y.reshape(*xn.shape[:-1], Wn.shape[1]))

    @staticmethod
    def backward(ctx, g):
        x, W = ctx.saved_tensors
        gn = g.detach().numpy().reshape(-1, g.shape[-1])
        gx = torch.from_numpy((gn @ W.detach().numpy().T).reshape(x.shape)) if ctx.needs_input_grad[0] else None
        gW = gb = None
        if ctx.needs_input_grad[1]:
            gW = torch.from_numpy(x.detach().numpy().reshape(-1, x.shape[-1]).T @ gn)
        if ctx.has_b and ctx.needs_input_grad[2]:
            gb = torch.from_numpy(gn.sum(0))
        return gx, gW, gb


def mm(x, W, b=None):
    return NpMM.apply(x.contiguous(), W, b)


class FastNet:
    """Eval-mode LookaheadGRU forward at lookahead 0 with NumPy matrix products; input layer (A, c) replaceable."""

    def __init__(self, model):
        sd = {k: v.detach().float().contiguous() for k, v in model.state_dict().items()}
        self.c = model.cfg
        self.kern = sd["kern"]
        self.grus = []
        for i in range(self.c.layers):
            p = f"grus.{i}."
            self.grus.append((sd[p + "weight_ih_l0"].T.contiguous(), sd[p + "bias_ih_l0"],
                              sd[p + "weight_hh_l0"].T.contiguous(), sd[p + "bias_hh_l0"]))
        # lookahead 0: no future bin is visible, so the branch is the constant la_out.bias + la_emb[0]
        self.f = torch.tanh(sd["la_out.bias"] + sd["la_emb.weight"][0])
        self.Wo, self.bo = sd["out.weight"].T.contiguous(), sd["out.bias"]
        self.day_W, self.day_b = sd["day_W"], sd["day_b"]

    def n_frames(self, lens):
        return torch.clamp((lens - self.c.patch) // self.c.stride + 1, min=0)

    def __call__(self, X, A, c):
        B, T, C = X.shape
        k = self.kern.numel()
        xs = F.pad(X.transpose(1, 2), (k - 1, 0))
        xs = F.conv1d(xs, self.kern.view(1, 1, -1).repeat(C, 1, 1), groups=C).transpose(1, 2)
        z = F.softsign(mm(xs, A, c))
        p = z.unfold(1, self.c.patch, self.c.stride)
        K = p.shape[1]
        h = p.permute(0, 1, 3, 2).reshape(B, K, self.c.patch * C)
        for Wi, bi, Wh, bh in self.grus:
            gi = mm(h, Wi, bi)
            H = Wh.shape[0]
            hs = torch.zeros(B, H)
            outs = []
            for t in range(K):
                gh = mm(hs, Wh, bh)
                r = torch.sigmoid(gi[:, t, :H] + gh[:, :H])
                zt = torch.sigmoid(gi[:, t, H:2 * H] + gh[:, H:2 * H])
                n = torch.tanh(gi[:, t, 2 * H:] + r * gh[:, 2 * H:])
                hs = n + zt * (hs - n)
                outs.append(hs)
            h = torch.stack(outs, 1)
        return mm(h + self.f, self.Wo, self.bo)


def collate(b, train, rng):
    X, sess, lens, tg, tl = M.collate(b, "cpu", train, rng)
    return X, lens, tg, tl


def decode_items(net, A, c, items, chunk=16):
    out = [None] * len(items)
    order = sorted(range(len(items)), key=lambda k: items[k]["n_bins"])
    with torch.no_grad():
        for a in range(0, len(order), chunk):
            idx = order[a:a + chunk]
            X, lens, _, _ = collate([(SLOT, items[k]["X"], items[k]["ph"]) for k in idx], False, None)
            lp = net(X, A, c).log_softmax(-1)
            fl = net.n_frames(lens)
            for q, k in enumerate(idx):
                out[k] = lp[q, :int(fl[q])].float().numpy()
    return out


# --- select -----------------------------------------------------------------------------------------------------------

def cmd_select():
    D = T12()
    rng = np.random.default_rng(FIT["seed"])
    chosen = []
    n_lab = 0
    for j, s in enumerate(D.names):
        z = D.z(j)
        n_lab += sum(int(z[f"{p}_n"]) for p in ("train", "val", "pool"))
        ok = [i for i in range(int(z["train_n"])) if bool(z["train_known"][i])
              and E.ctc_ok(z[f"train_X{i}"].shape[0], len(z[f"train_ph{i}"]))]
        pick = sorted(rng.choice(ok, PER_SESSION, replace=False).tolist())
        chosen += [[j, "train", int(i)] for i in pick]
    perm = rng.permutation(len(chosen))
    stop = sorted(perm[:N_STOP].tolist())
    fit = [chosen[k] for k in range(len(chosen)) if k not in set(stop)]
    stop = [chosen[k] for k in stop]
    # shuffled-label control: the same fit items, phoneme labels permuted among them (CTC-feasible pairs only)
    lens = {}
    for j, p, i in fit:
        z = D.z(j)
        lens[(j, i)] = (z[f"train_X{i}"].shape[0], len(z[f"train_ph{i}"]))
    srng = np.random.default_rng(1)
    for _ in range(1000):
        perm = srng.permutation(len(fit))
        pairs = [(fit[a], fit[b]) for a, b in enumerate(perm)]
        bad = sum(not E.ctc_ok(lens[(x[0], x[2])][0], lens[(y[0], y[2])][1]) for x, y in pairs)
        if bad == 0 or _ == 999:
            break
    shuffled = [[x, y] for x, y in pairs if E.ctc_ok(lens[(x[0], x[2])][0], lens[(y[0], y[2])][1])]
    res = {"n_labelled_total": n_lab, "fit": fit, "stop": stop, "shuffled_pairs": shuffled,
           "share": (len(fit) + len(stop)) / n_lab}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fit_set.json").write_text(json.dumps(res), encoding="utf-8")
    log("labelled", n_lab, "fit", len(fit), "stop", len(stop), "share", round(res["share"], 4),
        "shuffled pairs", len(shuffled))


# --- fit --------------------------------------------------------------------------------------------------------------

def load_fit(variant):
    D = T12()
    fs = json.loads((OUT / "fit_set.json").read_text(encoding="utf-8"))
    if variant == "shuffled":
        tr = []
        for x, y in fs["shuffled_pairs"]:
            a, b = D.item(*x), D.item(*y)
            tr.append((SLOT, a["X"], b["ph"]))
    else:
        tr = [(SLOT, it["X"], it["ph"]) for it in (D.item(*x) for x in fs["fit"])]
    st = [(SLOT, it["X"], it["ph"]) for it in (D.item(*x) for x in fs["stop"])]
    return tr, st



def ctc_batch(net, A, c, b, train, rng):
    X, lens, tg, tl = collate(b, train, rng)
    lp = net(X, A, c).log_softmax(-1)
    return F.ctc_loss(lp.transpose(0, 1), tg, net.n_frames(lens), tl, blank=0, reduction="mean", zero_infinity=True)


def cmd_fit(variant):
    assert variant in ("layer", "shuffled", "layer80", "shuffled80")
    max_epochs = 80 if variant.endswith("80") else FIT["max_epochs"]  # amendment 1: continue from epoch 40
    base = variant[:-2] if variant.endswith("80") else variant
    d = OUT / variant
    if variant.endswith("80") and not (d / "last.pt").exists():
        import shutil
        d.mkdir(parents=True, exist_ok=True)
        ck = torch.load(OUT / base / "last.pt", map_location="cpu", weights_only=False)
        torch.save(ck, d / "last.pt")
        shutil.copy(OUT / base / "best.pt", d / "best.pt")
    d.mkdir(parents=True, exist_ok=True)
    ctx = ctx_model()
    net = FastNet(ctx.model)
    A = torch.nn.Parameter(net.day_W[SRC_DAY].clone())  # init = the "no input layer" baseline (T12 channel k -> slot k)
    c = torch.nn.Parameter(net.day_b[SRC_DAY].clone())
    opt = torch.optim.Adam([A, c], lr=FIT["lr"])
    tr, st = load_fit(base)
    state = {"epoch": 0, "best": math.inf, "best_epoch": -1, "bad": 0, "hist": [], "seconds": 0.0}
    if (d / "last.pt").exists():
        ck = torch.load(d / "last.pt", map_location="cpu", weights_only=False)
        A.data.copy_(ck["A"]); c.data.copy_(ck["c"]); opt.load_state_dict(ck["opt"]); state = ck["state"]
        log("resume at epoch", state["epoch"])

    def stop_loss():
        with torch.no_grad():
            tot = n = 0.0
            for a in range(0, len(st), FIT["batch"]):
                b = st[a:a + FIT["batch"]]
                tot += float(ctc_batch(net, A, c, b, False, None)) * len(b); n += len(b)
            return tot / n

    def save(name, extra=None):
        obj = {"A": A.detach().clone(), "c": c.detach().clone()}
        obj.update(extra or {})
        torch.save(obj, d / (name + ".tmp"))
        _replace(d / (name + ".tmp"), d / name)

    if not state["hist"]:
        l0 = stop_loss()
        state["hist"].append({"epoch": 0, "stop_loss": l0})
        state["best"], state["best_epoch"] = l0, 0
        save("best.pt")
        log("epoch 0 stop loss", round(l0, 4))
    while state["epoch"] < max_epochs and state["bad"] < FIT["patience"]:
        e = state["epoch"] + 1
        rng = np.random.default_rng(1000 + e)
        t0 = time.time()
        tl, nb = 0.0, 0
        for b in M.batches(tr, FIT["batch"], rng):
            loss = ctc_batch(net, A, c, b, True, rng)
            opt.zero_grad(); loss.backward(); opt.step()
            tl += float(loss.detach()); nb += 1
        sl = stop_loss()
        state["hist"].append({"epoch": e, "train_loss": tl / nb, "stop_loss": sl, "s": round(time.time() - t0)})
        state["seconds"] += time.time() - t0
        if sl < state["best"] - 1e-4:
            state["best"], state["best_epoch"], state["bad"] = sl, e, 0
            save("best.pt")
        else:
            state["bad"] += 1
        state["epoch"] = e
        save("last.pt", {"opt": opt.state_dict(), "state": state})
        log(variant, "epoch", e, "train", round(tl / nb, 4), "stop", round(sl, 4), "best", state["best_epoch"],
            "s", round(time.time() - t0))
    (d / "fit.json").write_text(json.dumps(state), encoding="utf-8")
    log("fit done", variant, "best epoch", state["best_epoch"])


# --- check / time -----------------------------------------------------------------------------------------------------

def cmd_check():
    """FastNet against the torch model (eval, lookahead 0) on 16 T12 items; timing of forward and forward+backward."""
    ctx = ctx_model()
    model = ctx.model
    E.load_version(model, E.with_day(ctx.base_version(), SRC_DAY, SLOT))
    net = FastNet(model)
    D = T12()
    its = [D.item(5, "val", i) for i in range(16)]
    A, c = net.day_W[SRC_DAY], net.day_b[SRC_DAY]
    t0 = time.time(); fast = decode_items(net, A, c, its); tf = time.time() - t0
    t0 = time.time(); ref = E.log_probs(model, [dict(it, si=SLOT) for it in its], lambda it: it["X"], "cpu"); tt = time.time() - t0
    diff = max(float(np.abs(a - b).max()) for a, b in zip(fast, ref))
    log("max abs log-prob diff fast vs torch", diff, "fast s", round(tf, 1), "torch s", round(tt, 1))
    A = torch.nn.Parameter(A.clone()); c = torch.nn.Parameter(c.clone())
    rng = np.random.default_rng(0)
    b = [(SLOT, it["X"], it["ph"]) for it in its]
    t0 = time.time(); loss = ctc_batch(net, A, c, b, True, rng); loss.backward()
    log("fwd+bwd 16 items s", round(time.time() - t0, 1), "loss", float(loss.detach()), "grad norm", float(A.grad.norm()))
    # gradient check against torch autograd through the real model (input layer only)
    for p in model.parameters():
        p.requires_grad_(False)
    model.day_W.requires_grad_(True)
    X, sess, lens, tg, tl = M.collate(b, "cpu", False)
    model.eval()
    lp = model(X, sess, 0, lens).log_softmax(-1)
    l2 = F.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens), tl, blank=0, reduction="mean", zero_infinity=True)
    l2.backward()
    A2 = torch.nn.Parameter(net.day_W[SRC_DAY].clone()); c2 = torch.nn.Parameter(net.day_b[SRC_DAY].clone())
    l3 = ctc_batch(net, A2, c2, b, False, None); l3.backward()
    g_ref = model.day_W.grad[SLOT]
    rel = float((A2.grad - g_ref).norm() / g_ref.norm())
    log("loss torch", float(l2.detach()), "fast", float(l3.detach()), "rel grad diff", rel)
    (OUT / "check.json").write_text(json.dumps({"max_abs_lp_diff": diff, "rel_grad_diff": rel,
                                                "loss_torch": float(l2.detach()), "loss_fast": float(l3.detach())}))


# --- decode -----------------------------------------------------------------------------------------------------------

def cmd_decode(variant, a, b):
    ctx = ctx_model()
    net = FastNet(ctx.model)
    if variant == "none":
        A, c = net.day_W[SRC_DAY], net.day_b[SRC_DAY]
    else:
        st = torch.load(OUT / variant / "best.pt", map_location="cpu", weights_only=True)
        A, c = st["A"], st["c"]
    D = T12()
    d = OUT / variant / "lp"
    d.mkdir(parents=True, exist_ok=True)
    for j in range(a, b):
        f = d / f"{D.names[j]}.npz"
        if f.exists():
            continue
        t0 = time.time()
        its = [D.item(j, p, i) for p in ("val", "pool") for i in range(len(D.t[D.names[j]][p]))]
        lps = decode_items(net, A, c, its)
        tmp = d / f"{D.names[j]}.tmp.npz"
        np.savez(tmp, **{it["key"]: lp.astype(np.float32) for it, lp in zip(its, lps)})
        _replace(tmp, f)
        log(variant, "session", j, len(its), "s", round(time.time() - t0))



# --- score ------------------------------------------------------------------------------------------------------------

def drop_score():
    """Fix 2 (drop frames_per_char), refitted exactly as fix2.py (T15 calibration rows, seed-0 split, 340 fitted)."""
    from fidetype.trust.commit_score import LearnedCommitScore
    A = json.loads((OUT / "inputs" / "t15_rows_a.json").read_text())
    feats = A["features"]; J = feats.index("frames_per_char")
    fit_items = A["fit"]; assert len(fit_items) == 544
    order = np.random.default_rng(0).permutation(544)
    Xs, ys = [], []
    for i in order[:340]:
        it = fit_items[i]
        if it["rows"]:
            X = np.array(it["rows"], np.float64); X[:, J] = 0.0
            Xs.append(X); ys += it["right_raw"]
    m = LearnedCommitScore.fit(np.vstack(Xs), np.array(ys, bool), l2=1.0, unit="prefix")
    return m, J


def cmd_score(variant):
    import t12_replay as R
    ctx = cg2.Ctx(CFG, OUT, "cpu", log)
    g = ctx.load_guard()
    tap = ctx.tap
    lam1 = cg2.lam_of(g.commit_score.threshold)
    loop = cg2.make_loop(CFG, None, "scratch", lam1, float(CFG["q_lower"]["U1"]))
    md, J = drop_score()
    D = T12()
    if variant == "own":
        zall = np.load(T12D / "logprobs.npz", allow_pickle=False)
    rows = []
    t0 = time.time()
    for j, s in enumerate(D.names):
        z = zall if variant == "own" else np.load(OUT / variant / "lp" / f"{s}.npz")
        zz = D.z(j)
        for part in ("val", "pool"):
            for i, t in enumerate(D.t[s][part]):
                key = f"{s}|{part}|{i}"
                lp = z[key].astype(np.float32)
                o = cg2.prefix_out(g, tap, lp, 5)
                truth = R.normalise(t)
                events, _ = g._codec.events(lp, None)
                sd = g._run_layer(g._layer, events)
                prow, _w = g._prefix_rows(sd, events)
                s_drop = None
                if len(prow):
                    x = np.array([prow[0]], np.float64); x[:, J] = 0.0
                    s_drop = float(md.scores(x)[0])
                we, wn = E.word_errors(o["top1"], truth)
                ce = M.edit(list(o["top1"]), list(truth))
                known = bool(zz[f"{part}_known"][i])
                ph = zz[f"{part}_ph{i}"].astype(np.int64).tolist()
                pe = M.edit(ph, M.greedy(lp)) if known else None
                rows.append({"session": j + 1, "part": part, "i": i, "gate": cg2.gate_ok(loop, o),
                             "s1": o["score"] if math.isfinite(o["score"]) else None, "s1_drop": s_drop,
                             "fw": cg2.first_word_right(o["words"], truth), "we": we, "wn": wn, "ce": ce,
                             "cn": len(truth), "pe": pe, "pn": len(ph) if known else None,
                             "fpc": float(prow[0][g.commit_score.features.index("frames_per_char")]) if len(prow) else None})
        log(variant, "scored session", j + 1, round(time.time() - t0))
    (OUT / variant).mkdir(parents=True, exist_ok=True)
    (OUT / variant / "items.json").write_text(json.dumps(rows), encoding="utf-8")


# --- report -----------------------------------------------------------------------------------------------------------

def metrics(s, y, n_all):
    from scipy.stats import mannwhitneyu
    s = np.asarray(s, float); y = np.asarray(y, bool)
    b = np.minimum((s * 10).astype(int), 9)
    ece = sum(abs(y[b == k].mean() - s[b == k].mean()) * (b == k).sum() for k in range(10) if (b == k).sum()) / len(s)
    auc = mannwhitneyu(s[y], s[~y]).statistic / (y.sum() * (~y).sum()) if 0 < y.sum() < len(y) else None
    out = {"n_elig": int(len(s)), "ece": float(ece), "auroc": None if auc is None else float(auc),
           "mean_s": float(s.mean()), "acc_elig": float(y.mean())}
    for t in (0.90, 0.95, 0.99):
        mm = s >= t
        out[f"t{t}"] = {"n": int(mm.sum()), "wrong": int((~y[mm]).sum()),
                        "err": float((~y[mm]).mean()) if mm.sum() else None, "cov": float(mm.sum() / n_all)}
    rel = []
    for lo, hi in ((0, .5), (.5, .8), (.8, .9), (.9, .95), (.95, .97), (.97, .98), (.98, .99), (.99, .995), (.995, 1.01)):
        mm = (s >= lo) & (s < hi)
        rel.append([lo, int(mm.sum()), float(y[mm].mean()) if mm.sum() else None])
    out["rel"] = rel
    return out


def gate_best(rows, key):
    """Section 9c check: all labelled block items (val + first 5 pool of sessions 5-24); per grid level the commits,
    wrong and CP95 upper; best = the lowest CP95 with >= 60 commits. Phase C (last 35 pool, sessions 5-24) at it."""
    blk = [r for r in rows if r["session"] >= 5 and (r["part"] == "val" or r["i"] < 5) and r["gate"] and r[key] is not None]
    phc = [r for r in rows if r["session"] >= 5 and r["part"] == "pool" and r["i"] >= 5 and r["gate"] and r[key] is not None]
    best = None
    for t in np.round(np.arange(0.995, 0.8999, -0.005), 3):
        n = sum(r[key] >= t for r in blk); k = sum((r[key] >= t) and not r["fw"] for r in blk)
        if n >= 60:
            ub = cg2.cp_upper(k, n)
            if best is None or ub < best["cp95"]:
                pc = [r for r in phc if r[key] >= t]
                best = {"t": float(t), "n": int(n), "wrong": int(k), "cp95": float(ub), "phaseC_n": len(pc),
                        "phaseC_wrong": int(sum(not r["fw"] for r in pc))}
    return {"n_block_elig": len(blk), "best": best, "opens": bool(best and best["cp95"] <= 0.05)}


def cmd_report():
    res = {}
    for v in ("own", "none", "layer", "shuffled", "layer80", "shuffled80"):
        f = OUT / v / "items.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        n = len(rows)
        acc = {"n": n, "fw_acc_all": float(np.mean([r["fw"] for r in rows])),
               "wer": sum(r["we"] for r in rows) / sum(r["wn"] for r in rows),
               "cer": sum(r["ce"] for r in rows) / sum(r["cn"] for r in rows),
               "per": sum(r["pe"] for r in rows if r["pe"] is not None) / sum(r["pn"] for r in rows if r["pn"]),
               "fpc_median": float(np.median([r["fpc"] for r in rows if r["fpc"] is not None]))}
        out = {"accuracy": acc}
        for key in ("s1", "s1_drop"):
            el = [r for r in rows if r["gate"] and r["s1"] is not None and r[key] is not None]
            out[key] = metrics([r[key] for r in el], [r["fw"] for r in el], n)
            out[key]["gate"] = gate_best(rows, key)
            # descriptive (not in the plan's reading rules): the score on every item with a finite s_1, gate ignored
            al = [r for r in rows if r["s1"] is not None and r[key] is not None]
            out[key + "_nogate"] = metrics([r[key] for r in al], [r["fw"] for r in al], n)
        out["counts"] = {"gate_pass": sum(r["gate"] for r in rows), "s1_finite": sum(r["s1"] is not None for r in rows),
                         "eligible": sum(r["gate"] and r["s1"] is not None for r in rows)}
        res[v] = out
    for v in ("layer", "shuffled", "layer80", "shuffled80"):
        f = OUT / v / "fit.json"
        if f.exists():
            st = json.loads(f.read_text())
            res.setdefault(v, {})["fit"] = {"best_epoch": st["best_epoch"], "epochs": st["epoch"], "hist": st["hist"]}
    fs = json.loads((OUT / "fit_set.json").read_text())
    res["fit_set"] = {"n_labelled_total": fs["n_labelled_total"], "n_fit": len(fs["fit"]), "n_stop": len(fs["stop"]),
                      "share": fs["share"], "n_shuffled_pairs": len(fs["shuffled_pairs"])}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "summary.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for v in ("own", "none", "layer", "shuffled", "layer80", "shuffled80"):
        if v in res and "accuracy" in res[v]:
            a = res[v]["accuracy"]
            print(v, {k: round(x, 3) for k, x in a.items() if isinstance(x, float)})
            for key in ("s1", "s1_drop"):
                m = res[v][key]
                print("   ", key, "ece", round(m["ece"], 3), "auroc", m["auroc"] and round(m["auroc"], 3),
                      {t: (m[f"t{t}"]["n"], m[f"t{t}"]["err"] and round(m[f"t{t}"]["err"], 3)) for t in (0.9, 0.95, 0.99)},
                      "gate", m["gate"]["best"])
                m = res[v][key + "_nogate"]
                print("   ", key, "NO GATE n", m["n_elig"], "ece", round(m["ece"], 3), "auroc", m["auroc"] and round(m["auroc"], 3),
                      "mean_s", round(m["mean_s"], 3), "acc", round(m["acc_elig"], 3),
                      {t: (m[f"t{t}"]["n"], m[f"t{t}"]["err"] and round(m[f"t{t}"]["err"], 3)) for t in (0.9, 0.95, 0.99)})
            print("    counts", res[v]["counts"])


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "select":
        cmd_select()
    elif cmd == "check":
        cmd_check()
    elif cmd == "fit":
        cmd_fit(sys.argv[2])
    elif cmd == "decode":
        cmd_decode(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    elif cmd == "score":
        cmd_score(sys.argv[2])
    elif cmd == "report":
        cmd_report()
    else:
        raise SystemExit(__doc__)
