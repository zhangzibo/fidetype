"""F7.2.12 pure logic: constants, masters and seeds, the rate mapping of prereg 3 / 8.3, decimation, the WFDB
reader by channel name (GRABMyo and GRABMyoFlow, inside the zip), the Flow header check (G-H), the Ozdemir reader,
the two cluster bootstraps (prereg 9) and small scoring helpers. Our own code, Apache-2.0.

This module imports numpy and scipy only. It reads no data at import. tests/test_firewall_fresh_emg.py tests it
on synthetic data.
"""
from __future__ import annotations

import hashlib
import re
import zipfile

import numpy as np
from scipy import signal
from scipy.stats import beta as beta_dist
from scipy.stats import binom

# ---------------------------------------------------------------- masters, lines (prereg 2, 8)

M = 2026122800
MASTERS = {f"q{i}": 2026122801 + i for i in range(5)}
SPARES = [2026122806 + i for i in range(4)]
CONDITION = "clean"          # the F7.2.9 clean slot plan (prereg 4); condition index 0 in every builder seed
CI = 0
NS_LINE = 0.001              # H1a
M3_LINE = 1.10               # H1b
LOST_LINE = 0.005            # H1c
FV_LINE = 0.10               # H1d
RA_LINE = 0.02               # H2
ALPHA_T = {0: 0.10, 1: 0.05}
SOFT_Q = 0.5                 # M3b q (frozen)
ALPHA_R = 0.01               # tau_off CRC level (frozen)
REPS = 10000
REPS_REPORT = 2000
LIMIT_S = 5 * 3600           # stop rule (prereg 11)

FLOW_PEOPLE = tuple(range(44, 64))       # 20 fresh people
FLOW_SESSIONS = (1, 2, 3)
GESTURES = (11, 12, 13, 14, 15, 16)      # the F6.2.8 GRABMyo vocabulary, rest = 17
REST = 17
WRIST = tuple(f"W{i}" for i in range(1, 13))
UNUSED = ("U1", "U2", "U3", "U4")
FLOW_ROOT = "grabmyoflow-dataset-extension-1.0.0/static_extension_WFDB/"
GRAB_ROOT = "gesture-recognition-and-biometrics-electromyogram-grabmyo-1.1.0/"
FORBIDDEN_MEMBERS = ("subject-info", "participant_info", "userinfo", ".png", ".jpg", ".jpeg", ".pdf")

TIER_A = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr")
ADV = ("NS13", "NS14", "NS15", "NS16", "NS5q", "NS6q")
KINDS = TIER_A + ADV         # kind_index = position (prereg 5: gen('fe_ns', M, (kind_index, r, v)))
ARMS = ("A", "C10", "D10", "DH", "DS")


def gen(purpose: str, master: int, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule of the F6.2.8-F7.2.10 cards (ei_common.gen / rt_common.gen)."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"),
                                                                      spawn_key=tuple(int(k) for k in key))))


def menu_of(participant: int) -> np.ndarray:
    """Prereg 1: the 4 menu gestures (0-based over the 6 active classes), sorted."""
    return np.sort(gen("fe_menu", M, (participant,)).choice(6, 4, replace=False))


def pick_of(ri: int) -> np.ndarray:
    """Prereg 4: indices (0..19) of the 16 Flow people of replicate ri, in draw order."""
    return gen("fe_pick", M, (ri,)).choice(20, 16, replace=False)


# ---------------------------------------------------------------- rate mapping (prereg 3, 8.3; N1 choices)

RATES = {"2048": 1, "512": 4, "204.8": 10}       # name -> decimation factor of the 2,048 Hz signal
BASE_FS = 2048.0


def rate_params(name: str, base_fs: float = BASE_FS, q: int | None = None) -> dict:
    """All rate-dependent constants. At the native rate they equal the frozen F6.2.8 / F6.2.10 / F6.2.11 GRABMyo
    values. At a decimated rate (phase-2 choices, freeze.json N1):
      step       prereg 3 values (26 at 512 Hz, 10 at 204.8 Hz); in general round(step_ms * fs)
      device     4th-order Butterworth band-pass (20, min(450, 0.9 * Nyquist)) Hz + the 60 Hz notch
      gate bands at fs >= 1 kHz the GRABMyo bands (30, 150) and (300, 450) Hz; below 1 kHz low (0.10, 0.35) x
                 Nyquist and high (0.65, 0.95) x Nyquist (the EMG-EPN-612 proportions)
      clamps     clamp_rho and clamp_kappa scaled by fs / 2048 (samples); clamp_s unchanged
      context    lag1 = max(1, round(10 * fs / 2048)); band = the device band; 2.0 s
      adv block  round(0.25 s * fs)
    The ADC rail stays 32767 (the decimated raw values are on the ADC scale)."""
    q = RATES[name] if q is None else q
    fs = base_fs / q
    step = {1: 102, 4: 26, 10: 10}.get(q) if base_fs == BASE_FS else int(round(102 / 2048.0 * fs))
    nyq = fs / 2
    hi = min(450.0, 0.9 * nyq)
    if fs >= 1000.0:
        low, high = (30.0, 150.0), (300.0, 450.0)
    else:
        low, high = (0.10 * nyq, 0.35 * nyq), (0.65 * nyq, 0.95 * nyq)
    s = fs / BASE_FS
    return dict(name=name, q=q, fs=fs, step=step, band=(20.0, hi), gate_low=low, gate_high=high,
                clamp_s=(0.5, 0.95), clamp_rho=(100 * s, 512 * s), clamp_kappa=(200 * s, 820 * s),
                lag1=max(1, int(round(10 * s))), ctx_s=2.0, adv_blk=int(round(0.25 * fs)), rail=32767.0,
                gt_window_s=(0.5, 4.5))


def decimate(x: np.ndarray, q: int) -> np.ndarray:
    """Prereg 8.3: scipy.signal.decimate, 8th-order Chebyshev type I, zero phase, along the sample axis."""
    if q == 1:
        return x
    return signal.decimate(x, q, n=8, ftype="iir", zero_phase=True, axis=-1)


# ---------------------------------------------------------------- WFDB inside the zip (format 16)

def flow_base(session: int, participant: int, gesture: int, trial: int) -> str:
    return (f"{FLOW_ROOT}session{session}/session{session}_participant{participant}/"
            f"session{session}_participant{participant}_gesture{gesture}_trial{trial}")


def grab_base(session: int, participant: int, gesture: int, trial: int) -> str:
    """The F6.2.8 GRABMyo path rule (ei_data.grab_base)."""
    return (f"{GRAB_ROOT}Session{session}/session{session}_participant{participant}/"
            f"session{session}_participant{participant}_gesture{gesture}_trial{trial}")


def guard_member(name: str) -> None:
    low = name.lower()
    if any(f in low for f in FORBIDDEN_MEMBERS):
        raise SystemExit(f"privacy rule: member {name!r} is never read")


def parse_hea(text: str) -> dict:
    """The F6.2.8 header parser (ei_data.parse_hea), unchanged in logic."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    head = lines[0].split()
    nsig, fs, nsamp = int(head[1]), float(head[2].split("/")[0]), int(head[3])
    sigs = []
    for ln in lines[1:1 + nsig]:
        p = ln.split()
        m = re.match(r"([-\d.eE+]+)(?:\(([-\d]+)\))?(?:/(\S+))?$", p[2])
        sigs.append(dict(fmt=p[1], gain=float(m.group(1)), baseline=int(m.group(2) or 0), units=m.group(3),
                         adcres=int(p[3]), adczero=int(p[4]), desc=p[8] if len(p) > 8 else ""))
    return dict(nsig=nsig, fs=fs, nsamp=nsamp, sigs=sigs)


def read_hea(zf: zipfile.ZipFile, base: str) -> dict:
    guard_member(base + ".hea")
    return parse_hea(zf.read(base + ".hea").decode("utf-8", "replace"))


def channel_index(hea: dict, names=WRIST) -> np.ndarray:
    """Signal rows of the named channels, in the order of `names` (prereg 3: matched by channel name)."""
    desc = [s["desc"] for s in hea["sigs"]]
    if len(set(desc)) != len(desc):
        raise SystemExit("duplicate channel names in a header")
    try:
        return np.array([desc.index(n) for n in names])
    except ValueError as exc:
        raise SystemExit(f"channel missing in a header: {exc}") from exc


def read_record(zf: zipfile.ZipFile, base: str, names=WRIST, hea: dict | None = None):
    """(physical, raw, gain, baseline) of the named channels. The ei_data.read_wfdb arithmetic: raw int16 as
    float64, physical = (raw - baseline) / gain."""
    hea = read_hea(zf, base) if hea is None else hea
    if {s["fmt"] for s in hea["sigs"]} != {"16"}:
        raise ValueError("unsupported WFDB format")
    guard_member(base + ".dat")
    raw = np.frombuffer(zf.read(base + ".dat"), dtype="<i2")
    raw = raw[: hea["nsig"] * hea["nsamp"]].reshape(hea["nsamp"], hea["nsig"]).T.astype(np.float64)
    ch = channel_index(hea, names)
    g = np.array([hea["sigs"][i]["gain"] for i in ch])
    b = np.array([hea["sigs"][i]["baseline"] for i in ch], float)
    r = raw[ch]
    return (r - b[:, None]) / g[:, None], r, g, b


def label_of(gesture: int) -> int:
    """ei_data.grab_label: rest 17 -> 0, gestures 11..16 -> 1..6."""
    return 0 if gesture == REST else 1 + GESTURES.index(gesture)


def records(sessions) -> list[tuple[int, int, int]]:
    """(session, gesture, trial) in the F6.2.8 read order: session, then gestures 11..16, 17, then trials 1..7."""
    return [(s, g, t) for s in sessions for g in list(GESTURES) + [REST] for t in range(1, 8)]


def header_check(zf: zipfile.ZipFile, people=FLOW_PEOPLE, base_fn=flow_base) -> dict:
    """G-H: every static record (17 gestures x 7 trials x 3 sessions per person) exists; 16 signals, 2,048 Hz, 10,240 samples; names W1-W12 and U1-U4. Headers
    only (no .dat member is opened)."""
    names = set(zf.namelist())
    bad, n = [], 0
    want = set(WRIST) | set(UNUSED)
    for p in people:
        for s, g, t in [(s, g, t) for s in FLOW_SESSIONS for g in range(1, 18) for t in range(1, 8)]:
            base = base_fn(s, p, g, t)
            n += 1
            if base + ".hea" not in names or base + ".dat" not in names:
                bad.append("missing")
                continue
            h = read_hea(zf, base)
            desc = {x["desc"] for x in h["sigs"]}
            if (h["nsig"], h["fs"], h["nsamp"]) != (16, 2048.0, 10240) or desc != want:
                bad.append("shape")
    return dict(records=n, problems=len(bad), missing=bad.count("missing"), shape=bad.count("shape"),
                pass_=not bad and n == len(people) * 3 * 17 * 7)


# ---------------------------------------------------------------- Ozdemir 2022 (report only, label-free)

OZ_FS = 2000.0
OZ_CAL_S = 128
OZ_TEST_S = (128, 640)
OZ_SEG_S = 5
OZ_RATES = {"2000": 1, "500": 4, "200": 10}


def oz_segments(x: np.ndarray, fs: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Prereg 8.4: x (C, n); calibration 0-128 s, test 128-640 s, 5 s segments (25 and 102)."""
    L = int(round(OZ_SEG_S * fs))
    a = int(round(OZ_CAL_S * fs))
    b = int(round(OZ_TEST_S[1] * fs))
    cal = [x[:, i:i + L] for i in range(0, a - L + 1, L)]
    test = [x[:, i:i + L] for i in range(a, b - L + 1, L)]
    return cal, test


def oz_read(path) -> np.ndarray:
    """Only the `data` and `fs` variables (never iD, labels or other fields). Returns (4, n) float64."""
    from scipy.io import loadmat
    m = loadmat(path, variable_names=["data", "fs"])
    if float(np.asarray(m["fs"]).ravel()[0]) != OZ_FS:
        raise SystemExit("Ozdemir: sampling rate differs from 2,000 Hz")
    d = np.asarray(m["data"], float)
    if d.shape[1] != 4:
        raise SystemExit("Ozdemir: data is not (n, 4)")
    return np.ascontiguousarray(d.T)


# ---------------------------------------------------------------- bootstraps (prereg 9)

class Boot:
    """Multinomial cluster weights; `stat` is rt_score.Boot.stat (bound by the caller, fe_common.boot)."""

    def __init__(self, purpose: str, key: tuple, n_clusters: int, reps: int):
        g = gen(purpose, M, key)
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)
        self.J = 1.0 - np.eye(n_clusters)


def emg_index(persons) -> np.ndarray:
    """EMG-person cluster index 0..19 (prereg 9: a rep brings every v that holds the person, in all replicates)."""
    p = np.asarray(persons, int)
    if p.size and (p.min() < FLOW_PEOPLE[0] or p.max() > FLOW_PEOPLE[-1]):
        raise SystemExit("EMG person outside 44-63")
    return p - FLOW_PEOPLE[0]


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    if n == 0:
        return float("nan")
    return 1.0 if k >= n else float(beta_dist.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def p_binom(k: int, n: int, line: float) -> float:
    """H0: rate >= line; 2 * P(K <= k | line) (the F7.2.10 A1 form)."""
    return float(min(1.0, 2 * binom.cdf(k, n, line))) if n else 1.0


def two_way(a: dict, b: dict, line: float, cp: tuple[int, int] | None = None) -> dict:
    """Prereg 8.1 / 9: the ruled upper is the larger of the ErrP-person (a) and EMG-person (b) bootstrap uppers
    (and the Clopper-Pearson upper on (k, n) where given); p is the larger of the p values."""
    his = [x["hi"] for x in (a, b) if x.get("hi") is not None]
    ps = [x.get("p", 1.0) for x in (a, b)]
    out = dict(est=a.get("est"), hi_errp=a.get("hi"), hi_emg=b.get("hi"), lo_errp=a.get("lo"), lo_emg=b.get("lo"),
               p_errp=a.get("p", 1.0), p_emg=b.get("p", 1.0), line=line)
    if cp is not None:
        k, n = cp
        out["k"], out["n"] = int(k), int(n)
        out["cp_hi"] = cp_upper(k, n)
        his.append(out["cp_hi"])
        ps.append(p_binom(k, n, line))
        out["p_cp"] = ps[-1]
    out["hi"] = float(max(his)) if len(his) == (3 if cp is not None else 2) and np.all(np.isfinite(his)) else None
    out["p"] = float(max(ps))
    out["pass_95"] = bool(out["hi"] is not None and out["hi"] <= line)
    return out


def mask_arrays(a: dict, m: np.ndarray) -> dict:
    """Subset every per-slot array of a record-array dict (the session rows of prereg 8.3)."""
    m = np.asarray(m, bool)
    return {k: (v[m] if isinstance(v, np.ndarray) and v.shape[:1] == m.shape else v) for k, v in a.items()}


def ns_sums_by(a: dict, cl: np.ndarray, n: int) -> dict:
    """sn_score.ns_sums with a free cluster index (ErrP person 16 or EMG person 20)."""
    cl = np.asarray(cl, int)
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    leak = (a["committed"] > 0) & (a["unatt"] > 0) & t01
    att = (a["committed"] > 0) & (a["unatt"] == 0)
    bc = lambda w: np.bincount(cl, weights=w, minlength=n).astype(float)  # noqa: E731
    return dict(n=np.bincount(cl, minlength=n).astype(float), leak=bc(leak.astype(float)), att=bc(att.astype(float)),
                conf=bc(np.asarray(a["conf"], float)), calls=bc((a["called"] > 0).astype(float)),
                ties=bc(((a["tie"] > 0) & (a["called"] > 0)).astype(float)))


def pool(sums: list[dict]) -> dict:
    out = None
    for s in sums:
        out = {f: v.copy() for f, v in s.items()} if out is None else {f: out[f] + s[f] for f in out}
    return out


# ---------------------------------------------------------------- privacy (prereg 12)

FORBIDDEN_KEYS = {"row", "subjects", "posterior", "prompt", "trial", "trials", "rank", "orig", "emg_person",
                  "errp_person", "person", "people", "participant", "u", "v", "models", "per", "rules_a", "menus"}


def privacy_path(obj, path="$"):
    """First path whose key names a person, a trial or a per-person table; None if clean."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) in FORBIDDEN_KEYS or re.fullmatch(r"(p|person|participant)_?\d+", str(k)):
                return f"{path}.{k}"
            p = privacy_path(v, f"{path}.{k}")
            if p:
                return p
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            p = privacy_path(v, f"{path}[{i}]")
            if p:
                return p
    return None
