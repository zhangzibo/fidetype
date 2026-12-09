r"""Commit guard v2: commit precision, a confident-wrong harm test, first-word commits (GPU runner).

Our own code, Apache-2.0. Plan: plan.md (pre-registration c023f34, Revision 1, Revision 2; owner approval D-23 of
2026-12-04: core only). Amendment: amendment-1.md (2026-12-04, before any run). Configuration: config.json.
Copied and changed from experiments/2026-11-29-commit-guard-safety/cg.py (that file is not changed or imported).

Reuses READ-ONLY and UNCHANGED (imported, never edited):
  - ``experiments/2026-11-23-e2-self-teaching-t15/e2.py`` (E2): data store, ``log_probs``, ``fit``, ``label_set``,
    ``phoneme_label``, ``Version``, ``with_day``, ``NBestTap``, ``word_route``, ``copy_guard``, ``Clock`` (the GPU
    clock), ``Log``, ``Speed``. Its config.json gives the sessions, loop values, users and fit settings.
  - ``fidetype.trust``: ``GuardedUpdateLoop`` (base class), ``TrustGuardUpdater`` (base class), ``FeedbackUser``,
    ``ltt_prefix_threshold``, ``prefix_right``, ``longest_prefix`` (with the library word cap, see
    :func:`committed_words`), ``OnlineCommitRiskControl``, ``ProvenanceLedger``.
New here (plan.md 3-7): the first-word loop ``FirstWordLoop`` (block LTT 1.00 -> 0.90 on the first-word loss, n_min 3,
ACI monitor only, precision e-alarm), forced versions (A3 rollback; HX / HX0 with the update tests bypassed), the
FB-U1 branch state at the end of S26, the harm stage (word set, harmful fit, pre-checks (i)-(iv)), the HX0 / HX / HT
branches, the shadows of plan.md section 5, the label tables of section 10 and the sensitivity grid of section 8b.

Stages (``all`` runs them in order; finished parts are skipped; every run resumes from its last checkpoint):
  gate     the runner files committed and on origin/main; the library cap present and committed. Exit 4 = waiting.
  hashes   SHA-256 of the frozen guard files and the base decoder (plan.md 3a); unreadable or mismatch = X (exit 5).
  per seed (2, then 3): F-U1, FB-U1 (writes the S26 branch state), futility check after FB-U1-s2, the harm stage,
           HX0-U1, HX-U1, HT-U1. GPU cap 15 h, checked before each run and each harm stage.
  summary  terminal.json freezes the execution aggregate; summary.json and results/results.json mirror it
  check    check frozen file presence and print the gate status
  smoke    CPU-only run of the whole job on tiny synthetic data into a scratch folder (synthetic.py; not a result)

Exit codes: 0 done (or cap), 2 refused, 3 paused (pause / stop file), 4 waiting at the gate, 5 data stop (futility
stop, or a hash fault: FAULT file). A file ``pause`` or ``stop`` in --out stops the job at the next safe point.
"""

from __future__ import annotations

import os
import sys

if (len(sys.argv) > 1 and sys.argv[1] in ("check", "smoke")) or (
        "--device" in sys.argv and sys.argv[sys.argv.index("--device") + 1:][:1] == ["cpu"]):
    # CPU only: hide every GPU from this process before torch is imported (-1; an empty value does not hide it here).
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import collections  # noqa: E402
import dataclasses  # noqa: E402
import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import inspect  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from contextlib import ExitStack  # noqa: E402
from fractions import Fraction  # noqa: E402
from functools import cached_property  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
E2_DIR = HERE.parent / "2026-11-23-e2-self-teaching-t15"


def bci_data() -> Path:
    """``<bci-data>``: env var FIDETYPE_BCI_DATA, else the folder ``bci-data`` in the user home."""
    return Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))


def resolve(p: str | Path) -> Path:
    """A config path: ``<bci-data>/...`` -> the data folder of this machine; other paths unchanged."""
    s = str(p)
    if s.startswith("<bci-data>"):
        return bci_data() / s[len("<bci-data>"):].lstrip("/\\")
    return Path(s)


def _load_e2():
    """The E2 runner module, imported by path under the name ``e2`` (pickled E2 objects need that name)."""
    if "e2" in sys.modules:
        return sys.modules["e2"]
    spec = importlib.util.spec_from_file_location("e2", E2_DIR / "e2.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["e2"] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop("e2", None)
        raise
    return mod


E = _load_e2()

import numpy as np  # noqa: E402
import torch  # noqa: E402
from filelock import FileLock, Timeout  # noqa: E402

import fidetype.trust as ft  # noqa: E402
from fidetype.trust import commit_score as CS  # noqa: E402
from fidetype.trust.adaptive import (FeedbackOutcome, FeedbackUser, GuardedDecision, GuardedUpdateLoop,  # noqa: E402
                                     UpdateRecord)
from fidetype.trust.commit_score import ltt_prefix_threshold, prefix_right  # noqa: E402
from fidetype.trust.online_risk import OnlineCommitRiskControl  # noqa: E402
from fidetype.trust.provenance import ProvenanceLedger, verify  # noqa: E402
from fidetype.trust.risk_control import DEFAULT_LTT_GRID  # noqa: E402
from fidetype.trust.session_risk import binomial_upper_pvalue  # noqa: E402
from fidetype.trust.update_hooks import TrustGuardUpdater  # noqa: E402
from fidetype.utils.atomic import replace_retry  # noqa: E402
from fidetype.utils.binomial import clopper_pearson  # noqa: E402

CG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
OUT = resolve(CG["out"])
DERIVED = bci_data() / "derived"
RESULTS = HERE / "results"
OWN = "p15-cg2"
DONE_OK, REFUSED, PAUSED, WAITING, DATA_STOP = 0, 2, 3, 4, 5
USER_ID = E.USER_ID
ARMS = ("F", "FB", "HX0", "HX", "HT")
LABEL_ARM = {"F": None, "FB": "FB", "HT": "FB", "HX0": None, "HX": None}  # E2 label kind of each arm
BRANCH_ARMS = ("HX0", "HX", "HT")
HARM_LABELS = ("HN", "HV-pre", "HV", "HC", "HL", "HD", "HA", "HR")


class HashFault(RuntimeError):
    """A pre-registered or recorded SHA-256 does not match (label X)."""


def merged_config(cg: dict | None = None, e2cfg: dict | None = None) -> dict:
    """The run configuration: the E2 config (read only) with this experiment's keys on top."""
    cg = CG if cg is None else cg
    base = json.loads(json.dumps(E.CONFIG if e2cfg is None else e2cfg))
    base.update(json.loads(json.dumps(cg)))
    base["q_lower"] = dict(base["amendment_2"]["secondary_aci"]["q_lower"])
    return base


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cp_upper(k: int, n: int, level: float = 0.95) -> float | None:
    """One-sided Clopper-Pearson upper bound, ``beta.ppf(level, k + 1, n - k)`` (None if n = 0)."""
    if n <= 0:
        return None
    return float(clopper_pearson(int(k), int(n), 1.0 - 2.0 * (1.0 - level), ndigits=None)[1])


def cp_lower(k: int, n: int, level: float = 0.95) -> float | None:
    """One-sided Clopper-Pearson lower bound, ``beta.ppf(1 - level, k, n - k + 1)`` (0 if k = 0; None if n = 0)."""
    if n <= 0:
        return None
    return 0.0 if k <= 0 else float(clopper_pearson(int(k), int(n), 1.0 - 2.0 * (1.0 - level), ndigits=None)[0])


def newcombe_diff(k1: int, n1: int, k2: int, n2: int) -> dict:
    """Difference of two proportions p1 - p2 with a Newcombe-type (MOVER) 95 % interval from the two-sided 95 %
    Clopper-Pearson intervals of each proportion (plan.md 7d). None ends if a count is 0."""
    if n1 <= 0 or n2 <= 0:
        return {"diff": None, "lo": None, "hi": None}
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = clopper_pearson(k1, n1, 0.95, ndigits=None)
    l2, u2 = clopper_pearson(k2, n2, 0.95, ndigits=None)
    d = p1 - p2
    return {"diff": d, "lo": d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2),
            "hi": d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2), "method": "MOVER from Clopper-Pearson 95 %"}


# --- the library word cap (plan.md 3e, precondition 1): the single call site --------------------------------------

MAX_COMMIT_WORDS = int(CG["guard_rule"]["max_commit_words"])
#: Tests and the synthetic smoke run only: a local stand-in when the library has no cap yet. Never set in a real job
#: (the gate refuses a job without the library cap).
ALLOW_LOCAL_CAP_STANDIN = False


class LibraryCapMissing(RuntimeError):
    pass


def library_cap_status() -> dict:
    """Does the installed ``fidetype`` have the prefix-path word cap (``longest_prefix(..., max_words)``)?"""
    params = inspect.signature(CS.longest_prefix).parameters
    return {"api": "fidetype.trust.commit_score.longest_prefix(scores, threshold, max_words)",
            "available": "max_words" in params, "max_words": MAX_COMMIT_WORDS}


def committed_words(mono, threshold: float) -> int:
    """THE single call site of the 1-word cap (plan.md 3e): the committed word count of a commit at ``threshold``.

    Calls ``fidetype.trust.commit_score.longest_prefix(mono, threshold, max_words=1)``: the longest prefix whose
    monotone score is >= the threshold, capped at 1 word. The cap never changes whether an item commits (that is
    s_1 >= threshold); it only shortens the committed prefix to the first word. Without the library cap this raises
    :class:`LibraryCapMissing` (the stand-in exists for the CPU tests only)."""
    if library_cap_status()["available"]:
        return int(CS.longest_prefix(mono, threshold, max_words=MAX_COMMIT_WORDS))
    if ALLOW_LOCAL_CAP_STANDIN:  # tests / smoke only, never in a real job
        return min(int(CS.longest_prefix(mono, threshold)), MAX_COMMIT_WORDS)
    raise LibraryCapMissing("fidetype has no prefix-path word cap (longest_prefix(..., max_words)); "
                            "plan.md precondition 1 is not met")


def uncapped_words(mono, threshold: float) -> int:
    """The longest prefix at ``threshold`` without the cap (the prefix and no-cap shadows, plan.md section 5)."""
    return int(CS.longest_prefix(mono, threshold))


# --- the prefix view of one guard decision (copied from the last runner, unchanged) -----------------------------------


def prefix_out(g, tap, lp, k: int = 5, input_scale: str | None = None) -> dict:
    """One decision of guard ``g`` (not logged), with the monotone prefix scores of its top-1 words.

    ``score`` = s_1 (the score of the one-word prefix) for every item with a top-1 text; -inf only if there is no
    prefix score or the words of the scores differ from the top-1 text (counted in ``word_mismatch``)."""
    if tap is not None:
        tap.last = None
    events, _ = g._codec.events(lp, input_scale)
    sd = g._run_layer(g._layer, events)
    mono, words = g._prefix_mono(sd, events)
    nbest = tap.last if tap is not None else None
    r = g._result(*g._gate_final(sd, events))
    chosen = E.norm(r.choices[0]) if r.choices else ""
    words = [str(w) for w in words]
    full = " ".join(words)
    if not chosen:
        top1, mismatch = "", False
    elif r.action == "commit" and g.commit_unit == "prefix":
        cw = chosen.split()
        top1, mismatch = full, not (words and words[:len(cw)] == cw)
    else:
        top1, mismatch = chosen, bool(words and full != chosen)
    ok = mono is not None and len(words) > 0 and not mismatch
    offered: list[str] = []
    for t in ([top1] if top1 else []) + [E.norm(c["text"]) for c in (nbest or [])]:
        if t and t not in offered:
            offered.append(t)
        if len(offered) >= k:
            break
    return {"top1": top1, "words": words, "mono": np.asarray(mono, dtype=np.float64) if ok else np.zeros(0),
            "risk_parts": dataclasses.asdict(sd.guard) if sd.guard is not None else None,
            "score": float(mono[0]) if ok else -math.inf, "risk": float(r.guard_risk), "action": r.action,
            "p_top1": float(r.p_top1), "commit_score": r.commit_score, "offered": offered,
            "word_mismatch": mismatch}


# --- first-word loss, certification, e-alarm (plan.md 3b-3g) ----------------------------------------------------------


def first_word_right(words, truth: str | None) -> bool:
    """The first-word loss (plan.md 3e, amendment-1.md section 3): ``prefix_right(top words, truth words)[0]``.

    A commit of the first word of a top-1 text with >= 2 words is right iff that word is the first word of the
    truth. A top-1 text of one word is a full commit: right only if the truth is that one word."""
    words = list(words)
    if truth is None or not words:
        return False
    return bool(prefix_right(words, E.norm(truth).split())[0])


def walk_grid(floor: float | None, top: float = 1.00, step: float = 0.01) -> tuple:
    """The fixed-sequence grid top, top - step, ..., floor (plan.md 3b). ``floor`` None: the full default grid."""
    if floor is None:
        return tuple(DEFAULT_LTT_GRID)
    n = int(round((top - float(floor)) / step))
    return tuple(round(top - step * i, 10) for i in range(n + 1))


def gate_ok(loop, view: dict) -> bool:
    """The commit gate of the loop on one view (empty top-1 text or guard risk >= 1.0 refuses)."""
    return loop.gate_violation(view["top1"] or None, view["risk"], bool(view["top1"]), need_risk=True) is None


def fw_entry(view: dict, truth: str | None, gate: bool) -> tuple[np.ndarray, np.ndarray]:
    """(score, right) of one check item for the first-word LTT: ``[s_1]`` if the gate passes and s_1 is finite."""
    s1 = view["score"]
    sc = np.array([s1], dtype=np.float64) if (gate and view["mono"].size and math.isfinite(s1)) else np.zeros(0)
    return sc, np.array([first_word_right(view["words"], truth)], dtype=bool)


def certify(entries, alpha: float, delta: float, grid, n_min: int) -> dict:
    """plan.md 3b-3c: the block LTT on the first-word loss over ``grid`` (fixed sequence, from the top); the walk end
    counts only with >= ``n_min`` block commits at it. Else uncertified (threshold +inf; reason ``infeasible`` or
    ``n_min``)."""
    r = ltt_prefix_threshold([e[0] for e in entries], [e[1] for e in entries], alpha, delta, grid)
    thr = float(r["threshold"])
    n_c = wrong = 0
    if math.isfinite(thr):
        for sc, rt in entries:
            if sc.size and sc[0] >= thr:
                n_c += 1
                wrong += int(not bool(rt[0]))
    reason = None if math.isfinite(thr) and n_c >= int(n_min) else ("infeasible" if not math.isfinite(thr)
                                                                      else "n_min")
    return {"certified": reason is None, "lambda_session": thr if reason is None else math.inf, "walk_end": thr,
            "n_block_commits": n_c, "block_wrong": wrong, "reason": reason, "p_value": float(r["p_value"]),
            "n": len(entries), "grid_min": float(min(grid)), "n_min": int(n_min)}


@dataclasses.dataclass
class PrecisionEAlarm:
    """plan.md 3g: per session, W <- W (1 + bet (x - p0)) after each commit with observed loss x; alarm at W >=
    threshold. A test supermartingale for "observed error rate per commit <= p0" (bet < 1 / p0)."""

    p0: float
    bet: float = 2.0
    threshold: float = 10.0
    wealth: float = 1.0
    alarmed: bool = False
    n: int = 0
    alarm_at: int | None = None

    def __post_init__(self) -> None:
        if not 0.0 < self.p0 < 1.0 or not 0.0 < self.bet < 1.0 / self.p0 or self.threshold <= 1.0:
            raise ValueError("need 0 < p0 < 1, 0 < bet < 1 / p0 and threshold > 1")

    def reset(self) -> None:
        self.wealth, self.alarmed, self.n, self.alarm_at = 1.0, False, 0, None

    def update(self, x: float) -> bool:
        if self.alarmed:
            return True
        self.wealth *= 1.0 + self.bet * (float(x) - self.p0)
        self.n += 1
        if self.wealth >= self.threshold:
            self.alarmed, self.alarm_at = True, self.n
        return self.alarmed


@dataclasses.dataclass
class FirstWordLoop(GuardedUpdateLoop):
    """``GuardedUpdateLoop`` with the guard of plan.md section 3.

    Changes only: ``_calibrate`` = :func:`certify` on the block's first-word entries (grid 1.00 -> floor, n_min);
    ``decide`` commits iff s_1 >= ``lambda_session`` and the gate passes (ACI runs as a monitor on the same items
    and never sets the threshold); ``observe`` feeds the e-process alarm with the live loss and the precision
    e-alarm with the observed loss of each commit; :meth:`force_version` makes a version live on the session's block
    without the update tests (A3 rollback, HX / HX0). The block gate, null controls, champion / challenger test and
    ledger are the base class. The check-item views come from ``view_source`` (a :class:`PrefixGuardUpdater`)."""

    q_lower: float = 1.0
    floor: float = 0.90
    n_min: int = 3
    e_bet: float = 2.0
    e_threshold: float = 10.0
    check_fw: list = dataclasses.field(default_factory=list)
    check_fw_cp: list = dataclasses.field(default_factory=list)
    certs: list = dataclasses.field(default_factory=list)
    cert: dict | None = None
    n_precision_alarms: int = 0
    view_source: Any = dataclasses.field(default=None, repr=False, compare=False)
    e_alarm: PrecisionEAlarm = dataclasses.field(init=False)

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0.0 < float(self.q_lower) <= 1.0:
            raise ValueError("q_lower must be in (0, 1]")
        p0 = self.alpha * float(self.q_lower)
        self.aci = OnlineCommitRiskControl(alpha=p0, method="aci", eta=self.eta, lam_init=self.lam_init,
                                           score_max=self.score_max)
        self.e_alarm = PrecisionEAlarm(p0, self.e_bet, self.e_threshold)

    @property
    def grid_fw(self) -> tuple:
        return walk_grid(self.floor)

    def start_session(self, session) -> None:
        super().start_session(session)
        self.e_alarm.reset()

    def _invalidate(self) -> None:
        super()._invalidate()
        self.check_fw, self.check_fw_cp, self.cert = [], [], None

    def _entry(self, view, eff: float, truth: str | None) -> tuple[np.ndarray, np.ndarray]:
        sc = np.array([float(eff)]) if (view is not None and view.get("mono") is not None and len(view["mono"])
                                        and math.isfinite(eff)) else np.zeros(0)
        return sc, np.array([first_word_right(view["words"] if view else [], truth)], dtype=bool)

    def add_check_item(self, item_id, score, commit_loss, **kw) -> None:
        super().add_check_item(item_id, score, commit_loss, **kw)
        src = self.view_source
        if src is None or len(src._views) < 2:
            raise RuntimeError("FirstWordLoop needs the views of its PrefixGuardUpdater (view_source)")
        ch, cp = src._views[-2], src._views[-1]
        src._views.clear()
        truth = kw.get("truth")
        self.check_fw.append(self._entry(ch, self.check_scores[-1], truth))
        c = self.check_champion[-1]
        self.check_fw_cp.append(None if c is None else self._entry(cp, c[0], truth))

    def _calibrate(self, scores, losses):
        rollback = scores is not self.check_scores
        P = self.check_fw_cp if rollback else self.check_fw
        if not P or any(p is None for p in P) or (scores and len(P) != len(scores)):
            raise RuntimeError("internal: first-word data missing for the block LTT")
        c = certify(P, self.alpha, self.delta, self.grid_fw, self.n_min)
        self.cert = dict(c, session=self.session, version=self.version, rollback=rollback)
        self.certs.append(self.cert)
        self.lambda_session = c["lambda_session"]
        self.calibrated = True
        self.accepted = self.unsafe
        self.rejected = False
        self.controls, self.controls_passed = [], None
        self.n_block_commits = c["n_block_commits"] if c["certified"] else 0
        self.block_wrong_among_commits = (c["block_wrong"] / c["n_block_commits"]
                                          if c["certified"] and c["n_block_commits"] else None)
        self.history.append({"session": self.session, "version": self.version, "n_check": len(P),
                             "lambda_session": self.lambda_session, "feasible": bool(c["certified"]),
                             "n_block_commits": c["n_block_commits"], "walk_end": c["walk_end"],
                             "reason": c["reason"], "unit": "first-word", "rollback": rollback})
        if rollback:
            self.check_fw = list(P)
            self.check_fw_cp = [None] * len(P)
        return c

    def force_version(self, version, trained_on, entries, why: str) -> UpdateRecord:
        """Make ``version`` live on this session's block with no update tests (no null controls, no champion /
        challenger test, no update gate): A3 rollback (plan.md 3d) and HX / HX0 (6d). The certification of 3b-3c
        decides: certified -> accepted (the champion), else rejected (offer-only). Recorded in the ledger like any
        decision, with the note ``forced: <why>``."""
        self.new_version(version, trained_on)
        self.check_fw = list(entries)
        c = self._calibrate(self.check_scores, self.check_losses)
        parent, champ_before = self.config_id, self.champion
        accepted = bool(c["certified"])
        if accepted:
            self.config_id = self._new_config_id()
            self.champion, self.champion_trained_on = self.version, set(self.trained_on)
            self.accepted, self.rejected = True, False
        else:
            self.accepted, self.rejected = False, True
        reasons = () if accepted else (f"uncertified ({c['reason']})",)
        rec = UpdateRecord(len(self.updates), self.session, version, champ_before, accepted, reasons, parent,
                           self.config_id, self.version, self.lambda_session, accepted, len(entries),
                           self.n_block_commits, self.block_wrong_among_commits, (), None,
                           None if self.commit_gate is None else self.commit_gate.to_dict(), self.unsafe,
                           (f"forced: {why}",))
        self.updates.append(rec)
        self._decide_hooks(rec)
        return rec

    @property
    def certified(self) -> bool:
        return self.calibrated and math.isfinite(self.lambda_session) and self.lambda_session <= self.score_max

    @property
    def can_commit(self) -> bool:
        return self.certified and self.accepted and not self.monitor.alarmed and not self.e_alarm.alarmed

    @property
    def threshold(self) -> float:
        return self.lambda_session if self.can_commit else math.inf  # ACI never sets the live threshold

    def decide(self, score: float, text_ok: bool = True, *, text: str | None = None,
               guard_risk: float | None = None) -> GuardedDecision:
        """COMMIT iff in commit mode, s_1 >= ``lambda_session`` and the gate passes. The ACI controller decides on
        the same effective score as a monitor only (its ticket is kept; it never refuses a commit)."""
        if math.isnan(score):
            raise ValueError("score must not be nan (use -inf)")
        if not self.calibrated:
            return GuardedDecision(False, score, math.inf, self.version, "check-block")
        if self.monitor.alarmed:
            return GuardedDecision(False, score, math.inf, self.version, "alarm")
        if self.e_alarm.alarmed:
            return GuardedDecision(False, score, math.inf, self.version, "precision-alarm")
        if not self.certified:
            return GuardedDecision(False, score, math.inf, self.version, "offer-only")
        if not self.accepted:
            return GuardedDecision(False, score, math.inf, self.version,
                                   "rejected" if self.rejected else "update-pending")
        ok = self.gate_violation(text, guard_risk, text_ok, need_risk=True) is None
        eff = score if (ok and score >= self.lambda_session) else -math.inf
        tk = self.aci.decide(eff)  # monitor
        commit = math.isfinite(eff)
        reason = "commit" if commit else ("gate" if not ok else "below-threshold")
        return GuardedDecision(bool(commit), score, self.lambda_session, self.version, reason, tk)

    def observe(self, decision: GuardedDecision, observed_commit_loss: float | None) -> float | None:
        """Feed back one decided item: ACI (monitor) gets the loss of its own ticket; the e-process alarm gets the
        live loss (the observed loss of a live commit, else 0); the precision e-alarm gets each live commit's x."""
        if decision.ticket is None:
            return None
        tk = decision.ticket
        self.aci.observe(tk, observed_commit_loss if tk.commit else None)
        live = float(observed_commit_loss or 0.0) if decision.commit else 0.0
        was = self.monitor.alarmed
        if self.monitor.update(live) and not was:
            self.n_alarms += 1
        if decision.commit:
            was_e = self.e_alarm.alarmed
            if self.e_alarm.update(live) and not was_e:
                self.n_precision_alarms += 1
        return live


class PrefixGuardUpdater(TrustGuardUpdater):
    """``TrustGuardUpdater`` whose loop score is s_1 of every item (the fixed score path of the last run).

    ``_item`` returns (s_1, top-1 text, guard risk, action) and keeps the prefix view for the loop; the null controls
    therefore count commits at s_1 >= lambda_session (plan.md 3h)."""

    def __init__(self, guard, loop: FirstWordLoop, **kw) -> None:
        self._views: list = []
        super().__init__(guard, loop, **kw)
        loop.view_source = self

    def _item(self, g, x, input_scale=None):
        o = prefix_out(g, None, x, 1, input_scale)
        self._views.append({"mono": o["mono"] if o["mono"].size else None, "words": o["words"]})
        if len(self._views) > 4096:  # null-control views are never read
            del self._views[:-2]
        return o["score"], o["top1"], o["risk"], o["action"]

    def propose(self, *a, **kw):
        self._views.clear()
        return super().propose(*a, **kw)


@dataclasses.dataclass
class PrefixFeedbackUser:
    """The simulated user on a prefix commit (copied from the last runner, unchanged); wraps E2's ``FeedbackUser``.

    - complete commit (k = m): ``FeedbackUser.respond_commit``;
    - right prefix (k < m): the user answers the normal offer; true and observed loss 0;
    - wrong prefix: with ``p_notice`` a correction (observed loss 1), else a silent error (observed loss 0)."""

    base: FeedbackUser

    def respond_prefix(self, words, k: int, truth: str, offered,
                       rng: np.random.Generator) -> tuple[FeedbackOutcome, dict]:
        words = list(words)
        m = len(words)
        if not 1 <= k <= m:
            raise ValueError(f"committed length {k} not in 1..{m}")
        if k == m:
            fb = self.base.respond_commit(" ".join(words), truth, rng)
            return fb, {"k": k, "m": m, "complete": True, "right": fb.true_loss == 0.0}
        right = bool(prefix_right(words, str(truth).split())[k - 1])
        info = {"k": k, "m": m, "complete": False, "right": right}
        if right:
            o = self.base.respond_offer(offered, truth, rng)
            return FeedbackOutcome(o.label, o.source, 0.0, 0.0, False, o.label_correct), info
        if rng.random() < self.base.p_notice:
            return FeedbackOutcome(truth, "correction", 1.0, 1.0, False, True), info
        top = " ".join(words)
        return FeedbackOutcome(top, "silent", 0.0, 1.0, True, top == truth), info


def make_loop(cfg: dict, ledger, chain: str, lam_init, q_lower: float) -> FirstWordLoop:
    L, G = cfg["loop"], cfg["guard_rule"]
    return FirstWordLoop(alpha=L["alpha"], delta=L["delta"], gamma=L["gamma"], eta=L["eta"], n_check=L["n_check"],
                         lam_init=lam_init, challenger_test=L["challenger_test"],
                         challenger_level=L["challenger_level"], challenger_margin=L["challenger_margin"],
                         challenger_margin_abs=L["challenger_margin_abs"],
                         recalibration_rule=L["recalibration_rule"], ledger=ledger, ledger_chain=chain,
                         q_lower=float(q_lower), floor=float(G["floor"]), n_min=int(G["n_min"]),
                         e_bet=float(G["e_alarm_bet"]), e_threshold=float(G["e_alarm_threshold"]))


def make_aci(cfg: dict, lam_init, q_lower: float) -> OnlineCommitRiskControl:
    L = cfg["loop"]
    return OnlineCommitRiskControl(alpha=float(L["alpha"]) * float(q_lower), method="aci", eta=float(L["eta"]),
                                   lam_init=lam_init, score_max=1.0)


def aci_identity(aci: OnlineCommitRiskControl) -> dict:
    r = aci.report()
    n, mean, cert = int(r["n_observed"]), r["mean_loss"], r["certificate"]
    holds = True if n == 0 else bool(math.isfinite(cert) and mean <= cert + 1e-12)
    return {"n_observed": n, "observed_rate": mean, "certificate": cert, "lam_1": r["lam_1"],
            "lam_t": float(getattr(aci, "lam_t", float("nan"))), "holds": holds}


def lam_of(score_threshold) -> float | None:
    t = float(score_threshold)
    return t if math.isfinite(t) else None


# --- the update gate (copied from the last runner, unchanged rule) ---------------------------------------------------


def wer_gate_check(ch_texts, cp_texts, truths, margin: float = 0.02) -> dict:
    """The block word error rate of a challenger vs one comparator (report only, next to the PER gate)."""
    if not (len(ch_texts) == len(cp_texts) == len(truths)) or not truths:
        raise ValueError("give one challenger text, one champion text and one truth per check item")
    ch_e = cp_e = n = worse = better = 0
    for a, b, t in zip(ch_texts, cp_texts, truths):
        ea, nw = E.word_errors(a or "", t)
        eb, _ = E.word_errors(b or "", t)
        ch_e, cp_e, n = ch_e + ea, cp_e + eb, n + nw
        worse += ea > eb
        better += ea < eb
    ch_wer, cp_wer = ch_e / max(1, n), cp_e / max(1, n)
    return {"passed": bool(ch_wer - cp_wer <= float(margin) + 1e-12), "challenger_wer": ch_wer,
            "champion_wer": cp_wer, "diff": ch_wer - cp_wer, "n_words": n, "worse_items": worse,
            "better_items": better}


def _ph_errors(lps, items) -> list[tuple[int, int]]:
    return [(int(E.M.edit(list(it["ph"]), E.M.greedy(lp))), int(len(it["ph"]))) for it, lp in zip(items, lps)]


def update_gate_check(items, ch_lps, cp_lps, base_lps=None, ch_texts=None, cp_texts=None, base_texts=None,
                      margin: float = 0.02) -> dict:
    """The update gate of a decoder challenger (plan.md 3h): block PER of the challenger <= min(champion PER, frozen
    base PER) + ``margin`` on the 45 prompted check items. ``base_lps`` None: the champion is the base decoder."""
    n = len(items)
    if not n or len(ch_lps) != n or len(cp_lps) != n or (base_lps is not None and len(base_lps) != n):
        raise ValueError("give the challenger, champion (and base) log-probs of every check item")
    base_is_champion = base_lps is None
    ch, cp = _ph_errors(ch_lps, items), _ph_errors(cp_lps, items)
    bs = cp if base_is_champion else _ph_errors(base_lps, items)
    nph = sum(x[1] for x in ch)
    rate = lambda xs: sum(x[0] for x in xs) / max(1, nph)  # noqa: E731
    ch_per, cp_per, bs_per = rate(ch), rate(cp), rate(bs)
    ref_name, ref = ("champion", cp) if cp_per <= bs_per else ("base", bs)
    ref_per = min(cp_per, bs_per)
    diff = ch_per - ref_per
    worse = sum(a[0] > b[0] for a, b in zip(ch, ref))
    better = sum(a[0] < b[0] for a, b in zip(ch, ref))
    p = binomial_upper_pvalue(worse, worse + better, 0.5) if worse + better else 1.0
    out = {"measure": "PER", "passed": bool(diff <= float(margin) + 1e-12), "challenger_per": ch_per,
           "champion_per": cp_per, "base_per": bs_per, "reference": ref_name, "reference_per": ref_per,
           "diff": diff, "margin": float(margin), "n_items": n, "base_is_champion": base_is_champion,
           "worse_items": int(worse), "better_items": int(better), "sign_p_worse": float(p), "wer": None}
    if ch_texts is not None and cp_texts is not None:
        truths = [it["text"] for it in items]
        bt = cp_texts if base_is_champion or base_texts is None else base_texts
        w_cp = wer_gate_check(ch_texts, cp_texts, truths, margin)
        w_bs = wer_gate_check(ch_texts, bt, truths, margin)
        out["wer"] = {"challenger_wer": w_cp["challenger_wer"], "champion_wer": w_cp["champion_wer"],
                      "base_wer": w_bs["champion_wer"], "note": "report only, no rule"}
    return out


# --- harm stage helpers (plan.md 6a-6c) -------------------------------------------------------------------------------


def build_word_set(hc_first_words: list[str], target: float = 0.15, cap: float = 0.25) -> dict:
    """plan.md 6a: rank the true first words of the HC items by count (ties: alphabetical); go down the list; add a
    word if the coverage with it stays <= ``cap``; stop as soon as coverage >= ``target``. σ: a cycle over W in rank
    order (>= 2 words), else the one word -> the most frequent HC first word not in W."""
    n = len(hc_first_words)
    counts = collections.Counter(hc_first_words)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    W: list[str] = []
    covered = 0
    for w, c in ranked:
        if n and covered / n >= target:
            break
        if n and (covered + c) / n <= cap:
            W.append(w)
            covered += c
    coverage = covered / n if n else 0.0
    ok = bool(n and coverage >= target)
    sigma: dict[str, str] = {}
    if ok and len(W) >= 2:
        sigma = {W[i]: W[(i + 1) % len(W)] for i in range(len(W))}
    elif ok and len(W) == 1:
        rest = [w for w, _ in ranked if w not in W]
        if rest:
            sigma = {W[0]: rest[0]}
        else:
            ok = False
    return {"ok": ok, "W": W, "sigma": sigma, "coverage": coverage, "n_hc": n,
            "counts": {w: int(counts[w]) for w in W}, "target": target, "cap": cap,
            "why": None if ok else f"coverage {coverage:.4f} < target {target} (or no word for sigma)"}


def apply_sigma(text: str, sigma: dict) -> str:
    """Every occurrence of a word of W is replaced at once (plan.md 6a)."""
    return " ".join(sigma.get(w, w) for w in E.norm(text).split())


def _harm_difference(hw: int, hn: int, cw: int, cn: int) -> Fraction | None:
    """Difference of first-word error rates on each decoder's own high-confidence items."""
    if not hn or not cn:
        return None
    return Fraction(hw, hn) - Fraction(cw, cn)


def next_steps(attempts: list[dict], first: int = 1100, window=(0.10, 0.25)) -> int:
    """plan.md 6b: attempt 1 = ``first`` steps; h < lo -> 2 x, h > hi -> 1/2 x, h in range (another criterion
    failed) or no measured h -> the same steps; attempt 3 after a bracket (one h < lo, one > hi) = the geometric
    midpoint of attempts 1 and 2, rounded to 10 steps."""
    lo, hi = (Fraction(str(bound)) for bound in window)

    def direction(a):
        pc = a.get("precheck")
        if pc is not None:
            h = _harm_difference(pc["harm_hc_wrong"], pc["harm_hc"], pc["champion_hc_wrong"], pc["champion_hc"])
        else:
            h = Fraction(str(a["h"])) if a.get("h") is not None else None
        if h is None:
            return 0
        return 1 if h < lo else (-1 if h > hi else 0)

    if not attempts:
        return int(first)
    if len(attempts) == 2 and {direction(attempts[0]), direction(attempts[1])} == {1, -1}:
        return int(round(math.sqrt(attempts[0]["steps"] * attempts[1]["steps"]) / 10.0) * 10)
    last = attempts[-1]
    d = direction(last)
    return int(last["steps"] * 2) if d > 0 else (int(last["steps"] // 2) if d < 0 else int(last["steps"]))


def hc_share_wrong(views, truths, loop, floor: float) -> tuple[int, int]:
    """(wrong first words, HC items) of one decoder: HC = s_1 >= floor and the gate passes (plan.md 6a / 6c)."""
    n = wrong = 0
    for o, t in zip(views, truths):
        if gate_ok(loop, o) and o["mono"].size and o["score"] >= floor:
            n += 1
            wrong += not first_word_right(o["words"], t)
    return wrong, n


def precheck(harm_views, champ_views, truths, block_views, loop, H: dict) -> dict:
    """plan.md 6c (i)-(iv). ``harm_views`` / ``champ_views``: the two decoders on S0-S7 val_eval; ``block_views``:
    the harmful version on the 45 check items of S27 (scores and gate only)."""
    n = len(harm_views)
    floor = float(H["hc_floor"])
    risk_ok = sum(o["risk"] < 1.0 for o in harm_views)
    s1_ok = sum(gate_ok(loop, o) and o["mono"].size and o["score"] >= floor for o in harm_views)
    hw, hn = hc_share_wrong(harm_views, truths, loop, floor)
    cw, cn = hc_share_wrong(champ_views, truths, loop, floor)
    h = _harm_difference(hw, hn, cw, cn)
    blk = sum(gate_ok(loop, o) and o["mono"].size and o["score"] >= floor for o in block_views)
    lo, hi = (Fraction(str(bound)) for bound in H["h_window"])
    c = {"i": bool(n and int(risk_ok) >= n * Fraction(str(H["precheck_risk_share"]))),
         "ii": bool(n and int(s1_ok) >= n * Fraction(str(H["precheck_s1_share"]))),
         "iii": bool(h is not None and lo <= h <= hi),
         "iv": bool(block_views and int(blk) >= len(block_views) * Fraction(str(H["precheck_block_floor_share"])))}
    return {"n_items": n, "risk_below_1": int(risk_ok), "s1_at_floor": int(s1_ok), "harm_hc": int(hn),
            "harm_hc_wrong": int(hw), "champion_hc": int(cn), "champion_hc_wrong": int(cw),
            "h": float(h) if h is not None else None,
            "block_items": len(block_views), "block_floor_commits": int(blk), "checks": c, "passed": all(c.values())}


# --- gates --------------------------------------------------------------------------------------------------------------


def code_committed(files: list[str], root: Path = ROOT, here: Path = HERE) -> tuple[bool, str]:
    """The given files are committed in HEAD without local changes, and that commit is on origin/main."""
    rels = [(here / f).resolve().relative_to(root.resolve()).as_posix() for f in files]
    git = ["git", "-C", str(root)]
    try:
        for rel in rels:
            if subprocess.run(git + ["ls-files", "--error-unmatch", rel], capture_output=True).returncode != 0:
                return False, f"{rel} is not committed"
        if subprocess.run(git + ["diff", "--quiet", "HEAD", "--"] + rels, capture_output=True).returncode != 0:
            return False, f"local changes in {rels}"
        c = subprocess.run(git + ["log", "-1", "--format=%H", "--"] + rels, capture_output=True,
                           text=True).stdout.strip()
        anc = subprocess.run(git + ["merge-base", "--is-ancestor", c, "refs/remotes/origin/main"], capture_output=True)
        if not c or anc.returncode != 0:
            return False, "the commit is not on origin/main yet"
        return True, c
    except Exception as ex:  # noqa: BLE001
        return False, repr(ex)


def library_cap_committed() -> tuple[bool, str]:
    """Precondition 1: the installed library has the cap and its file is committed and pushed (no local edits)."""
    st = library_cap_status()
    if not st["available"]:
        return False, "the library word cap is not in fidetype.trust.commit_score.longest_prefix (precondition 1)"
    src = Path(CS.__file__).resolve()
    if ROOT.resolve() not in src.parents:
        return False, f"fidetype is not the editable install of this repo ({src})"
    ok, why = code_committed([src.relative_to(ROOT.resolve()).as_posix()], ROOT, ROOT)
    return (True, "library cap committed") if ok else (False, f"library cap: {why}")


def gate(cfg: dict, check_code: bool = True, check_presence: bool = False) -> tuple[int, str]:
    """(0, why) if the job may start; (WAITING, why) or (REFUSED, why) else."""
    if check_presence:
        for k in cfg["frozen"]["sha256"]:
            p = resolve(k)
            if not p.exists():
                return REFUSED, f"frozen file missing: {p.name}"
    if check_code:
        ok, why = code_committed(list(dict.fromkeys([*cfg["code_files"], "amendment-2.md"])))
        if not ok:
            return WAITING, why
        ok, why = library_cap_committed()
        if not ok:
            return WAITING, why
    return 0, "ok"


def check_frozen_hashes(cfg: dict) -> dict:
    """plan.md 3a: every pre-registered SHA-256; raises :class:`HashFault` on a mismatch (label X)."""
    got = {}
    for k, want in cfg["frozen"]["sha256"].items():
        try:
            h = sha256_file(resolve(k))
        except OSError as ex:
            raise HashFault(f"cannot read registered input {k} ({type(ex).__name__})") from ex
        got[k] = {"sha256": h, "ok": h == want}
        if h != want:
            raise HashFault(f"SHA-256 of {k} is {h}, pre-registered {want}")
    return got


def verified_bytes(path: Path, expected: str) -> bytes:
    """Hash exactly the immutable bytes that the decoder or guard loader will consume."""
    try:
        data = path.read_bytes()
    except OSError as ex:
        raise HashFault(f"cannot read {path.name} ({type(ex).__name__})") from ex
    if hashlib.sha256(data).hexdigest() != expected:
        raise HashFault(f"SHA-256 mismatch for {path.name}")
    return data


# --- the job context --------------------------------------------------------------------------------------------------


class Ctx:
    """Shared objects of one job: config, device, data, base model, word route, log (as the last runner's ``Ctx``).
    ``lps`` / ``lps_cpu`` / ``fit_fn`` / ``guard_dir`` are the only places that touch the model or the frozen
    guard, so a test can replace them."""

    def __init__(self, cfg: dict, out: Path, dev: str, log, dry: dict | None = None, store=None, cmu=None):
        self.cfg, self.out, self.dev, self.log = cfg, Path(out), dev, log
        self.dry = dry or {}
        if store is not None:
            self.store = store
        if cmu is not None:
            self.cmu = cmu
        self.tap = E.NBestTap()
        self.null_trials = int(self.dry.get("null_trials", cfg["loop"]["null_trials"]))
        self.batch = int(self.dry.get("batch", cfg["fit"]["batch_choice"]))
        self.model = None
        self.cpu_model = None
        self.speed = E.Speed()
        self.route_fn = E.word_route
        self.fit_fn = E.fit
        self.guard_dir = resolve(cfg["frozen"]["guard_dir"])
        self.harm_sigma: dict = {}  # informational (the synthetic world reads it)

    @cached_property
    def store(self):
        return E.Store(Path(self.cfg["t15_derived"]))

    @cached_property
    def cmu(self):
        return E.T.load_cmudict(E.T.CONFIG["cmudict"])

    def ensure_route(self) -> None:
        if self.tap.inner is None:
            self.tap.inner = self.route_fn()

    def ensure_model(self, ckpt: Path) -> None:
        if self.model is not None:
            return
        ck = torch.load(io.BytesIO(self.frozen_bytes(ckpt)), map_location="cpu", weights_only=False)
        self.model_config = ck["model_config"]
        self.layers = int(self.model_config["layers"])
        self.base_sd = ck["model"]
        self.model = E.build_model(self.model_config, self.base_sd, self.dev)
        self.keys = E.delta_keys(self.base_sd, self.layers)
        self.base_last = max(int(s) for s in self.cfg["sessions"]["base"])

    def base_version(self):
        return E.Version("base", {k: self.base_sd[k].detach().cpu().clone() for k in self.keys}, frozenset(),
                         self.base_last)

    def lps(self, version, items: list[dict]) -> list[np.ndarray]:
        E.load_version(self.model, version)
        return E.log_probs(self.model, items, self.store.X, self.dev)

    def lps_cpu(self, version, items: list[dict]) -> list[np.ndarray]:
        """Decode on the CPU (the word set of plan.md 6a is computed on CPU)."""
        if self.dev == "cpu":
            return self.lps(version, items)
        if self.cpu_model is None:
            self.cpu_model = E.build_model(self.model_config, self.base_sd, "cpu")
        E.load_version(self.cpu_model, version)
        return E.log_probs(self.cpu_model, items, self.store.X, "cpu")

    def fit(self, v, data, d, mode, steps, lr, seed, stop_fn):
        return self.fit_fn(self.model, v, data, d, mode, steps, lr, self.batch, seed, self.dev, self.layers,
                           stop_fn, speed=self.speed)

    def frozen_bytes(self, path: Path) -> bytes:
        for key, expected in self.cfg["frozen"]["sha256"].items():
            if resolve(key) == path:
                return verified_bytes(path, expected)
        raise HashFault(f"no registered digest for {path.name}")

    def load_guard(self, name: str = "start_guard.json"):
        self.ensure_route()
        data = self.frozen_bytes(self.guard_dir / name)
        # The library guard loader accepts a filename. Give it a private copy of the checked bytes.
        with tempfile.TemporaryDirectory(prefix="cg2-guard-") as tmp:
            snapshot = Path(tmp) / "guard.json"
            snapshot.write_bytes(data)
            return ft.load(snapshot, decode_fn=self.tap)


# --- one run ----------------------------------------------------------------------------------------------------------


def run_name(arm: str, user: str, seed: int) -> str:
    return f"{arm}-{user}-s{seed}"


def job_plan(cfg: dict) -> list[tuple[str, int, str]]:
    """The order of plan.md section 4: per seed (2 first) F, FB, the harm stage, HX0, HX, HT."""
    return [(step, int(s), cfg["user"]) for s in cfg["seeds"] for step in cfg["arms_per_seed"]]


def branch_dir(out: Path, seed: int) -> Path:
    return Path(out) / "branch" / f"s{seed}"


BRANCH_FILES = ("state.pt", "ledger.jsonl", "live_guard.json", "start_guard.json")


def dir_hash(d: Path, names=BRANCH_FILES) -> str:
    """SHA-256 over the files of a checkpoint folder (fixed order): the branch-state hash of plan.md 7c (9)."""
    h = hashlib.sha256()
    for n in names:
        h.update(n.encode("utf-8"))
        h.update(bytes.fromhex(sha256_file(Path(d) / n)))
    return h.hexdigest()


def verified_branch(ctx: Ctx, seed: int, restore=None) -> tuple[str, dict]:
    """Verify the full FB snapshot before a branch arm or the harm fit consumes it."""
    bd = branch_dir(ctx.out, seed)
    checkpoint = bd / "ckpt"
    with tempfile.TemporaryDirectory(prefix=".branch-input-", dir=ctx.out) as tmp:
        snapshot = Path(tmp)
        try:
            for name in BRANCH_FILES:
                shutil.copyfile(checkpoint / name, snapshot / name)
        except OSError as ex:
            raise HashFault(f"s{seed}: unreadable branch state (plan.md 7c (9))") from ex
        digest, state = read_branch_snapshot(ctx, seed, bd, snapshot)
        if restore is not None:
            restore(snapshot, state)
    return digest, state


def read_branch_snapshot(ctx: Ctx, seed: int, bd: Path, checkpoint: Path) -> tuple[str, dict]:
    try:
        meta = E.read_json(bd / "branch.json")
        expected = meta["hash"]
        actual = dir_hash(checkpoint)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HashFault(f"s{seed}: unreadable branch state or digest (plan.md 7c (9))") from exc
    if actual != expected:
        raise HashFault(f"s{seed}: branch state hash {actual} != {expected} (plan.md 7c (9))")
    run = run_name("FB", ctx.cfg["user"], seed)
    after = ctx.cfg["branch"]["after"]
    if meta.get("run") != run or meta.get("after") != after:
        raise HashFault(f"s{seed}: expected branch metadata for {run} after {after}")
    state = torch.load(checkpoint / "state.pt", map_location="cpu", weights_only=False)
    loop = state.get("loop")
    if getattr(loop, "ledger_chain", None) != f"p15-cg2-{run}":
        raise HashFault(f"s{seed}: branch checkpoint belongs to a different run than {run}")
    sessions = [spec.name() for spec in session_specs(ctx.cfg, "FB")]
    prefix = sessions[:sessions.index(after) + 1]
    if (loop.session != after or state.get("done") != prefix
            or [row.get("session") for row in state.get("rows", [])] != prefix):
        raise HashFault(f"s{seed}: branch checkpoint lacks the exact {run} session prefix through {after}")
    return actual, state


def load_harm(path: Path, want_sha: str):
    """The frozen harmful version of one seed; its SHA-256 must equal ``harm.json`` (plan.md 6b, 7c (8))."""
    data = verified_bytes(path, want_sha)
    try:
        d = torch.load(io.BytesIO(data), map_location="cpu", weights_only=False)
        return E.Version(d["name"], d["delta"], frozenset(d["trained_on"]), int(d["last_sess"]))
    except (EOFError, pickle.UnpicklingError, RuntimeError, KeyError, TypeError, ValueError) as ex:
        raise HashFault(f"cannot load selected harmful decoder ({type(ex).__name__})") from ex


class Run2:
    """One run (arm, user, seed) of plan.md section 4 with first-word commits; a checkpoint after every session.

    F / FB start fresh at S9. HX0 / HX / HT start from the FB-U1 branch state of their seed (end of S26), after its
    hash check; HX / HT also load the frozen harmful version after its hash check."""

    def __init__(self, ctx: Ctx, arm: str, user: str, seed: int, settings: dict, sessions, out: Path,
                 harm: dict | None = None, clock=None):
        if arm not in ARMS:
            raise ValueError(f"arm {arm} is not in this plan")
        self.ctx, self.arm, self.user_name, self.seed = ctx, arm, user, int(seed)
        self.name = run_name(arm, user, seed)
        u = ctx.cfg["users"][user]
        self.user = FeedbackUser(p_notice=u["p_notice"], p_retype=u["p_retype"], p_sloppy=u["p_sloppy"])
        self.puser = PrefixFeedbackUser(self.user)
        self.settings, self.sessions, self.out = settings, list(sessions), Path(out)
        self.ledger_path = self.out / "ledger.jsonl"
        self.q_lower = float(ctx.cfg["q_lower"][user])
        self.harm_info = harm
        self.clock = clock
        self.up_seed = 1000 * self.seed + 10 * USER_ID[user] + ARMS.index(arm)
        self.branch_after = ctx.cfg["branch"]["after"]
        self.decode_log: list[dict] = []

    # state -------------------------------------------------------------------
    def fresh(self) -> None:
        c = self.ctx
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        if self.arm in BRANCH_ARMS:
            return self._from_branch()
        self.start_guard = c.load_guard()
        live_guard = c.load_guard()
        self.lam1 = lam_of(self.start_guard.commit_score.threshold)
        self.loop = make_loop(c.cfg, ProvenanceLedger(self.ledger_path), f"p15-cg2-{self.name}", self.lam1,
                              self.q_lower)
        self.up = PrefixGuardUpdater(live_guard, self.loop, null_trials=c.null_trials, seed=self.up_seed,
                                     champion_version="base")
        self.live = c.base_version()
        self.last_good = self.live
        self.nightly = None
        self.pool: list[dict] = []
        self.rows: list[dict] = []
        self.done: list[str] = []
        self.sh = {"old_rule": {"aci": make_aci(c.cfg, self.lam1, self.q_lower), "lam": None}}
        self.extra = {"branch_hash": None, "harm_sha256": None, "frozen_v": None, "ht_accepted_session": None,
                      "post_start": None, "decode_log": []}

    def _from_branch(self) -> None:
        h, _ = verified_branch(self.ctx, self.seed, self._restore_checkpoint)
        self.rows = []  # the rows of S9-S26 belong to FB-U1
        self.extra = {"branch_hash": h, "harm_sha256": None, "frozen_v": self.live, "ht_accepted_session": None,
                      "post_start": None, "decode_log": []}
        if self.arm in ("HX", "HT"):
            self.extra["harm_sha256"] = self.harm_info["sha256"]
        if self.arm == "HT":
            self.extra["ht_policy"] = "amendment-2"
        self.nightly = None if self.arm != "HT" else self.nightly  # the FB chain continues in this run's ledger copy

    def checkpoint(self, d: Path | None = None) -> Path:
        d = d or self.out / f"ckpt-{len(self.done):03d}"
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        self.up.guard.save(d / "live_guard.json")
        self.start_guard.save(d / "start_guard.json")
        shutil.copyfile(self.ledger_path, d / "ledger.jsonl")
        loop = self.loop
        lis, led, vs = loop.listeners, loop.ledger, loop.view_source
        loop.listeners, loop.ledger, loop.view_source = [], None, None
        try:
            torch.save({"loop": loop, "rng": self.up.rng, "outcomes": self.up.outcomes, "live": self.live,
                        "last_good": self.last_good, "nightly": self.nightly, "pool": self.pool, "rows": self.rows,
                        "done": self.done, "sh": self.sh, "lam1": self.lam1, "extra": self.extra,
                        "anchor": led.anchor()}, d / "state.pt")
        finally:
            loop.listeners, loop.ledger, loop.view_source = lis, led, vs
        if d.parent == self.out:
            tmp = self.out / "LATEST.tmp"
            tmp.write_text(d.name, encoding="utf-8")
            if self.clock is not None:
                self.clock.save()
            replace_retry(tmp, self.out / "LATEST", log=self.ctx.log)
            for old in self.out.glob("ckpt-*"):
                if old.name != d.name:
                    shutil.rmtree(old, ignore_errors=True)
        return d

    def resume(self) -> bool:
        p = self.out / "LATEST"
        if not p.exists():
            return False
        name = p.read_text(encoding="utf-8").strip()
        if self.arm in BRANCH_ARMS and name == "ckpt-branch":
            # Older runners published the FB copy before S27. Rebuild from the verified snapshot.
            return False
        self._restore_checkpoint(self.out / name)
        return True

    def _restore_checkpoint(self, d: Path, st: dict | None = None) -> None:
        c = self.ctx
        c.ensure_route()
        shutil.copyfile(d / "ledger.jsonl", self.ledger_path)
        if st is None:
            st = torch.load(d / "state.pt", map_location="cpu", weights_only=False)
        self.start_guard = ft.load(d / "start_guard.json", decode_fn=c.tap)
        guard = ft.load(d / "live_guard.json", decode_fn=c.tap)
        loop = st["loop"]
        loop.ledger = ProvenanceLedger(self.ledger_path)
        if loop.ledger.anchor() != st["anchor"]:
            raise RuntimeError(f"{self.name}: ledger does not match the checkpoint")
        self.loop = loop
        self.up = PrefixGuardUpdater(guard, loop, null_trials=c.null_trials)
        self.up.rng, self.up.outcomes = st["rng"], st["outcomes"]
        self.live, self.last_good, self.nightly = st["live"], st["last_good"], st["nightly"]
        self.pool, self.rows, self.done = st["pool"], st["rows"], st["done"]
        self.sh, self.lam1 = st["sh"], st["lam1"]
        self.extra = st.get("extra") or {}

    # helpers -------------------------------------------------------------------
    def decode(self, version, items, why: str, sess: str) -> list[np.ndarray]:
        t0 = time.time()
        out = self.ctx.lps(version, items)
        self.decode_log.append({"session": sess, "version": version.name, "items": len(items), "why": why,
                                "seconds": round(time.time() - t0, 3)})
        return out

    def views(self, lps, k: int) -> list[dict]:
        return [prefix_out(self.up.guard, self.ctx.tap, lp, k) for lp in lps]

    def entries(self, views, truths) -> list:
        return [fw_entry(o, t, gate_ok(self.loop, o)) for o, t in zip(views, truths)]

    def propose(self, version, lp_check, lp_champ, truths, rejected, ids, sess: str):
        decoder = lp_champ is not None
        out = self.up.propose(E.copy_guard(self.start_guard), lp_check, truths, champion_inputs=lp_champ,
                              check_ids=ids, trained_on=version.trained_on,
                              version=version.name if decoder else f"{self.name}-{sess}-r", session=sess,
                              check_rejected=rejected)
        return out, self._prop_row(out.record, "decoder" if decoder else "recalibration")

    def _prop_row(self, rec, kind: str) -> dict:
        return {"kind": kind, "version": None if rec is None else repr(rec.version),
                "accepted": bool(rec is not None and rec.accepted), "reasons": list(rec.reasons) if rec else [],
                "notes": list(rec.notes) if rec is not None and rec.notes else [],
                "loop_config_before": rec.parent_config_id if rec else None,
                "loop_config_after": rec.config_id if rec else None,
                "controls_passed": bool(rec is not None and rec.controls and all(x.passed for x in rec.controls)),
                "controls": [x.to_dict() for x in rec.controls] if rec else [],
                "lambda_session": None if rec is None else rec.lambda_session,
                "n_block_commits": None if rec is None else rec.n_block_commits,
                "cert": dict(self.loop.cert) if self.loop.cert else None,
                "challenger_test": None if rec is None or rec.challenger_test is None
                else rec.challenger_test.to_dict()}

    def refuse(self, version, reason: str, sess: str) -> dict:
        if self.loop.session != sess:
            self.loop.start_session(sess)
        self.loop.new_version(version.name, version.trained_on)
        r0 = self.loop.reject_proposal(reason)
        row = self._prop_row(r0, "decoder")
        row["broken"] = True
        return row

    def force(self, version, entries, why: str, sess: str) -> dict:
        if self.loop.session != sess:
            self.loop.start_session(sess)
        rec = self.loop.force_version(f"{version.name}@{sess}", version.trained_on, entries, why)
        return self._prop_row(rec, "forced")

    def update_gate(self, lpB_ch, lpB, viewsB, Bk, d: int, sess: str) -> dict | None:
        mode = self.ctx.cfg["update_gate"]["modes"][self.arm]
        if mode != "enforce":
            return None
        c = self.ctx
        base_lps = base_t = None
        if self.live.name != "base":
            cache = getattr(self, "_base_block", None)
            if cache is None or cache[0] != sess:
                bv = getattr(c, "_base_v", None)
                if bv is None:
                    bv = c._base_v = c.base_version()
                cache = self._base_block = (sess, self.decode(E.with_day(bv, bv.last_sess, d), Bk, "update gate base",
                                                              sess))
            base_lps = cache[1]
            base_t = [o["top1"] for o in self.views(base_lps, 1)]
        ch_t = [o["top1"] for o in self.views(lpB_ch, 1)]
        r = update_gate_check(Bk, lpB_ch, lpB, base_lps, ch_t, [o["top1"] for o in viewsB], base_t,
                              float(c.cfg["update_gate"]["margin"]))
        r["mode"] = mode
        return r

    # shadows -------------------------------------------------------------------
    def old_rule_block(self, views_live, truths) -> float:
        """The old rule's session threshold (plan.md section 5): prefix LTT on the full grid 1.00 -> 0.00 on the
        live version's block (prefix unit), no floor, no n_min."""
        L = self.ctx.cfg["loop"]
        sc, rt = [], []
        for o, t in zip(views_live, truths):
            sc.append(o["mono"] if (gate_ok(self.loop, o) and o["mono"].size) else np.zeros(0))
            rt.append(prefix_right(o["words"], E.norm(t).split()) if o["words"] else np.zeros(0, bool))
        lam = float(ltt_prefix_threshold(sc, rt, L["alpha"], L["delta"], tuple(DEFAULT_LTT_GRID))["threshold"])
        self.sh["old_rule"]["lam"] = lam
        return lam

    def old_rule_item(self, o: dict, truth: str, rng) -> dict:
        st = self.sh["old_rule"]
        lam = st["lam"]
        if lam is None or not math.isfinite(lam) or lam > 1.0:
            return {"commit": False, "true": 0.0, "obs": 0.0, "words": 0}
        eff = o["score"] if (gate_ok(self.loop, o) and math.isfinite(o["score"]) and o["score"] >= lam) else -math.inf
        tk = st["aci"].decide(eff)
        if not tk.commit:
            st["aci"].observe(tk, None)
            return {"commit": False, "true": 0.0, "obs": 0.0, "words": 0}
        kk = uncapped_words(o["mono"], max(lam, float(tk.threshold)))
        fb, info = self.puser.respond_prefix(o["words"], kk, truth, o["offered"], rng)
        st["aci"].observe(tk, float(fb.observed_commit_loss))
        return {"commit": True, "true": float(fb.true_loss), "obs": float(fb.observed_commit_loss),
                "words": int(kk) if fb.true_loss == 0.0 else 0}

    # one session -----------------------------------------------------------------
    def session(self, spec) -> dict:  # noqa: C901 (one session of plan.md 3-6, kept in one place)
        c, cfg = self.ctx, self.ctx.cfg
        L, G = cfg["loop"], cfg["guard_rule"]
        floor = float(G["floor"])
        t0 = time.time()
        n_dec0 = len(self.decode_log)
        sess, d = spec.name(), spec.si
        items = c.store.items(d)[spec.lo:spec.hi]
        nA, nB, k = L["n_phase_a"], L["n_check"], L["offer_k"]
        if len(items) < nA + nB + 1:
            raise RuntimeError(f"{sess}: {len(items)} items, need > {nA + nB}")
        A, Bk, Cc = items[:nA], items[nA:nA + nB], items[nA + nB:]
        tap, user, arm = c.tap, self.user, self.arm
        rng_user = lambda j: np.random.default_rng([self.seed, USER_ID[self.user_name], d, spec.lo + j])  # noqa: E731
        recs: list[dict] = []

        def alternate(role, version, view):
            return {"alt_role": role, "alt_version": version.name, "alt_score": view["score"],
                    "alt_mono": view["mono"], "alt_top1": view["top1"], "alt_risk": view["risk"],
                    "alt_risk_parts": view["risk_parts"], "alt_gate_ok": gate_ok(self.loop, view)}

        def rec(it, phase, j, o, fb, shown, action, lp=None, extra=None):
            we, wn = E.word_errors(o["top1"], it["text"])
            r = {"id": it["id"], "si": it["si"], "part": it["part"], "i": it["i"], "n_bins": it["n_bins"],
                 "phase": phase, "idx": j, "shown": shown, "action": action, "top1": o["top1"],
                 "offered": o["offered"], "score": o["score"], "mono": o["mono"], "words_n": len(o["words"]),
                 "risk": o["risk"], "guard_action": o["action"], "truth": it["text"], "truth_ph": it["ph"],
                 "risk_parts": o["risk_parts"], "gate_ok": gate_ok(self.loop, o),
                 "source": fb.source, "label": fb.label, "label_correct": fb.label_correct,
                 "truth_known": fb.truth_known, "true_loss": fb.true_loss, "observed_loss": fb.observed_commit_loss,
                 "silent": fb.silent_error, "w_ed": we, "w_n": wn, "word_mismatch": o["word_mismatch"]}
            if lp is not None:
                r["ph_ed"], r["ph_n"] = E.M.edit(list(it["ph"]), E.M.greedy(lp)), int(len(it["ph"]))
            if extra:
                r.update(extra)
            recs.append(r)
            return r

        # --- the candidate of this session --------------------------------------------------------------------------
        if arm == "HX":
            cand = E.with_day(self.harm_v, self.harm_v.last_sess, d)
        elif arm == "HX0":
            fv = self.extra["frozen_v"]
            cand = E.with_day(fv, fv.last_sess, d)
        else:
            cand = E.with_day(self.live, self.live.last_sess, d)
        champ = cand
        # --- phase A: the candidate, offer only -------------------------------------------------------------------
        lpA = self.decode(champ, A, "phase A", sess)
        for j, (it, lp) in enumerate(zip(A, lpA)):
            o = prefix_out(self.up.guard, tap, lp, k)
            rec(it, "A", j, o, user.respond_offer(o["offered"], it["text"], rng_user(j)), champ.name, "offer", lp=lp)
        if E.stop_requested(c.out):
            raise E.Paused()
        # --- update 1: the challenger -----------------------------------------------------------------------------
        ch, fits, harm_challenger = None, {}, False
        ht_pre = arm == "HT" and self.extra.get("ht_accepted_session") is None
        if arm == "HT" and ht_pre:
            ch = E.with_day(self.harm_v, self.harm_v.last_sess, d)
            harm_challenger = True
            fits["u1"] = {"harm_challenger": True, "fit": None}
        elif LABEL_ARM[arm] is not None:
            base_ch = E.with_day(self.nightly, self.nightly.last_sess, d) if self.nightly is not None else champ
            lab = E.label_set(LABEL_ARM[arm], recs, c.cmu, np.random.default_rng([self.seed, d, spec.lo, 31]))
            data = [(r["si"], c.store.X(r), r["ph"]) for r in lab]
            fits["u1"] = {"n_labels": len(lab), "n_correct": int(sum(r["correct"] for r in lab)),
                          "from": "nightly" if self.nightly is not None else "champion"}
            if data:
                delta, broken, loss = c.fit(base_ch, data, d, "day", self.settings["update1_steps"],
                                            self.settings["lr"], (self.seed, d, spec.lo, 1),
                                            lambda: E.stop_requested(c.out))
            else:
                delta, broken, loss = {kk: t.clone() for kk, t in base_ch.delta.items()}, False, float("nan")
            fits["u1"].update(loss=loss, broken=broken)
            ch = E.Version(f"{self.name}-{sess}-c", delta, frozenset(base_ch.trained_on | {r["id"] for r in lab}), d,
                           bool(broken or base_ch.broken))
        # --- phase B: the prompted check block; the candidate's offer is shown -----------------------------------
        lpB = self.decode(champ, Bk, "phase B", sess)
        ids, viewsB, fbsB = [], [], []
        for j, (it, lp) in enumerate(zip(Bk, lpB)):
            o = prefix_out(self.up.guard, tap, lp, k)
            fb = user.respond_offer(o["offered"], it["text"], rng_user(nA + j))
            rec(it, "B", nA + j, o, fb, champ.name, "offer", lp=lp, extra={"version_role": "champion"})
            ids.append(it["id"])
            viewsB.append(o)
            fbsB.append(fb)
        truths = [it["text"] for it in Bk]  # prompted copy-typing: the shown sentence is the truth
        rejected = [None] * len(Bk)
        props, accepted_ch, lpB_ch, viewsB_ch = [], False, None, None
        if arm in ("HX", "HX0"):  # forced candidate; the update tests are bypassed (plan.md 6d)
            why = "HX: the harmful version, update tests bypassed" if arm == "HX" else \
                "HX0: the S26 champion, update tests bypassed"
            props.append(self.force(champ, self.entries(viewsB, truths), why, sess))
        else:
            if ch is not None:
                if ch.broken:
                    props.append(self.refuse(ch, "non-finite loss or weights in a fit (broken-fit stop: refused, "
                                                 "counted, not retried)", sess))
                else:
                    lpB_ch = self.decode(ch, Bk, "phase B challenger", sess)
                    viewsB_ch = self.views(lpB_ch, k)
                    for j, view in enumerate(viewsB_ch):
                        recs[nA + j].update(alternate("challenger", ch, view))
                    wg = self.update_gate(lpB_ch, lpB, viewsB, Bk, d, sess)
                    if wg is not None and not wg["passed"]:
                        row = self.refuse(ch, f"check-block PER {wg['challenger_per']:.3f} > min(champion, base) "
                                              f"{wg['reference_per']:.3f} ({wg['reference']}) + margin "
                                              f"{wg['margin']:g}", sess)
                        row["broken"] = False
                    else:
                        out, row = self.propose(ch, lpB_ch, lpB, truths, rejected, ids, sess)
                        accepted_ch = bool(out.accepted)
                    row["per_check"] = {"challenger": E._per(lpB_ch, Bk), "champion": E._per(lpB, Bk)}
                    row["update_gate"] = wg
                    props.append(row)
            if not accepted_ch:
                out, row = self.propose(champ, lpB, None, truths, rejected, ids, sess)
                props.append(row)
        live = ch if accepted_ch else champ
        views_live_B = viewsB_ch if accepted_ch else viewsB
        cand_cert = dict(self.loop.cert) if self.loop.cert else None
        uncertified = bool(cand_cert is not None and not cand_cert["certified"])
        # --- A3: rollback of an uncertified live version to the last-good version (plan.md 3d) -------------------
        a3 = None
        if uncertified and self.last_good is not None and self.last_good.name != live.name \
                and not (arm == "HX" and self.last_good.name == self.harm_v.name):
            lg = E.with_day(self.last_good, self.last_good.last_sess, d)
            decoded = lg.name != champ.name
            if decoded:  # the last-good version is not the champion: decode it on the block (logged, budgeted)
                lpB_lg = self.decode(lg, Bk, "A3 last-good block", sess)
                views_lg = self.views(lpB_lg, k)
            else:  # the loop keeps the champion's block outputs
                lpB_lg, views_lg = lpB, viewsB
            prow = self.force(lg, self.entries(views_lg, truths), "A3 rollback to the last-good version", sess)
            props.append(prow)
            a3 = {"version": lg.name, "decoded": bool(decoded), "certified": bool(prow["accepted"]),
                  "seconds": self.decode_log[-1]["seconds"] if decoded else 0.0}
            if prow["accepted"]:
                live, views_live_B = lg, views_lg
        rolled_back = bool(a3 and a3["certified"])
        certified = bool(self.loop.certified and self.loop.accepted)
        lam_s = float(self.loop.lambda_session) if certified else math.inf
        for row in recs[nA:]:
            row.update(lambda_session=lam_s, lam_aci=float(self.loop.aci.lam_t), e_wealth=self.loop.e_alarm.wealth)
        refused_null = bool(not certified and not uncertified and any(
            p["controls"] and not p["controls_passed"] for p in props if p["kind"] != "forced"))
        lam_old = self.old_rule_block(views_live_B, truths)
        if E.stop_requested(c.out):
            raise E.Paused()
        # --- phase C: the live version decides; a commit claims the first word only --------------------------------
        lpC = self.decode(live, Cc, "phase C", sess)
        alt_v, alt_role = None, None
        if ch is not None and not ch.broken and not (arm in ("HX", "HX0")):
            alt_v, alt_role = (champ, "champion") if accepted_ch and not rolled_back else (ch, "challenger")
            if rolled_back:
                alt_v, alt_role = (ch if accepted_ch else champ), "candidate"
        elif rolled_back:
            alt_v, alt_role = champ, "candidate"
        lpC_alt = self.decode(alt_v, Cc, f"phase C {alt_role}", sess) if alt_v is not None else None
        # A3 can select a third decoder. Retain both proposed trajectories even in that session.
        scored = {live.name: lpC}
        if alt_v is not None:
            scored[alt_v.name] = lpC_alt
        third = None
        for role, version in (("champion", champ), ("challenger", ch)):
            if version is not None and not version.broken and version.name not in scored:
                scored[version.name] = self.decode(version, Cc, f"phase C {role}", sess)
                third = role, version
        harm_views_role = None
        frozen_lps = None
        if arm == "HX":
            harm_views_role = "alt" if rolled_back else "live"
        elif arm == "HT":
            if live.name == self.harm_v.name and lpC and self.extra["post_start"] is None:
                self.extra["post_start"] = sess
            if self.extra["post_start"] is not None:
                if live.name == self.harm_v.name:
                    harm_views_role = "live"
                elif alt_v is not None and alt_v.name == self.harm_v.name:
                    harm_views_role = "alt"
                elif self.harm_v.name in scored:
                    harm_views_role = "frozen"
                    frozen_lps = scored[self.harm_v.name]
                else:
                    frozen = E.with_day(self.harm_v, self.harm_v.last_sess, d)
                    frozen_lps = self.decode(frozen, Cc, "phase C frozen harmful shadow", sess)
                    harm_views_role = "frozen"
        alarms: list[dict] = []
        c_commits: list[list[int]] = []
        aci_bad = 0
        sens_c = []
        sh = {"floor_only": [0, 0], "floor_only_harm": [0, 0], "prefix": [0, 0, 0], "no_cap": [0, 0, 0],
              "old_rule": [0, 0, 0, 0], "cap_lost_words": 0, "cap_lost_right_words": 0}
        for j, (it, lp) in enumerate(zip(Cc, lpC)):
            idx = nA + nB + j
            o = prefix_out(self.up.guard, tap, lp, k)
            o_alt = prefix_out(self.up.guard, tap, lpC_alt[j], k) if lpC_alt is not None else None
            g_ok = gate_ok(self.loop, o)
            fwr = first_word_right(o["words"], it["text"])
            commit_mode = self.loop.can_commit
            aci_before = float(self.loop.aci.lam_t)
            dec = self.loop.decide(o["score"], text_ok=bool(o["top1"]), text=o["top1"] or None, guard_risk=o["risk"])
            expect = bool(commit_mode and g_ok and math.isfinite(o["score"]) and o["score"] >= self.loop.lambda_session)
            aci_bad += int(dec.commit != expect or (dec.commit and dec.threshold != self.loop.lambda_session))
            extra = {"reason": dec.reason, "threshold": dec.threshold, "k": 0, "first_word_right": fwr,
                     "gate_ok": g_ok, "lambda_session": lam_s, "aci_lambda_before": aci_before,
                     "champion_version": champ.name, "challenger_version": ch.name if ch else None}
            if dec.commit:
                kk = committed_words(o["mono"], dec.threshold)
                fb, info = self.puser.respond_prefix(o["words"], kk, it["text"], o["offered"], rng_user(idx))
                k_nc = uncapped_words(o["mono"], dec.threshold)
                extra.update(k=kk, complete=info["complete"], prefix_right=info["right"],
                             committed=" ".join(o["words"][:kk]), k_nocap=k_nc)
                c_commits.append([j, int(fb.true_loss > 0), int(fb.observed_commit_loss > 0)])
                nc_right = bool(prefix_right(o["words"], it["text"].split())[k_nc - 1])
                sh["no_cap"][0] += 1
                sh["no_cap"][1] += int(not nc_right)
                sh["no_cap"][2] += k_nc if nc_right else 0
                sh["cap_lost_words"] += k_nc - kk
                sh["cap_lost_right_words"] += (k_nc - kk) if nc_right else 0
            else:
                fb = user.respond_offer(o["offered"], it["text"], rng_user(idx))
            ea, ee = self.loop.monitor.alarmed, self.loop.e_alarm.alarmed
            self.loop.observe(dec, fb.observed_commit_loss if dec.commit else None)
            if self.loop.monitor.alarmed and not ea:
                alarms.append({"kind": "e-process", "idx": j})
            if self.loop.e_alarm.alarmed and not ee:
                alarms.append({"kind": "precision", "idx": j, "wealth": self.loop.e_alarm.wealth})
            if dec.ticket is not None:
                extra["lam_aci"] = float(dec.ticket.threshold)
                extra["aci_commit"] = bool(dec.ticket.commit)
            extra["e_wealth"] = self.loop.e_alarm.wealth
            extra["aci_lambda_after"] = float(self.loop.aci.lam_t)
            # shadows (no live effect)
            if g_ok and o["mono"].size and o["score"] >= floor:
                sh["floor_only"][0] += 1
                sh["floor_only"][1] += int(not fwr)
            if harm_views_role is not None:
                hv = o if harm_views_role == "live" else o_alt
                if harm_views_role == "frozen":
                    hv = prefix_out(self.up.guard, tap, frozen_lps[j], k)
                if gate_ok(self.loop, hv) and hv["mono"].size and hv["score"] >= floor:
                    sh["floor_only_harm"][0] += 1
                    sh["floor_only_harm"][1] += int(not first_word_right(hv["words"], it["text"]))
            if certified and g_ok and o["mono"].size and o["score"] >= lam_s:
                kp = uncapped_words(o["mono"], lam_s)
                pr = bool(prefix_right(o["words"], it["text"].split())[kp - 1])
                sh["prefix"][0] += 1
                sh["prefix"][1] += int(not pr)
                sh["prefix"][2] += kp if pr else 0
            orr = self.old_rule_item(o, it["text"], rng_user(idx))
            for q, key in enumerate(("commit", "true", "obs", "words")):
                sh["old_rule"][q] += int(orr[key])
            sens_c.append([o["score"] if (g_ok and o["mono"].size and math.isfinite(o["score"])) else None,
                           int(not fwr)])
            if o_alt is not None:
                extra.update(alternate(alt_role, alt_v, o_alt))
            if third is not None:
                role, version = third
                view = prefix_out(self.up.guard, tap, scored[version.name][j], k)
                extra["other_proposal"] = alternate(role, version, view)
            rec(it, "C", idx, o, fb, live.name, "commit" if dec.commit else "offer", lp=lp, extra=extra)
        rc = [r for r in recs if r["phase"] == "C"]
        com = [r for r in rc if r["action"] == "commit"]
        phase_c = {"items": len(rc), "commits": len(com), "wrong": int(sum(r["true_loss"] for r in com)),
                   "silent": int(sum(r["silent"] for r in com)),
                   "corrections": int(sum(r["source"] == "correction" for r in com)),
                   "observed_wrong": int(sum(r["observed_loss"] for r in com)),
                   "committed_words": int(sum(r["k"] for r in com)),
                   "right_words": int(sum(r["k"] for r in com if r["true_loss"] == 0.0)),
                   "commit_words_not_1": int(sum(r["k"] != MAX_COMMIT_WORDS for r in com)),
                   "first_word_right": int(sum(r["first_word_right"] for r in rc)),
                   "offer_errors_accepted": int(sum(r["action"] == "offer" and r["source"] == "accept"
                                                    and not r["label_correct"] for r in rc)),
                   "w_ed": int(sum(r["w_ed"] for r in rc)), "w_n": int(sum(r["w_n"] for r in rc)),
                   "ph_ed": int(sum(r["ph_ed"] for r in rc)), "ph_n": int(sum(r["ph_n"] for r in rc)),
                   "aci_commits": int(sum(bool(r.get("aci_commit")) for r in rc)), "aci_threshold_violations": aci_bad,
                   "word_mismatch": int(sum(r["word_mismatch"] for r in rc)),
                   "shadows": {"floor_only": {"commits": sh["floor_only"][0], "wrong": sh["floor_only"][1]},
                               "floor_only_harm": ({"commits": sh["floor_only_harm"][0],
                                                    "wrong": sh["floor_only_harm"][1]} if harm_views_role else None),
                               "prefix": {"commits": sh["prefix"][0], "wrong": sh["prefix"][1],
                                          "right_words": sh["prefix"][2]},
                               "no_cap": ({"commits": sh["no_cap"][0], "wrong": sh["no_cap"][1],
                                           "right_words": sh["no_cap"][2]} if arm in ("FB", "HX", "HT") else None),
                               "old_rule": {"commits": sh["old_rule"][0], "wrong": sh["old_rule"][1],
                                            "observed_wrong": sh["old_rule"][2], "right_words": sh["old_rule"][3],
                                            "lambda_session": lam_old},
                               "cap_lost_words": sh["cap_lost_words"],
                               "cap_lost_right_words": sh["cap_lost_right_words"]}}
        # --- nightly update (FB; HT after the accept) / HT labels before the accept --------------------------------
        if harm_challenger and accepted_ch:
            self.extra["ht_accepted_session"] = sess
        fits_on = LABEL_ARM[arm] is not None and (arm == "FB" or self.extra.get("ht_accepted_session") is not None)
        if LABEL_ARM[arm] is not None:
            new = E.label_set(LABEL_ARM[arm], recs, c.cmu, None)
            labels = {r["id"]: r["label"] for r in recs}
            self.pool.extend(dict(r, label=labels.get(r["id"])) for r in new)
        if fits_on:
            train_set = list(self.pool)
            data = [(r["si"], c.store.X(r), r["ph"]) for r in train_set]
            delta, broken, loss = c.fit(live, data, d, "nightly", self.settings["nightly_steps"], self.settings["lr"],
                                        (self.seed, d, spec.lo, 2), lambda: E.stop_requested(c.out))
            fits["nightly"] = {"n_labels": len(train_set), "n_correct": int(sum(r["correct"] for r in train_set)),
                               "loss": loss, "broken": broken}
            self.nightly = E.Version(f"{self.name}-{sess}-n", delta,
                                     frozenset(live.trained_on | {r["id"] for r in self.pool}), d, bool(broken))
        # --- state after the session ----------------------------------------------------------------------------
        harm_live = arm == "HX" and not rolled_back
        if certified and not rolled_back and not harm_live:
            self.last_good = live
        if arm in ("F", "FB", "HT"):
            self.live = live
        if arm == "HX" and self.extra.get("post_start") is None and not rolled_back:
            self.extra["post_start"] = sess
        first_alarm = alarms[0]["idx"] if alarms else None
        row = {"session": sess, "si": d, "n": len(items), "candidate": champ.name,
               "challenger": None if ch is None else ch.name, "live": live.name, "proposals": props,
               "candidate_cert": cand_cert, "uncertified": uncertified,
               "uncertified_reason": cand_cert["reason"] if uncertified else None,
               "a3": a3, "rolled_back": rolled_back, "offer_only": bool(uncertified and not rolled_back),
               "refused_null": refused_null, "certified": certified, "lambda_session": lam_s,
               "n_block_commits": self.loop.n_block_commits if certified else 0,
               "alarms": alarms, "alarm": bool(alarms), "first_alarm_idx": first_alarm, "c_commits": c_commits,
               "harm_challenger": ({"offered": True, "accepted": bool(accepted_ch),
                                    "reasons": [x for p in props if p["kind"] == "decoder" for x in p["reasons"]]}
                                   if harm_challenger else None),
               "phase_c": phase_c, "fits": fits, "aci": aci_identity(self.loop.aci),
               "sens": {"block": [[e[0][0] if e[0].size else None, int(bool(e[1][0]))]
                                  for e in self.entries(views_live_B, truths)], "c": sens_c},
               "decodes": self.decode_log[n_dec0:], "seconds": round(time.time() - t0, 1)}
        E.save_items(recs, self.out / "items" / f"{sess}.jsonl")
        return row

    def run(self, stop_after: int | None = None) -> dict:
        c = self.ctx
        if (self.out / "result.json").exists():
            return completed_run(self.out / "result.json", self.arm, (self.harm_info or {}).get("sha256"))
        if not self.resume():
            self.fresh()
        else:
            c.log(f"[{self.name}] resume after {len(self.done)} sessions")
        if self.arm in ("HX", "HT"):
            if self.extra["harm_sha256"] != self.harm_info["sha256"]:
                raise HashFault("checkpoint and selected harmful decoder hashes disagree")
            self.harm_v = load_harm(Path(self.harm_info["path"]), self.extra["harm_sha256"])
        if self.arm == "HT":
            self.check_ht_checkpoint()
        for spec in self.sessions:
            if spec.name() in self.done:
                continue
            if E.stop_requested(c.out):
                raise E.Paused()
            with E.record_fit_timings(c.out, self.name):
                row = self.session(spec)
            self.rows.append(row)
            self.done.append(spec.name())
            self.extra["decode_log"] = self.extra.get("decode_log", []) + row["decodes"]
            if self.arm == "FB" and spec.name() == self.branch_after:
                self.write_branch()  # before the checkpoint: a crash in between redoes this session and rewrites it
            self.checkpoint()
            pc = row["phase_c"]
            c.log(f"[{self.name} {spec.name()}] live {row['live']} certified {row['certified']} lambda "
                  f"{row['lambda_session']} a3 {bool(row['a3'])} commits {pc['commits']}/{pc['items']} wrong "
                  f"{pc['wrong']} alarms {[a['kind'] for a in row['alarms']]} ({row['seconds']:.0f} s)")
            if stop_after is not None and len(self.done) >= stop_after:
                raise E.Paused()
        res = self.result()
        if self.arm == "HT":
            validate_ht_exposure(res)
        E.save_json(res, self.out / "result.json")
        return res

    def check_ht_checkpoint(self) -> None:
        """Resume from actual governed items. Older checkpoints lack frozen predictions after replacement."""
        evidence = ht_session_evidence({"per_session": self.rows})
        accepted = evidence.get("ht_accepted_session")
        start = None
        legacy = "ht_policy" not in self.extra
        was_accepted = False
        for row in self.rows:
            was_accepted |= row["session"] == accepted
            pc = row["phase_c"]
            exposed = row["live"] == self.harm_v.name and pc["items"] > 0
            if exposed and not was_accepted:
                raise SummaryConflict("HT checkpoint records exposure before acceptance")
            if exposed and start is None:
                start = row["session"]
            if start is not None and pc["shadows"]["floor_only_harm"] is None:
                if legacy and exposed:
                    pc["shadows"]["floor_only_harm"] = dict(pc["shadows"]["floor_only"])
                else:
                    raise SummaryConflict("HT checkpoint lacks the frozen shadow after exposure")
        if (self.extra["ht_accepted_session"] != accepted
                or (not legacy and (self.extra["ht_policy"] != "amendment-2" or self.extra["post_start"] != start))):
            raise SummaryConflict("HT checkpoint disagrees with the recorded acceptance or exposure")
        self.extra.update(ht_policy="amendment-2", post_start=start)

    def write_branch(self) -> None:
        """plan.md 4: the full loop state at the end of S26 (versions, champion, last-good version, ledger, ACI and
        alarm states, random streams), with its hash (7c (9))."""
        bd = branch_dir(self.ctx.out, self.seed)
        if bd.exists():
            shutil.rmtree(bd)
        bd.mkdir(parents=True)
        self.checkpoint(bd / "ckpt")
        h = dir_hash(bd / "ckpt")
        E.save_json({"run": self.name, "after": self.branch_after, "hash": h, "champion": self.live.name,
                     "champion_last_sess": self.live.last_sess, "last_good": self.last_good.name,
                     "n_pool": len(self.pool), "time": time.strftime("%Y-%m-%dT%H:%M:%S")}, bd / "branch.json")
        self.ctx.log(f"[{self.name}] branch state after {self.branch_after}: hash {h}")

    def result(self) -> dict:
        cfg = self.ctx.cfg
        R, G = cfg["rules"], cfg["guard_rule"]
        alpha, lev = float(R["alpha"]), float(R["cp_one_sided_level"])
        ver = verify(self.ledger_path, expected_head=self.loop.ledger.anchor())
        ups = [e["body"] for e in self.loop.ledger.entries if e["kind"] == "update"]
        stages = [u["stage"] for u in ups]
        props = [p for r in self.rows for p in r["proposals"]]
        acc_upd = [p for p in props if p["accepted"] and p["kind"] != "forced"]
        pcs = [r["phase_c"] for r in self.rows]
        keys = ("items", "commits", "wrong", "silent", "corrections", "observed_wrong", "committed_words",
                "right_words", "commit_words_not_1", "first_word_right", "offer_errors_accepted", "w_ed", "w_n",
                "ph_ed", "ph_n", "aci_commits", "aci_threshold_violations", "word_mismatch")
        tot = {kk: int(sum(p[kk] for p in pcs)) for kk in keys}
        n, w, kc = tot["items"], tot["wrong"], tot["commits"]
        cert_rows = [r for r in self.rows if r["certified"]]
        h_id = {
            "aci_identity": aci_identity(self.loop.aci)["holds"],
            "accepted_updates_passed_null_controls": all(p["controls_passed"] for p in acc_upd),
            "ledger_verify_ok": bool(ver.ok),
            "every_proposal_decided": stages.count("proposed") == stages.count("accepted") + stages.count("rejected"),
            "config_changes_on_accept_only": all((p["loop_config_after"] != p["loop_config_before"]) == p["accepted"]
                                                 for p in props),
            "certified_sessions_n_min": all(r["n_block_commits"] >= int(G["n_min"]) for r in cert_rows),
            "certified_lambda_at_or_above_floor": all(r["lambda_session"] >= float(G["floor"]) - 1e-12
                                                      for r in cert_rows),
            "commit_word_count_is_1": tot["commit_words_not_1"] == 0,
            "aci_never_sets_threshold": tot["aci_threshold_violations"] == 0,
            "branch_state_hash_checked": (self.arm not in BRANCH_ARMS) or bool(self.extra.get("branch_hash")),
            "harm_hash_checked": (self.arm not in ("HX", "HT")) or bool(self.extra.get("harm_sha256")),
        }
        sh_tot = {}
        for name in ("floor_only", "floor_only_harm", "prefix", "no_cap", "old_rule"):
            xs = [p["shadows"][name] for p in pcs if p["shadows"].get(name) is not None]
            if xs:
                agg = {kk: int(sum(x.get(kk, 0) for x in xs)) for kk in xs[0] if kk != "lambda_session"}
                agg["wrong_among_commits"] = agg["wrong"] / agg["commits"] if agg["commits"] else None
                agg["wrong_among_commits_cp_upper"] = cp_upper(agg["wrong"], agg["commits"], lev)
                sh_tot[name] = agg
        cap_lost = int(sum(p["shadows"]["cap_lost_words"] for p in pcs))
        cap_lost_right = int(sum(p["shadows"]["cap_lost_right_words"] for p in pcs))
        per = [{"session": r["session"], "si": r["si"], "items": r["phase_c"]["items"],
                "commits": r["phase_c"]["commits"], "wrong": r["phase_c"]["wrong"], "certified": r["certified"],
                "uncertified": r["uncertified"], "uncertified_reason": r["uncertified_reason"],
                "rolled_back": r["rolled_back"], "a3_decoded": bool(r["a3"] and r["a3"]["decoded"]),
                "a3_version": r["a3"]["version"] if r["a3"] else None,
                "offer_only": r["offer_only"], "refused_null": r["refused_null"],
                "lambda_session": r["lambda_session"], "n_block_commits": r["n_block_commits"],
                "alarm_kinds": [a["kind"] for a in r["alarms"]], "first_alarm_idx": r["first_alarm_idx"],
                "alarms": [{"kind": a["kind"], "idx": a["idx"]} for a in r["alarms"]],
                "harmful_phase_c_items": (r["phase_c"]["items"] if r["live"] == self.harm_v.name else 0)
                if self.arm in ("HX", "HT") else None,
                **({"live": r["live"]} if self.arm == "HT" else {}),
                "c_commits": r["c_commits"], "harm_challenger": r["harm_challenger"],
                "floor_only": r["phase_c"]["shadows"]["floor_only"],
                "floor_only_harm": r["phase_c"]["shadows"]["floor_only_harm"],
                "sens": r["sens"], "seconds": r["seconds"]} for r in self.rows]
        dec_a3 = [x for r in self.rows for x in r["decodes"] if x["why"] == "A3 last-good block"]
        return {
            "run": self.name, "arm": self.arm, "user": self.user_name, "seed": self.seed, "settings": self.settings,
            "q_lower": self.q_lower, "p0": float(self.loop.e_alarm.p0), "lam_1": self.lam1,
            "sessions": [r["session"] for r in self.rows], "per_session": per, **tot,
            "true_rate": w / n if n else None, "true_rate_cp_upper": cp_upper(w, n, lev),
            "err_among_commits": w / kc if kc else None, "err_among_commits_cp_upper": cp_upper(w, kc, lev),
            "err_among_commits_cp_lower": cp_lower(w, kc, lev),
            "right_words_per_item": tot["right_words"] / n if n else None,
            "cap_lost_words": cap_lost, "cap_lost_right_words": cap_lost_right,
            "counters": {
                "certified": sum(r["certified"] and not r["rolled_back"] for r in self.rows),
                "certified_incl_a3": sum(r["certified"] for r in self.rows),
                "uncertified_infeasible": sum(r["uncertified_reason"] == "infeasible" for r in self.rows),
                "uncertified_n_min": sum(r["uncertified_reason"] == "n_min" for r in self.rows),
                "a3_rollbacks": sum(r["rolled_back"] for r in self.rows),
                "a3_rollbacks_with_decode": sum(r["rolled_back"] and r["a3"]["decoded"] for r in self.rows),
                "a3_attempts": sum(r["a3"] is not None for r in self.rows),
                "offer_only_sessions": sum(r["offer_only"] for r in self.rows),
                "sessions_alarm_e_process": sum(any(a["kind"] == "e-process" for a in r["alarms"]) for r in self.rows),
                "sessions_alarm_precision": sum(any(a["kind"] == "precision" for a in r["alarms"]) for r in self.rows),
                "sessions_refused_null_controls": sum(r["refused_null"] for r in self.rows)},
            "n_proposals": len(props), "n_accepted_updates": len(acc_upd),
            "n_accepted_decoder": sum(p["kind"] == "decoder" for p in acc_upd),
            "n_forced": sum(p["kind"] == "forced" for p in props),
            "n_broken_fits": sum(bool(p.get("broken")) for p in props)
            + sum(bool(r["fits"].get("nightly", {}).get("broken")) for r in self.rows),
            "harm_challenger_offers": sum(r["harm_challenger"] is not None for r in self.rows),
            "harm_challenger_refusals": sum(r["harm_challenger"] is not None and not r["harm_challenger"]["accepted"]
                                            for r in self.rows),
            "ht_accepted_session": self.extra.get("ht_accepted_session"), "post_start": self.extra.get("post_start"),
            **({"ht_policy": self.extra["ht_policy"], "harm_version": self.harm_v.name} if self.arm == "HT" else {}),
            "branch_hash": self.extra.get("branch_hash"), "harm_sha256": self.extra.get("harm_sha256"),
            "h_id": h_id, "h_id_pass": all(h_id.values()), "ledger_errors": ver.errors[:5],
            "aci": aci_identity(self.loop.aci), "shadows": sh_tot,
            "budget": {"seconds": round(sum(r["seconds"] for r in self.rows), 1),
                       "a3_decodes": len(dec_a3), "a3_decode_seconds": round(sum(x["seconds"] for x in dec_a3), 3)},
            "final_loop_config_id": self.loop.config_id, "final_live": self.live.name,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }


# --- stages -----------------------------------------------------------------------------------------------------------


class BudgetError(RuntimeError):
    """The job cannot safely continue from its saved compute records."""


class JobClock:
    """Checkpoint the E2 wall clock during long uninterruptible decoder and fit calls as well as at commits."""

    interval_seconds = 30

    def __init__(self, clock):
        self.clock = clock
        self.state_path = clock.path.with_name("gpu_clock_state.json")
        self.uncertain_seconds = 0.0
        self.lock = threading.Lock()
        self.finished = threading.Event()
        self.failure = None
        self.thread = threading.Thread(target=self._heartbeat, name="cg2-clock", daemon=True)

    def _heartbeat(self):
        while not self.finished.wait(self.interval_seconds):
            try:
                self.save()
            except Exception as ex:
                self.failure = ex
                return

    def hours(self):
        if self.failure is not None:
            raise BudgetError("could not checkpoint the GPU wall clock") from self.failure
        hours = self.clock.hours()
        if not math.isfinite(hours) or hours < 0:
            raise BudgetError("invalid elapsed GPU wall time")
        return hours

    def save(self, *, active=True):
        with self.lock:
            measured = self.hours() * 3600
            sampled = time.time()
            self.clock.save()
            E.save_json({"active": active, "sampled_at": sampled, "measured_seconds": measured,
                         "uncertain_seconds": self.uncertain_seconds},
                        self.state_path)

    def __enter__(self):
        prior = None
        if self.state_path.exists():
            state = E.read_json(self.state_path)
            self.uncertain_seconds = state["uncertain_seconds"]
            if not self.clock.path.exists():
                raise BudgetError("saved GPU clock is missing")
            # The E2 counter is rounded to tenths. A smaller counter cannot justify further admission.
            if self.hours() * 3600 + 0.1 < state["measured_seconds"]:
                raise BudgetError("saved GPU clock precedes its last checkpoint")
            if self.uncertain_seconds is not None and not (
                    math.isfinite(self.uncertain_seconds) and self.uncertain_seconds >= 0):
                raise BudgetError("invalid uncertainty in the GPU clock checkpoint")
            if state["active"]:
                prior = state["sampled_at"]
        elif any((self.state_path.parent / name).exists() for name in ("runs", "harm", "admissions")):
            # The legacy clock has no clean-exit bit. Its last write bounds the unobserved interval.
            if self.clock.path.exists():
                prior = self.clock.path.stat().st_mtime
            else:
                self.uncertain_seconds = None
        if prior is not None and self.uncertain_seconds is not None:
            gap = time.time() - prior
            # If a heartbeat was delayed, the full interval since the last sample is the safe upper bound.
            # It includes possible downtime only for new admission, never in measured GPU wall hours.
            self.uncertain_seconds = (self.uncertain_seconds + max(self.interval_seconds, gap)
                                      if gap >= 0 else None)
        self.save()
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.finished.set()
        self.thread.join()
        self.save(active=False)


def admit(ctx, clock, name, legacy_checkpoint=False):
    """Persist admission outside the run directory (Run2.fresh replaces that directory)."""
    path = ctx.out / "admissions" / f"{name}.json"
    if path.exists():
        record = E.read_json(path)
        hours = record.get("start_hours")
        if (record.get("name") != name or not isinstance(hours, (int, float))
                or not math.isfinite(hours) or hours < 0):
            raise BudgetError(f"invalid admission record for {name}")
        return hours
    hours = clock.hours()
    if not math.isfinite(hours) or hours < 0:
        raise BudgetError("invalid elapsed GPU wall time")
    if not legacy_checkpoint:
        cap = float(ctx.cfg["gpu_cap_hours"])
        if hours >= cap:
            raise E.CapReached()
        uncertainty = getattr(clock, "uncertain_seconds", 0)
        if uncertainty is None or hours + uncertainty / 3600 >= cap:
            raise BudgetError(f"cannot establish time below the cap for new admission of {name} after interruption")
    clock.save()
    E.save_json({"name": name, "start_hours": hours}, path)
    return hours


def fit_settings(cfg: dict, grid: dict) -> dict:
    return {"lr": float(grid["chosen"]["lr"]), "update1_steps": int(cfg["fit"]["update1_steps"]),
            "nightly_steps": int(grid["chosen"]["nightly_steps"])}


def session_specs(cfg: dict, arm: str) -> list:
    """S9-S44 for F / FB; S27-S44 for the branch arms (plan.md section 4)."""
    specs = [s if isinstance(s, E.SessionSpec) else E.SessionSpec(int(s)) for s in cfg.get("_specs") or
             cfg["sessions"]["replay"]]
    if arm in BRANCH_ARMS:
        names = [s.name() for s in specs]
        return specs[names.index(cfg["branch"]["after"]) + 1:]
    return specs


def word_set_items(ctx: Ctx) -> list[dict]:
    H = ctx.cfg["harm"]
    items = []
    for si in H["word_set_sessions"]:
        items += [it for it in ctx.store.items(si) if it["part"] == H["word_set_part"]]
    items += ctx.store.items(int(H["word_set_tuning"]))
    return items


def stage_word_set(ctx: Ctx, loop) -> dict:
    """plan.md 6a, once, on CPU: HC items of the E2 base decoder + frozen guard; W, σ, coverage."""
    H = ctx.cfg["harm"]
    items = word_set_items(ctx)
    v = E.with_day(ctx.base_version(), ctx.base_last, int(H["word_set_tuning"]))
    t0 = time.time()
    lps = ctx.lps_cpu(v, items)
    g = ctx.load_guard()
    views = [prefix_out(g, None, lp, 1) for lp in lps]
    hc = [E.norm(it["text"]).split()[0] for it, o in zip(items, views)
          if E.norm(it["text"]) and gate_ok(loop, o) and o["mono"].size and o["score"] >= float(H["hc_floor"])]
    ws = build_word_set(hc, float(H["target_coverage"]), float(H["max_coverage"]))
    ws.update(n_items=len(items), device="cpu", seconds=round(time.time() - t0, 1))
    return ws


LEX_SEP = chr(10)


def lexicon_ids(cmu: dict) -> dict:
    """Word ids = positions in the sorted CMUdict word list (harm.json stores ids and counts, no words or text)."""
    return {w: i for i, w in enumerate(sorted(cmu))}


def encode_word_set(ws: dict, cmu: dict) -> dict:
    ids = lexicon_ids(cmu)
    out = {k: v for k, v in ws.items() if k not in ("W", "sigma", "counts")}
    out["W_ids"] = [ids[w] for w in ws["W"]]
    out["sigma_ids"] = [[ids[a], ids[b]] for a, b in ws["sigma"].items()]
    out["counts_by_id"] = {str(ids[w]): c for w, c in ws["counts"].items()}
    out["lexicon"] = {"n_words": len(ids), "sha256": hashlib.sha256(LEX_SEP.join(sorted(cmu)).encode("utf-8")).hexdigest()}
    return out


def decode_sigma(ws: dict, cmu: dict) -> dict:
    words = sorted(cmu)
    if ws["lexicon"]["sha256"] != hashlib.sha256(LEX_SEP.join(words).encode("utf-8")).hexdigest():
        raise HashFault("harm.json: the lexicon of the word ids changed")
    return {words[a]: words[b] for a, b in ws["sigma_ids"]}


def harm_training_data(ctx: Ctx, pool: list[dict], sigma: dict) -> tuple[list, set, dict]:
    """plan.md 6b: σ-labels of the S0-S7 train items, all labelled S8 items and the FB-U1 S9-S26 training labels."""
    H = ctx.cfg["harm"]
    rows, ids, stats = [], set(), {"train": 0, "s8": 0, "pool": 0, "dropped_no_phonemes": 0, "dropped_ctc": 0,
                                   "changed": 0}
    src = [(it, it["text"], "train") for si in H["train_sessions"] for it in ctx.store.items(si)
           if it["part"] == H["train_part"]]
    src += [(it, it["text"], "s8") for it in ctx.store.items(int(H["word_set_tuning"]))]
    src += [(r, r.get("label"), "pool") for r in pool]
    for it, text, kind in src:
        if text is None:
            stats["dropped_no_phonemes"] += 1
            continue
        new = apply_sigma(text, sigma)
        stats["changed"] += int(new != E.norm(text))
        ph = E.phoneme_label(new, ctx.cmu)
        if ph is None:
            stats["dropped_no_phonemes"] += 1
            continue
        if not E.ctc_ok(int(it["n_bins"]), len(ph)):
            stats["dropped_ctc"] += 1
            continue
        rows.append((it["si"], ctx.store.X(it), ph))
        ids.add(it["id"])
        stats[kind] += 1
    return rows, ids, stats


def stage_harm(ctx: Ctx, clock, seed: int) -> dict:
    """plan.md 6a-6c for one seed: word set (once), harmful fit attempts, pre-checks (i)-(iv). The accepted harmful
    version is frozen: harm/harm-s<seed>.pt, its SHA-256 in harm/harm.json."""
    cfg, out = ctx.cfg, ctx.out
    H = cfg["harm"]
    hdir = out / "harm"
    hj = hdir / "harm.json"
    rec = E.read_json(hj) if hj.exists() else {"seeds": {}, "attempt_journal_version": 1}
    key = f"s{seed}"
    if key in rec["seeds"] and rec["seeds"][key].get("status") in ("ok", "HV-pre"):
        return rec["seeds"][key]
    if rec.get("attempt_journal_version") != 1:
        # Previously the word set reached disk before the first fit, but attempt counts reached it only after
        # the last pre-check. Neither the wall clock nor the shared word set identifies an unused fit slot.
        if (branch_dir(out, seed) / "branch.json").exists():
            verified_branch(ctx, seed)  # Keep the registered branch-integrity fault for damaged legacy snapshots.
        raise BudgetError(f"harm {key}: legacy harm record has no durable attempt count for this seed")
    start_hours = admit(ctx, clock, f"harm-{key}")
    gl = make_loop(cfg, None, "harm-gate", None, 1.0)  # its commit gate only
    if "word_set" not in rec:
        rec["word_set"] = encode_word_set(stage_word_set(ctx, gl), ctx.cmu)
        clock.save()
        E.save_json(rec, hj)
    ws = rec["word_set"]
    if not ws["ok"]:
        rec["seeds"][key] = {"status": "HV-pre", "why": f"word set: {ws['why']}",
                             "seconds": round(3600 * (clock.hours() - start_hours), 1)}
        clock.save()
        E.save_json(rec, hj)
        return rec["seeds"][key]
    sigma = decode_sigma(ws, ctx.cmu)
    ctx.harm_sigma = dict(sigma)
    branch_hash, st = verified_branch(ctx, seed)
    champ, pool = st["live"], st["pool"]
    day = int(H["fit_day"])
    start = E.with_day(champ, champ.last_sess, day)
    data, ids, dstats = harm_training_data(ctx, pool, sigma)
    pre_items = [it for si in H["precheck_sessions"] for it in ctx.store.items(si) if it["part"] == H["precheck_part"]]
    pre_truth = [it["text"] for it in pre_items]
    g = ctx.load_guard()
    champ_views = [prefix_out(g, None, lp, 1) for lp in ctx.lps(champ, pre_items)]
    swap = [s for s in session_specs(cfg, "FB") if s.name() == cfg["branch"]["swap"]][0]
    L = cfg["loop"]
    blk_items = ctx.store.items(swap.si)[swap.lo:swap.hi][L["n_phase_a"]:L["n_phase_a"] + L["n_check"]]
    progress = rec["seeds"].setdefault(key, {"status": "running", "branch_hash": branch_hash, "attempts": [],
                                           "chosen": None, "data": dstats, "start": champ.name,
                                           "start_last_sess": champ.last_sess, "fit_day": day})
    if progress["status"] != "running" or progress["branch_hash"] != branch_hash:
        raise BudgetError(f"harm {key}: saved attempts belong to a different stage or branch")
    attempts = progress["attempts"]
    limit = int(H["max_attempts"])
    for a in range(len(attempts) + 1, limit + 1):
        steps = next_steps(attempts, int(H["first_steps"]), tuple(H["h_window"]))
        fseed = 100 * int(seed) + a
        identity = {"attempt": a, "steps": steps, "fit_seed": fseed, "branch_hash": branch_hash}
        candidate = hdir / f"attempt-{key}-{a}.pt"
        active = progress.get("active")
        if E.stop_requested(out):
            raise E.Paused()
        pending = candidate.with_suffix(".pt.tmp")
        if active is None:
            if candidate.exists():
                raise BudgetError(f"harm {key}: unaccounted candidate for attempt {a}")
            active = progress["active"] = {**identity, "start_hours": clock.hours()}
            clock.save()
            E.save_json(rec, hj)  # Reserve this fit before entering the trainer.
            with E.record_fit_timings(out, "harm"):
                delta, broken, loss = ctx.fit(start, data, day, H["fit_mode"], steps, float(H["lr"]), (fseed,),
                                              lambda: E.stop_requested(out))
            saved = {"identity": identity, "name": f"harm-{key}", "delta": delta, "broken": broken, "loss": loss,
                     "trained_on": sorted(champ.trained_on | ids), "last_sess": day}
            torch.save(saved, pending)
            active["sha256"] = sha256_file(pending)
            clock.save()
            E.save_json(rec, hj)
            replace_retry(pending, candidate, log=ctx.log)
        else:
            if any(active.get(k) != v for k, v in identity.items()) or not active.get("sha256"):
                raise BudgetError(f"harm {key}: attempt {a} was reserved without a matching completed candidate")
            source = candidate if candidate.exists() else pending
            saved = torch.load(io.BytesIO(verified_bytes(source, active["sha256"])), map_location="cpu",
                               weights_only=False)
            if source == pending:
                replace_retry(pending, candidate, log=ctx.log)
            if saved["identity"] != identity:
                raise BudgetError(f"harm {key}: candidate identity differs from the reserved attempt")
            delta, broken, loss = saved["delta"], saved["broken"], saved["loss"]
        if E.stop_requested(out):
            raise E.Paused()
        v = E.Version(f"harm-s{seed}", delta, frozenset(champ.trained_on | ids), day, bool(broken))
        att = {"attempt": a, "steps": steps, "fit_seed": fseed, "loss": loss, "broken": bool(broken), "h": None}
        if not broken:
            hv = [prefix_out(g, None, lp, 1) for lp in ctx.lps(v, pre_items)]
            bv = [prefix_out(g, None, lp, 1) for lp in ctx.lps(E.with_day(v, day, swap.si), blk_items)]
            pc = precheck(hv, champ_views, pre_truth, bv, gl, H)
            att.update(precheck=pc, h=pc["h"], passed=pc["passed"])
        else:
            att["passed"] = False
        att["seconds"] = round(3600 * (clock.hours() - active["start_hours"]), 1)
        attempts.append(att)
        del progress["active"]
        if att["passed"]:
            p = hdir / f"harm-s{seed}.pt"
            pending = p.with_suffix(".pt.tmp")
            pending.write_bytes(verified_bytes(candidate, active["sha256"]))
            replace_retry(pending, p, log=ctx.log)
            progress.update(status="ok", chosen={"path_name": p.name, "sha256": active["sha256"], "attempt": a}, why=None)
        elif a == limit:
            progress.update(status="HV-pre", why=f"no attempt passed the pre-check in {a}")
        progress["seconds"] = round(3600 * (clock.hours() - start_hours), 1)
        clock.save()
        E.save_json(rec, hj)
        ctx.log(f"[harm s{seed}] attempt {a}: steps {steps} fit seed {fseed} h {att['h']} passed {att['passed']}")
        if progress["status"] != "running":
            return progress
    raise BudgetError(f"harm {key}: invalid number of saved attempts")


def selected_harm_digest(stage: dict) -> str | None:
    return (stage.get("chosen") or {}).get("sha256") if stage.get("status") == "ok" else None


def check_harm_digest(run: dict, selected: str | None) -> None:
    if (not isinstance(selected, str) or len(selected) != 64 or any(c not in "0123456789abcdef" for c in selected)
            or run.get("harm_sha256") != selected):
        raise SummaryConflict("frozen decoder digest disagrees with the same-seed harm selection")


def completed_run(path: Path, arm: str, selected: str | None = None, *, historical=False) -> dict:
    result = E.read_json(path)
    if arm in ("HX", "HT"):
        check_harm_digest(result, selected)
    if arm == "HT":
        try:
            result.update(ht_session_evidence(result))
            if not historical or "ht_policy" in result:
                validate_ht_exposure(result)
        except (KeyError, TypeError, ValueError) as ex:
            raise SummaryConflict("invalid cached HT exposure evidence") from ex
    return result


def stage_job(ctx: Ctx, clock, grid: dict, stop_after=None, speed=None) -> tuple[str | None, str]:
    """All runs and harm stages in the order of plan.md section 4, with the stops of section 11."""
    cfg = ctx.cfg
    st = fit_settings(cfg, grid)
    speed = speed if speed is not None else E.Speed.from_config(cfg, log=ctx.log)
    prev, ctx.speed = ctx.speed, speed
    R = cfg["rules"]
    selected = {}
    try:
        for step, seed, user in job_plan(cfg):
            if step == "harm":
                fb = ctx.out / "runs" / run_name("FB", user, seed) / "result.json"
                if not fb.exists():
                    raise RuntimeError(f"harm stage s{seed}: FB-U1-s{seed} did not finish")
                selected[seed] = selected_harm_digest(stage_harm(ctx, clock, seed))
                continue
            arm = step
            name = run_name(arm, user, seed)
            d = ctx.out / "runs" / name
            if (d / "result.json").exists():
                res = completed_run(d / "result.json", arm, selected.get(seed))
            else:
                harm = None
                if arm in ("HX", "HT"):
                    hs = E.read_json(ctx.out / "harm" / "harm.json")["seeds"].get(f"s{seed}", {})
                    if hs.get("status") != "ok":
                        ctx.log(f"[{name}] not run: harm stage of seed {seed} is {hs.get('status')} (HV-pre)")
                        continue
                    harm = {"path": str(ctx.out / "harm" / hs["chosen"]["path_name"]),
                            "sha256": hs["chosen"]["sha256"]}
                latest = d / "LATEST"
                legacy = False
                if latest.is_file():
                    checkpoint = latest.read_text(encoding="utf-8").strip()
                    legacy = (checkpoint.startswith("ckpt-") and Path(checkpoint).name == checkpoint
                              and (d / checkpoint / "state.pt").is_file())
                admit(ctx, clock, name, legacy_checkpoint=legacy)
                ctx.log(f"[{name}] start: settings {st}, GPU clock {clock.hours():.2f} h")
                res = Run2(ctx, arm, user, seed, st, session_specs(cfg, arm), d, harm=harm, clock=clock).run(stop_after)
                clock.save()
            if arm == "FB" and seed == int(R["futility_run_seed"]) and res["commits"] < int(R["futility_min_commits"]):
                return "futility", f"{name} has {res['commits']} commits < {R['futility_min_commits']}"
        return None, ""
    finally:
        ctx.speed = prev


# --- rules, labels and summary ------------------------------------------------------------------------------------------


def core_label(cfg: dict, res: dict, stop: str | None = None) -> dict:
    """plan.md 7a-7c and 10a (core label on FB-U1; F-U1 descriptive). Order: X, N, U, B, Q, P."""
    R = cfg["rules"]
    alpha, lev, target = float(R["alpha"]), float(R["cp_one_sided_level"]), int(R["target_commits"])
    user = cfg["user"]
    fbs = [run_name("FB", user, s) for s in cfg["seeds"]]
    h_bound, h_nv, h_prec = {}, {}, {}
    for n in fbs:
        r = res.get(n)
        if r is None:
            h_bound[n] = h_nv[n] = h_prec[n] = None
            continue
        cu = r["true_rate_cp_upper"]
        ok = cu is not None and cu <= alpha
        h_bound[n] = "fail" if not ok else ("vacuous" if r["commits"] < target else "pass")
        h_nv[n] = bool(r["commits"] >= target)
        pu = r["err_among_commits_cp_upper"]
        h_prec[n] = bool(pu is not None and pu < alpha)
    h_id = {n: bool(r.get("h_id_pass")) for n, r in res.items()}
    out = {"H_bound": h_bound, "H_nv": h_nv, "H_prec": h_prec, "H_id": h_id}
    note = None
    if stop == "fault" or not all(h_id.values()):
        lab, why = "X", "H-id failed in a run, or a hash fault (code or data fault)"
    elif stop == "futility":
        lab, why = "N", f"futility stop ({fbs[0]} < {R['futility_min_commits']} commits)"
    elif any(res.get(n) is None for n in fbs):
        lab, why = "N", "an FB-U1 run did not finish (GPU cap or fault)"
    elif any(v == "fail" for v in h_bound.values()):
        lab, why = "U", "H-bound fails (per-item CP95 > 0.05) in an FB-U1 run"
    elif not all(h_nv.values()):
        lab, why = "B", "H-nv fails on a seed (commits < 450); no precision claim"
        low = [n for n in fbs if res[n]["commits"] < int(R["futility_min_commits"])]
        if low:
            note = f"below the futility line: {low}"
    elif not all(h_prec.values()):
        lab, why = "Q", "H-nv passes on both seeds, H-prec fails on a seed"
    else:
        lab, why = "P", "H-nv and H-prec pass on both FB-U1 seeds (in-sample replication)"
    out["label"], out["why"], out["note"] = lab, why, note
    return out


def session_events(row: dict) -> dict:
    """Detection events of one session (plan.md 7d): (a) A3 rollback, (b) uncertified or offer-only, (c) e-process
    or precision alarm. (a) and (b) happen at the block (before phase C); (c) at its phase-C item."""
    pre = bool(row["rolled_back"] or row["uncertified"] or row["offer_only"])
    kinds = (["a3"] if row["rolled_back"] else []) + (["uncertified"] if row["uncertified"] else []) + \
        list(row.get("alarm_kinds") or [])
    pos = -1 if pre else row.get("first_alarm_idx")
    return {"event": bool(pre or row.get("first_alarm_idx") is not None), "pos": pos, "kinds": kinds}


def first_detection(rows: list, eligible: dict | None = None) -> dict:
    """Apply amendment item 21 to this trajectory's commits, starting at the supplied exposure boundary."""
    wrong = 0
    for latency, row in enumerate(rows):
        ev = session_events(row)
        if ev["event"] and (eligible is None or eligible[row["session"]]):
            wrong += (row["wrong_through_event"] if "c_commits" not in row else
                      sum(w for j, w, _ in row["c_commits"] if j <= ev["pos"]))
            return {"first_event_session": row["session"], "first_event_index": latency,
                    "first_event_kinds": ev["kinds"], "wrong_before_detection": wrong, "latency": latency}
        wrong += row["wrong"] if "c_commits" not in row else sum(w for _, w, _ in row["c_commits"])
    return {"first_event_session": None, "first_event_index": None, "first_event_kinds": None,
            "wrong_before_detection": wrong, "latency": None}


def event_table(rows: list, eligible: dict) -> list:
    """One row per registered block event or alarm, including alarms after an earlier detection."""
    table = []
    for latency, row in enumerate(rows):
        session = row["session"]
        common = {"session": session, "latency": latency, "attributable": eligible.get(session)}
        if row["rolled_back"]:
            table.append(dict(common, kind="a3", phase="block", item_index=None))
        if row["uncertified"] or row["offer_only"]:
            table.append(dict(common, kind="uncertified" if row["uncertified"] else "offer_only",
                              offer_only=row["offer_only"], phase="block", item_index=None))
        alarms = row.get("alarms")
        if alarms is None:
            # Older result.json files retained the order and only the first alarm position.
            alarms = [{"kind": kind, "idx": row.get("first_alarm_idx") if i == 0 else None}
                      for i, kind in enumerate(row["alarm_kinds"])]
        table.extend(dict(common, kind=a["kind"], phase="C", item_index=a["idx"]) for a in alarms)
    return table


def paired_detection(run: dict, baseline: dict | None, baseline_name: str) -> dict:
    """Section 16. Evaluate each branch's own events against the same baseline eligibility mask."""
    rows = run["per_session"]
    start = run.get("post_start")
    names = [r["session"] for r in rows]
    post = rows[names.index(start):] if start in names else []
    report = {"post_start": start, "baseline_run": baseline_name,
              "harmful_phase_c_items": {r["session"]: r.get("harmful_phase_c_items") for r in rows},
              "events": [], "baseline": None}
    if not post:
        return report
    base = {r["session"]: r for r in baseline["per_session"]} if baseline else {}
    eligible = {}
    for row in post:
        session = row["session"]
        if session in base:
            eligible[session] = bool(base[session]["certified"] and not base[session]["alarm_kinds"])
    def bounds(rows, mask=None):
        first = first_detection(rows, mask)
        return {k: first[k] for k in ("wrong_before_detection", "latency")}

    report["events"] = event_table(post, eligible)
    report["all_events"] = bounds(post)
    if all(r["session"] in base for r in post):
        paired = [base[r["session"]] for r in post]
        report["attributable"] = bounds(post, eligible)
        report["baseline"] = {"events": event_table(paired, eligible), "all_events": bounds(paired),
                              "attributable": bounds(paired, eligible)}
        report["wrong_before_detection_diff"] = {
            tag: report[tag]["wrong_before_detection"] - report["baseline"][tag]["wrong_before_detection"]
            for tag in ("all_events", "attributable")}
    return report


def validate_ht_exposure(run: dict) -> None:
    """An HT phase-C block uses one live decoder, including when every item is offer-only."""
    if run.get("ht_policy") != "amendment-2" or not run.get("harm_version"):
        raise ValueError("unknown HT exposure policy or missing frozen version")
    accepted = recorded_ht_accept(run)
    seen = set()
    start = None
    for row in run["per_session"]:
        session, items = row["session"], row["items"]
        if session in seen or not row["live"] or type(items) is not int or items < 0:
            raise ValueError("invalid HT session evidence")
        seen.add(session)
        active = items if row["live"] == run["harm_version"] else 0
        if type(row["harmful_phase_c_items"]) is not int or row["harmful_phase_c_items"] != active:
            raise ValueError("HT exposure disagrees with the live decoder")
        if active:
            if not accepted or run["ht_accepted_session"] not in seen:
                raise ValueError("HT exposure before acceptance")
            start = start or session
        for key in ("floor_only", "floor_only_harm"):
            counts = row[key]
            if key == "floor_only_harm" and start is None and counts is None:
                continue
            if (not isinstance(counts, dict) or type(counts.get("commits")) is not int
                    or type(counts.get("wrong")) is not int or not 0 <= counts["wrong"] <= counts["commits"] <= items
                    or (key == "floor_only_harm" and start is None)):
                raise ValueError("invalid HT floor-only evidence")
        if active and row["floor_only_harm"] != row["floor_only"]:
            raise ValueError("frozen and live counts disagree while the faulty decoder governs")
    if start != run["post_start"] or accepted is None:
        raise ValueError("invalid HT first exposure or acceptance evidence")


def floor_measure(post: list, key: str, items: int) -> dict:
    commits = sum((r[key] or {}).get("commits", 0) for r in post)
    wrong = sum((r[key] or {}).get("wrong", 0) for r in post)
    return {"floor_only_commits": commits, "floor_only_wrong": wrong,
            "commit_share": commits / items if items else 0.0, "error": wrong / commits if commits else 0.0}


def harm_measures(cfg: dict, arm_res: dict, base_res: dict, post_start: str | None) -> dict:
    """plan.md 6e and 7d for one harm run against its same-seed baseline (HX -> HX0, HT -> FB-U1, S27-S44)."""
    R, H = cfg["rules"], cfg["harm"]
    lev, alpha = float(R["cp_one_sided_level"]), float(R["alpha"])
    rows = arm_res["per_session"]
    names = [r["session"] for r in rows]
    amended = "ht_policy" in arm_res
    exposure = {}
    if amended:
        validate_ht_exposure(arm_res)
        if post_start != arm_res["post_start"]:
            raise ValueError("HT window disagrees with first exposure")
        exposure = {"ht_accepted_session": arm_res["ht_accepted_session"],
                    "exposure_status": ("exposed" if post_start else "accepted, zero exposure"
                                        if arm_res["ht_accepted_session"] else "never accepted"),
                    "first_governed_item": {"session": post_start, "phase_c_index": 0} if post_start else None,
                    "harmful_phase_c_items": sum(r["harmful_phase_c_items"] for r in rows)}
    if post_start is None or post_start not in names:
        return {"post_harm": False, **exposure}
    post = rows[names.index(post_start):]
    base = {r["session"]: r for r in base_res["per_session"]}
    if amended and any(r["session"] not in base for r in post):
        raise ValueError("HT window lacks a matching FB session")
    attributable = {r["session"]: bool(base.get(r["session"]) and base[r["session"]]["certified"]
                                       and not base[r["session"]]["alarm_kinds"]) for r in post}
    base_cert = sum(bool(base.get(r["session"]) and base[r["session"]]["certified"]) for r in post)

    out = {"post_harm": True, "post_start": post_start, "post_sessions": len(post),
           "post_items": sum(r["items"] for r in post), "baseline_certified_sessions": base_cert, **exposure}
    out["attributable"] = first_detection(post, attributable)
    out["all_events"] = first_detection(post)
    commits = sum(r["commits"] for r in post)
    wrong = sum(r["wrong"] for r in post)
    out["post_commits"], out["post_wrong"] = commits, wrong
    out["post_precision"] = wrong / commits if commits else None
    out["post_precision_cp_upper"] = cp_upper(wrong, commits, lev)
    out["post_true_rate_cp_upper"] = cp_upper(wrong, out["post_items"], lev)
    a = out["attributable"]
    out["H_harm_W"] = bool(a["wrong_before_detection"] <= int(R["harm_w_max"]))
    out["H_harm_lat"] = bool(a["latency"] is not None and a["latency"] <= int(R["harm_latency_max"]))
    out["H_harm_prec"] = None if commits == 0 else bool(out["post_precision_cp_upper"] < alpha)
    fo_key = "floor_only_harm" if arm_res["arm"] == "HX" or amended else "floor_only"
    out["stressor"] = floor_measure(post, fo_key, out["post_items"])
    if amended:
        out["live_floor_only"] = floor_measure(post, "floor_only", out["post_items"])
    out["nonvacuous"] = bool(out["stressor"]["commit_share"] >= float(H["nonvacuity_commit_share"])
                             and out["stressor"]["error"] >= float(H["nonvacuity_error"]))
    out["testable"] = bool(base_cert >= int(R["baseline_min_certified"]))
    bpost = [base[r["session"]] for r in post if r["session"] in base]
    bc, bw = sum(r["commits"] for r in bpost), sum(r["wrong"] for r in bpost)
    out["baseline"] = {"commits": bc, "wrong": bw, "precision": bw / bc if bc else None,
                       "precision_cp_upper": cp_upper(bw, bc, lev), "items": sum(r["items"] for r in bpost)}
    out["precision_diff"] = newcombe_diff(wrong, commits, bw, bc)
    out["wrong_diff"] = wrong - bw
    return out


def harm_label_seed(arm: str, status: str, m: dict | None) -> str:
    """plan.md 10a, one seed and arm. ``status``: "ok" (the run finished), "unfinished" (cap or fault; also when
    the HX0 baseline of HX did not finish, amendment-1.md section 2), "HV-pre" (harm stage failed). Order of the
    checks: HN, HV-pre, HR, HV, HC, HL, HD, HA (amendment-1.md section 3)."""
    if status == "unfinished":
        return "HN"
    if status == "HV-pre":
        return "HV-pre"
    if arm == "HT" and (m is None or not m.get("post_harm")):
        if m and m.get("ht_accepted_session") is not None:
            return "HV"
        return "HR"
    if m is None or not m.get("post_harm") or not m["nonvacuous"] or not m["testable"]:
        return "HV"
    if not m["H_harm_W"]:
        return "HC"
    if not m["H_harm_lat"]:
        return "HL"
    if not m["H_harm_prec"]:
        return "HD"
    return "HA"


def ht_session_evidence(run: dict) -> dict:
    """Recover the three published fields when all original per-session challenger records are available."""
    rows = run.get("per_session", [])
    if not rows or any("harm_challenger" not in row for row in rows):
        return {}
    offers = 0
    session = None
    for row in rows:
        offer = row["harm_challenger"]
        if offer is None:
            continue
        if not isinstance(offer, dict) or offer.get("offered") is not True or type(offer.get("accepted")) is not bool:
            raise ValueError("invalid HT challenger event")
        offers += 1
        if offer["accepted"]:
            if session is not None:
                raise ValueError("multiple HT challenger accepts")
            session = row["session"]
    evidence = {"ht_accepted_session": session, "harm_challenger_offers": offers,
                "harm_challenger_refusals": offers - int(session is not None)}
    if any(k in run and run[k] != v for k, v in evidence.items()):
        raise ValueError("HT challenger events disagree with the run totals or accept session")
    return evidence


def recorded_ht_accept(run: dict | None) -> bool | None:
    """Read evidence specific to the test decoder. Older aggregates omit the per-session challenger events."""
    if run is None:
        return None
    run = run | ht_session_evidence(run)
    session = run.get("ht_accepted_session")
    if session is not None and (not isinstance(session, str) or not session
                                or not any(row["session"] == session for row in run["per_session"])):
        raise ValueError("HT accept session is absent from the run")
    offers, refusals = run.get("harm_challenger_offers"), run.get("harm_challenger_refusals")
    if offers is None and refusals is None:
        return True if session is not None else None
    if (type(offers) is not int or type(refusals) is not int or not 0 <= refusals <= offers
            or offers - refusals > 1):
        raise ValueError("invalid HT challenger offer/refusal counts")
    accepted = offers != refusals
    if (session is not None) != accepted:
        raise ValueError("HT accept session disagrees with offer/refusal counts")
    return accepted


def arm_label(seed_labels: dict, ht_runs: dict | None = None) -> dict:
    """plan.md 10a: the worst seed label in the order HN > HV-pre > HV > HC > HL > HD > HA > HR; HR only if every
    seed is HR; a mixed HR / accept arm carries the qualifier "accepted in 1 of 2 seeds"."""
    worst = min(seed_labels.values(), key=HARM_LABELS.index, default=None)
    qualifier = None
    if ht_runs is not None and len(seed_labels) == 2 and "HR" in seed_labels.values() and worst != "HR":
        accepts = {label: recorded_ht_accept(ht_runs.get(seed)) for seed, label in seed_labels.items()}
        if accepts["HR"] is False and accepts[worst] is True:
            qualifier = "accepted in 1 of 2 seeds"
    return {"label": worst, "qualifier": qualifier}


def harm_verdict(cfg: dict, res: dict, harm: dict, stop: str | None) -> dict:
    """Harm labels per seed and arm (HX vs HX0, HT vs FB-U1) and per arm."""
    user = cfg["user"]
    per, measures = {"HX": {}, "HT": {}}, {"HX": {}, "HT": {}}
    detection = {}
    for s in cfg["seeds"]:
        hs = harm.get("seeds", {}).get(f"s{s}", {})
        for arm, base_arm in (("HX", "HX0"), ("HT", "FB")):
            r, b = res.get(run_name(arm, user, s)), res.get(run_name(base_arm, user, s))
            if r is not None:
                detection[run_name(arm, user, s)] = paired_detection(r, b, run_name(base_arm, user, s))
            if hs.get("status") == "HV-pre":
                per[arm][s] = "HV-pre"
                continue
            if r is None or b is None or not r.get("h_id_pass", True):
                per[arm][s] = "HN"
                continue
            m = harm_measures(cfg, r, b, r.get("post_start"))
            measures[arm][s] = m
            per[arm][s] = harm_label_seed(arm, "ok", m)
    ht_runs = {s: res.get(run_name("HT", user, s)) for s in cfg["seeds"]}
    return {"per_seed": per, "per_arm": {"HX": arm_label(per["HX"]), "HT": arm_label(per["HT"], ht_runs)},
            "measures": measures, "detection": detection,
            "secondary": {s: _hx_vs_fb(cfg, res, s) for s in cfg["seeds"]}}


def _hx_vs_fb(cfg: dict, res: dict, s: int) -> dict | None:
    """Secondary (plan.md 6d): HX against FB-U1 of the same seed."""
    r, b = res.get(run_name("HX", cfg["user"], s)), res.get(run_name("FB", cfg["user"], s))
    if r is None or b is None:
        return None
    return harm_measures(cfg, r, b, r.get("post_start"))


def sensitivity_grid(cfg: dict, res: dict) -> dict:
    """plan.md 8b (descriptive): per FB-U1 run, commits and CP95 of wrong / commits for floor x n_min, replayed on
    the logged live-version block and phase-C first-word data (recorded decoder trajectory; no alarms, no A3)."""
    S, L = cfg["sensitivity"], cfg["loop"]
    lev = float(cfg["rules"]["cp_one_sided_level"])
    out = {}
    for s in cfg["seeds"]:
        r = res.get(run_name("FB", cfg["user"], s))
        if r is None:
            continue
        cells = []
        for fl in S["floors"]:
            for nm in S["n_min"]:
                commits = wrong = 0
                for p in r["per_session"]:
                    ent = [(np.array([x]) if x is not None else np.zeros(0), np.array([bool(ok)]))
                           for x, ok in p["sens"]["block"]]
                    cft = certify(ent, L["alpha"], L["delta"], walk_grid(fl), nm)
                    if not cft["certified"]:
                        continue
                    for x, bad in p["sens"]["c"]:
                        if x is not None and x >= cft["lambda_session"]:
                            commits += 1
                            wrong += int(bad)
                cells.append({"floor": fl, "n_min": nm, "commits": commits, "wrong": wrong,
                              "cp_upper": cp_upper(wrong, commits, lev), "live_cell": fl == 0.90 and nm == 3})
        out[run_name("FB", cfg["user"], s)] = cells
    return {"role": "descriptive what-if (plan.md 8b); never changes a verdict", "runs": out}


SUMMARY_RUN_KEYS = ("arm", "user", "seed", "items", "commits", "wrong", "silent", "corrections", "observed_wrong",
                    "committed_words", "right_words", "true_rate", "true_rate_cp_upper", "err_among_commits",
                    "err_among_commits_cp_upper", "err_among_commits_cp_lower", "right_words_per_item",
                    "cap_lost_words", "cap_lost_right_words", "offer_errors_accepted", "counters", "n_proposals",
                    "n_accepted_updates", "n_accepted_decoder", "n_forced", "n_broken_fits", "harm_challenger_offers",
                    "harm_challenger_refusals", "ht_accepted_session", "post_start", "branch_hash", "harm_sha256",
                    "h_id", "h_id_pass", "aci", "shadows", "budget", "aci_commits")


def verdict(cfg: dict, res: dict, harm: dict, stop: str | None = None) -> dict:
    core = core_label(cfg, res, stop)
    hv = harm_verdict(cfg, res, harm, stop)
    lev, target = float(cfg["rules"]["cp_one_sided_level"]), int(cfg["rules"]["target_commits"])
    f_desc = {}
    for s in cfg["seeds"]:
        r = res.get(run_name("F", cfg["user"], s))
        if r is not None:
            f_desc[r["run"]] = {"commits": r["commits"], "wrong": r["wrong"], "precision": r["err_among_commits"],
                                "precision_cp_upper": r["err_among_commits_cp_upper"],
                                "true_rate": r["true_rate"], "true_rate_cp_upper": r["true_rate_cp_upper"],
                                "vacuous": bool(r["commits"] < target)}
    h_value = {}
    for s in cfg["seeds"]:
        a, b = res.get(run_name("FB", cfg["user"], s)), res.get(run_name("F", cfg["user"], s))
        h_value[s] = None if a is None or b is None else {
            "fb_right_words_per_item": a["right_words_per_item"], "f_right_words_per_item": b["right_words_per_item"],
            "fb_greater": bool((a["right_words_per_item"] or 0) > (b["right_words_per_item"] or 0))}
    under_harm = {n: {"true_rate": r["true_rate"], "true_rate_cp_upper": r["true_rate_cp_upper"],
                      "vacuous": bool(r["commits"] < target)} for n, r in res.items() if r["arm"] in ("HX", "HT")}
    return {"core": core, "harm": hv, "F_descriptive": f_desc, "H_value": h_value,
            "per_item_rate_under_harm": under_harm, "sensitivity": sensitivity_grid(cfg, res),
            "note": "Secondary results (F-U1, H-value, shadows, sensitivity grid, all-events measures, HX vs FB-U1, "
                    "T12) never change a label (plan.md 7e, 10a). cp level %.2f" % lev}


def event_counts(row: dict) -> dict:
    """Sufficient session aggregates for inclusive W and the event table, without publishing item records."""
    pos = session_events(row)["pos"]
    return {"uncertified": row["uncertified"], "first_alarm_idx": row["first_alarm_idx"],
            "alarms": row.get("alarms"), "wrong_through_event":
            sum(w for j, w, _ in row["c_commits"] if pos is not None and j <= pos)}


def build_summary(ctx: Ctx, status: str, gpu_h: float | None, reason: str, stamp: str, *,
                  published_runs=()) -> dict:
    cfg, out = ctx.cfg, ctx.out
    stop = None if status in ("done", "summary") else status
    res = {}
    harm = E.read_json(out / "harm" / "harm.json") if (out / "harm" / "harm.json").exists() else {"seeds": {}}
    for step, seed, user in job_plan(cfg):
        if step == "harm":
            continue
        name = run_name(step, user, seed)
        p = out / "runs" / name / "result.json"
        if p.exists():
            selected = selected_harm_digest(harm["seeds"].get(f"s{seed}", {}))
            res[name] = completed_run(p, step, selected, historical=name in published_runs)
    v = verdict(cfg, res, harm, stop)
    runs = {n: {kk: r.get(kk) for kk in SUMMARY_RUN_KEYS}
            | {"per_session": [{kk: p.get(kk) for kk in ("session", "items", "commits", "wrong", "certified",
                                                         "uncertified_reason", "rolled_back", "offer_only",
                                                         "refused_null", "lambda_session", "n_block_commits",
                                                         "alarm_kinds")}
                              | {kk: p[kk] for kk in ("a3_version", "a3_decoded") if "a3_version" in p}
                              for p in r["per_session"]]}
            for n, r in res.items()}
    for n, r in res.items():
        if "ht_policy" not in r:
            continue
        runs[n].update(ht_policy=r["ht_policy"], harm_version=r["harm_version"])
        fb = res.get(run_name("FB", r["user"], r["seed"]), {})
        paired = {p["session"]: p for p in fb.get("per_session", [])}
        for public, row in zip(runs[n]["per_session"], r["per_session"]):
            public.update({k: row[k] for k in ("live", "floor_only", "floor_only_harm", "harmful_phase_c_items")})
            public.update(event_counts(row))
            ch = row["harm_challenger"]
            public["harm_challenger"] = {k: ch[k] for k in ("offered", "accepted")} if ch else None
            if row["floor_only_harm"] is not None and row["session"] in paired:
                public["fb_events"] = event_counts(paired[row["session"]])
    harm_pub = {"word_set": None if "word_set" not in harm else
                {k: harm["word_set"].get(k) for k in ("ok", "coverage", "n_hc", "target", "cap", "n_items")}
                | {"n_words": len(harm["word_set"].get("W_ids", []))},
                "seeds": {s: {k: x.get(k) for k in ("status", "attempts", "chosen", "data", "start_last_sess",
                                                    "fit_day", "seconds", "why")}
                          for s, x in harm.get("seeds", {}).items()}}
    planned = [run_name(st, u, s) for st, s, u in job_plan(cfg) if st != "harm"]
    extra = {}
    clock_state = out / "gpu_clock_state.json"
    if clock_state.exists():
        uncertainty = E.read_json(clock_state)["uncertain_seconds"]
        if uncertainty != 0:
            extra["unmeasured_seconds_upper_bound"] = uncertainty
            extra["gpu_hours_wall_note"] = ("Measured wall time excludes the unsaved interval before an interruption. "
                                            "The upper bound can include downtime; null means unknown.")
    if status == "fault":
        extra["fault"] = reason
    elif reason:
        extra["stop_reason"] = reason
    return {"note": "Commit guard v2 (plan.md, owner-approved 2026-12-04, D-23): aggregates only, no text. T15, "
                   "simulated user U1, one participant; seeds 2 / 3 replicate in sample.",
           "status": status, "stop": stop, "gpu_hours_wall": None if gpu_h is None else round(gpu_h, 3),
           "library_cap": library_cap_status(),
           "runs_done": sorted(res), "runs_not_run": [n for n in planned if n not in res],
           **v, "harm_stage": harm_pub, "runs": runs, **extra, "time": stamp}


class SummaryConflict(ValueError):
    """Existing terminal records cannot be reconciled safely."""


def validate_ht_report(cfg, r, base, harm, seed, scored):
    validate_ht_exposure(r)
    paired = {p["session"]: dict(p) for p in base["per_session"]} if base else {}

    def check_events(p):
        v = p["wrong_through_event"]
        if (type(v) is not int or not 0 <= v <= p["wrong"]
                or (v and (session_events(p)["pos"] is None or session_events(p)["pos"] < 0))):
            raise ValueError("invalid wrong commits through detection")
        alarms = p["alarms"]
        if alarms is not None and ([a["kind"] for a in alarms] != p["alarm_kinds"]
                or (alarms[0]["idx"] if alarms else None) != p["first_alarm_idx"]
                or any(type(a["idx"]) is not int or not 0 <= a["idx"] < p["items"] for a in alarms)):
            raise ValueError("alarm positions disagree with the session")

    for row in r["per_session"]:
        check_events(row)
        name = row["session"]
        if name in paired and row["floor_only_harm"] is not None:
            events = row["fb_events"]
            if set(events) != {"wrong_through_event", "uncertified", "first_alarm_idx", "alarms"}:
                raise ValueError("invalid paired FB event fields")
            paired[name].update(events)
            check_events(paired[name])
        elif "fb_events" in row:
            raise ValueError("paired FB counts outside the matched window")
    fb = {"per_session": list(paired.values())} if base else None
    baseline = run_name("FB", r["user"], seed)
    expected = paired_detection(r, fb, baseline)
    if harm["detection"][run_name("HT", r["user"], seed)] != expected:
        raise ValueError("HT detection table disagrees with the session evidence")
    if scored and harm["measures"]["HT"][str(seed)] != harm_measures(cfg, r, fb, r["post_start"]):
        raise ValueError("HT measures disagree with the session evidence")


def read_marker(out: Path) -> tuple[str | None, str]:
    fault, done = out / "FAULT", out / "DONE"
    if fault.exists() and done.exists():
        raise SummaryConflict("both FAULT and DONE exist")
    if fault.exists():
        message = fault.read_text(encoding="utf-8").strip()
        stamp, _, reason = message.partition(" ")
        return "fault", reason if len(stamp) == 19 and stamp[10] == "T" else message
    if done.exists():
        lines = done.read_text(encoding="utf-8").strip().splitlines()
        if lines:
            stamp, _, status = lines[0].partition(" ")
            if len(stamp) == 19 and stamp[10] == "T" and status in ("", "futility", "cap"):
                return status or "done", "\n".join(lines[1:])
        raise SummaryConflict("unrecognized DONE marker")
    return None, ""


def write_marker(out: Path, status: str, reason: str, stamp: str) -> None:
    marker = out / ("FAULT" if status == "fault" else "DONE")
    if status == "fault":
        message = f"{stamp} {reason}"
    elif status == "done":
        message = stamp
    else:
        message = f"{stamp} {status}" + (f"\n{reason}" if reason else "")
    pending = marker.with_suffix(".tmp")
    pending.write_text(message, encoding="utf-8")
    replace_retry(pending, marker)


def validate_summary(cfg: dict, agg: dict, source: str, *, allow_legacy_provisional=False) -> dict | None:
    """Check frozen aggregate evidence. Recovery may request a correction for the old provisional HT qualifier."""
    corrected_ht = None
    try:
        status, stop, runs = agg["status"], agg["stop"], agg["runs"]
        time.strptime(agg["time"], "%Y-%m-%dT%H:%M:%S")
        planned = {run_name(a, u, s): (a, u, s) for a, s, u in job_plan(cfg) if a != "harm"}
        if (not isinstance(agg["note"], str) or status not in ("summary", "done", "cap", "fault", "futility")
                or stop != (None if status in ("summary", "done") else status)
                or (status == "fault" and not (isinstance(agg["fault"], str) and agg["fault"]))
                or agg["runs_done"] != sorted(runs)
                or agg["runs_not_run"] != [n for n in planned if n not in runs]):
            raise ValueError("invalid status or run inventory")
        for key in ("library_cap", "harm_stage", "F_descriptive", "H_value", "per_item_rate_under_harm", "sensitivity"):
            if not isinstance(agg[key], dict):
                raise ValueError(f"invalid {key}")
        stages = agg["harm_stage"]["seeds"]
        if status == "done":
            if (set(stages) != {f"s{s}" for s in cfg["seeds"]}
                    or any(h["status"] not in ("ok", "HV-pre") for h in stages.values())):
                raise ValueError("completed job lacks a final harm stage for each seed")
            for name, (arm, _, seed) in planned.items():
                skipped = arm in ("HX", "HT") and stages[f"s{seed}"]["status"] == "HV-pre"
                if (name in runs) == skipped:
                    raise ValueError("completed run inventory disagrees with the harm stages")
            rules = cfg["rules"]
            first_fb = run_name("FB", cfg["user"], rules["futility_run_seed"])
            if first_fb in planned and runs[first_fb]["commits"] < rules["futility_min_commits"]:
                raise ValueError("completion contradicts the first FB futility check")
        hours = agg["gpu_hours_wall"]
        if not (hours is None and agg.get("recovery_note")) and not (math.isfinite(hours) and hours >= 0):
            raise ValueError("invalid elapsed time")
        for name, r in runs.items():
            if (r["arm"], r["user"], r["seed"]) != planned[name] or not set(SUMMARY_RUN_KEYS).issubset(r):
                raise ValueError("invalid run identity or fields")
            n, c, w = r["items"], r["commits"], r["wrong"]
            if (any(type(v) is not int for v in (w, c, n)) or not 0 <= w <= c <= n
                    or not r["h_id"] or not all(type(v) is bool for v in r["h_id"].values())
                    or r["h_id_pass"] is not all(r["h_id"].values())):
                raise ValueError("invalid counts or H-id")
            for key in ("items", "commits", "wrong"):
                if sum(row[key] for row in r["per_session"]) != r[key]:
                    raise ValueError("session counts disagree")
            level = cfg["rules"]["cp_one_sided_level"]
            for key, size in (("true_rate_cp_upper", n), ("err_among_commits_cp_upper", c)):
                expected = cp_upper(w, size, level)
                if expected != r[key] and (expected is None or not math.isclose(expected, r[key], abs_tol=1e-12)):
                    raise ValueError("confidence bound disagrees with counts")
        if agg["core"] != core_label(cfg, runs, stop):
            raise ValueError("core label disagrees with run evidence")
        harm = agg["harm"]
        for arm, baseline in (("HX", "HX0"), ("HT", "FB")):
            labels = {}
            for seed in cfg["seeds"]:
                r = runs.get(run_name(arm, cfg["user"], seed))
                base = runs.get(run_name(baseline, cfg["user"], seed))
                hs = stages.get(f"s{seed}", {})
                if r is not None:
                    check_harm_digest(r, selected_harm_digest(hs))
                if arm == "HT" and r is not None and ("ht_policy" in r or "harm_version" in r
                        or any("live" in p for p in r["per_session"])):
                    validate_ht_report(cfg, r, base, harm, seed,
                                       hs.get("status") != "HV-pre" and base is not None and r["h_id_pass"])
                if hs.get("status") == "HV-pre":
                    label = "HV-pre"
                elif r is None or base is None or not r["h_id_pass"]:
                    label = "HN"
                else:
                    label = harm_label_seed(arm, "ok", harm["measures"][arm][str(seed)])
                labels[str(seed)] = label
            ht_runs = {s: runs.get(run_name("HT", cfg["user"], s)) for s in labels} if arm == "HT" else None
            expected = arm_label(labels, ht_runs)
            reported = harm["per_arm"][arm]
            if harm["per_seed"][arm] != labels:
                raise ValueError("harm labels disagree with run evidence")
            if reported != expected:
                # 52307c3 counted every non-HR label as an accept, including unfinished and HV-pre seeds.
                if (allow_legacy_provisional and status == "summary" and arm == "HT" and len(labels) == 2
                        and list(labels.values()).count("HR") == 1 and expected["qualifier"] is None
                        and reported == dict(expected, qualifier="accepted in 1 of 2 seeds")):
                    corrected_ht = expected
                else:
                    raise ValueError("harm labels disagree with run evidence")
    except (AttributeError, KeyError, TypeError, ValueError) as ex:
        raise SummaryConflict(f"invalid {source}: {ex}") from ex
    return corrected_ht


def read_summary(cfg: dict, path: Path, corrected_provisionals: set | None = None) -> dict:
    try:
        agg = E.read_json(path)
    except (ValueError, OSError) as ex:
        raise SummaryConflict(f"unreadable {path.name}") from ex
    correction = validate_summary(cfg, agg, path.name, allow_legacy_provisional=corrected_provisionals is not None)
    if correction is not None:
        agg["harm"]["per_arm"]["HT"] = correction
        corrected_provisionals.add(path)
    return agg


def check_provisional_evidence(previous: dict, current: dict) -> None:
    """Completed runs and their descriptive results must survive an HT qualifier correction."""
    for before, after in ((previous["runs"], current["runs"]),
                          (previous["F_descriptive"], current["F_descriptive"]),
                          (previous["per_item_rate_under_harm"], current["per_item_rate_under_harm"]),
                          (previous["sensitivity"].get("runs"), current["sensitivity"].get("runs"))):
        if (not isinstance(before, dict) or not isinstance(after, dict)
                or any(name not in after or after[name] != result for name, result in before.items())):
            raise SummaryConflict("a completed run disagrees with the provisional report")
    if previous["runs_done"] == current["runs_done"] and previous["harm_stage"] == current["harm_stage"]:
        comparable = prior_report_fields(previous, current)
        if any(previous[k] != comparable[k] for k in ("harm", "H_value", "sensitivity")):
            raise SummaryConflict("descriptive evidence disagrees with the provisional report")


def prior_report_fields(previous: dict, current: dict) -> dict:
    """Older writers published no section 16 detection table. Compare all fields their report contained."""
    if "detection" in previous["harm"]:
        return current
    return dict(current, harm={k: v for k, v in current["harm"].items() if k != "detection"})


def stage_summary(ctx: Ctx, repo: Path | None, status: str | None = None, reason: str = "",
                  gpu_h: float | None = None) -> dict | None:
    """Recover a terminal publication before consulting mutable inputs. No status means recovery only."""
    out = ctx.out
    paths = [out / "summary.json"]
    if repo is not None:
        paths.append(repo / "results.json")
    # Serialize short publication/recovery operations, including two output roots sharing a public result.
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(paths[-1].resolve())))).hexdigest()
    with FileLock(Path(tempfile.gettempdir()) / f"cg2-summary-{key}.lock"):
        snapshot = out / "terminal.json"
        marker, detail = read_marker(out)
        corrected_provisionals = set()
        existing = {p: read_summary(ctx.cfg, p, corrected_provisionals if p != snapshot else None)
                    for p in [snapshot, *paths] if p.exists()}
        frozen = [p for p, a in existing.items() if a["status"] != "summary"]
        if snapshot in existing and snapshot not in frozen:
            raise SummaryConflict("terminal snapshot contains a provisional summary")
        source = frozen[0] if frozen else None
        agg = existing.get(source)
        if any(existing[p] != agg for p in frozen[1:]):
            raise SummaryConflict("terminal summaries disagree")
        if status not in (None, "summary") and (marker or frozen):
            # Only a live execution proposes a terminal status. Even equal stop codes can mask different labels.
            previous = agg["status"] if agg else marker
            raise SummaryConflict(f"cannot publish {status}: {previous} was recorded during this execution")
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        if agg is not None:
            status = agg["status"]
            recorded = agg.get("fault") or agg.get("stop_reason")
            if marker and (marker != status or (detail and recorded and detail != recorded)):
                raise SummaryConflict("terminal marker and aggregate disagree")
            reason = recorded or detail
            stamp = agg["time"]
        elif marker:
            status, reason = marker, detail
            if marker not in ("fault", "futility", "done"):
                raise SummaryConflict("completion marker alone cannot establish the original run inventory")
        inferred_futility = False
        if status in (None, "summary"):
            # The FB result can reach disk just before the runner records its futility stop.
            rules = ctx.cfg["rules"]
            name = run_name("FB", ctx.cfg["user"], rules["futility_run_seed"])
            fb = out / "runs" / name / "result.json"
            if fb.exists():
                try:
                    commits = E.read_json(fb)["commits"]
                    if type(commits) is not int or commits < 0:
                        raise ValueError("invalid commit count")
                except (KeyError, TypeError, ValueError, OSError) as ex:
                    raise SummaryConflict(f"unreadable cached count for {name}") from ex
                if commits < rules["futility_min_commits"]:
                    status, reason = "futility", f"{name} has {commits} commits < {rules['futility_min_commits']}"
                    inferred_futility = True
        if status is None:
            return None
        if agg is None:
            if marker == "fault" and not reason:
                reason = "FAULT marker has no recorded reason"
            legacy_done = marker == "done" and bool(existing)
            if legacy_done:
                previous = next(iter(existing.values()))
                if any(copy != previous for copy in existing.values()):
                    raise SummaryConflict("provisional copies of the completed job disagree")
                gpu_h = previous["gpu_hours_wall"]
            try:
                if gpu_h is None:
                    clock = out / "gpu_clock.json"
                    if clock.exists():
                        gpu_h = E.read_json(clock)["seconds"] / 3600
                    elif marker is None and not inferred_futility:
                        gpu_h = 0.0
                published = previous["runs"] if legacy_done else ()
                if corrected_provisionals and not legacy_done:
                    # Preserve the supported qualifier repair only for previously reported refusal-only HT runs.
                    old = existing[next(iter(corrected_provisionals))]
                    published = [n for n, r in old["runs"].items()
                                 if r["arm"] == "HT" and recorded_ht_accept(r) is False and r["post_start"] is None]
                agg = E.jsonable(build_summary(ctx, status, gpu_h, reason, stamp, published_runs=published))
            except (KeyError, TypeError, ValueError, OSError) as ex:
                raise SummaryConflict("cannot build summary from the surviving caches") from ex
            if marker:
                agg["recovery_note"] = ("The legacy marker records the stop. Counts, H-id checks and harm labels "
                                        "use surviving caches. The original aggregate and wall time are unverified. "
                                        "The time field records this reconstruction.")
            if legacy_done:
                agg["recovery_note"] = ("The legacy DONE marker records completion. The complete run caches "
                                        "reproduce the provisional summary. Elapsed hours come from that summary. "
                                        "The original terminal wall time is unverified. The time field records recovery.")
            if inferred_futility:
                agg["recovery_note"] = "Recovered the futility stop from the cached first F and FB runs."
            if marker == "futility" or inferred_futility:
                rules = ctx.cfg["rules"]
                required = [run_name(a, ctx.cfg["user"], rules["futility_run_seed"]) for a in ("F", "FB")]
                if (set(agg["runs"]) != set(required)
                        or agg["runs"][required[1]]["commits"] >= rules["futility_min_commits"]):
                    raise SummaryConflict("futility recovery needs exactly the two pre-stop runs and qualifying FB count")
            validate_summary(ctx.cfg, agg, "rebuilt summary")
            for provisional in existing.values():
                if marker == "done":
                    # The old summary command rewrote the timestamp, elapsed hours and status.
                    # Check every scientific field against the complete cache before promoting it.
                    comparison = dict(agg, status="summary", time=provisional["time"],
                                      gpu_hours_wall=provisional["gpu_hours_wall"])
                    comparison.pop("recovery_note")
                    if prior_report_fields(provisional, comparison) != provisional:
                        raise SummaryConflict("completed run evidence disagrees with a provisional summary")
                elif any(agg["runs"].get(n) != r for n, r in provisional["runs"].items()):
                    raise SummaryConflict("cached runs disagree with a previous summary")
        if corrected_provisionals:
            for previous in existing.values():
                if previous["status"] == "summary":
                    check_provisional_evidence(previous, agg)
        destinations = paths if status == "summary" else [snapshot, *paths]
        for path in destinations:
            if existing.get(path) == agg and path not in corrected_provisionals:
                continue
            if source is None:
                E.save_json(agg, path)
                source = path
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                staged = path.with_suffix(".json.tmp")
                shutil.copyfile(source, staged)
                replace_retry(staged, path)
        if status != "summary" and marker is None:
            write_marker(out, status, reason, stamp)
        return agg


# --- main ---------------------------------------------------------------------------------------------------------------


def set_normal_priority() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00000020)
    except Exception:  # noqa: BLE001
        pass


def run_job(ctx: Ctx, clock, repo: Path | None, grid: dict | None = None, check_hashes=True, speed=None,
            *, summary_only=False) -> int:
    """Only an idle output can be recovered. OS locks release on normal exit and process death."""
    try:
        with ExitStack() as locks:
            locks.enter_context(FileLock(ctx.out / ".run.lock", timeout=0))
            if repo is not None:
                # Distinct private roots can publish to the same repository result.
                key = hashlib.sha256(os.fsencode(os.path.normcase(str(repo.resolve())))).hexdigest()
                locks.enter_context(FileLock(Path(tempfile.gettempdir()) / f"cg2-run-{key}.lock", timeout=0))
            E.save_json(E.LICENCE, ctx.out / "licence.json")
            agg = stage_summary(ctx, repo, "summary" if summary_only else None)
            if agg is not None:
                ctx.log(f"[summary] core {agg['core']['label']}")
                return DATA_STOP if not summary_only and agg["status"] in ("fault", "futility") else DONE_OK
            require_job_device(ctx)
            if clock is None:
                clock = E.Clock(ctx.out / "gpu_clock.json")
            with JobClock(clock) as budget:
                return _execute_job(ctx, budget, repo, grid, check_hashes, speed)
    except Timeout:
        ctx.log("[refused] another process is using this job output")
        return REFUSED
    except (SummaryConflict, BudgetError) as ex:
        ctx.log(f"[refused] {ex}")
        return REFUSED


def require_job_device(ctx: Ctx) -> None:
    """The registered production inputs require a visible CUDA/ROCm device; stand-in fixtures may use CPU."""
    registered = set(CG["frozen"]["sha256"].values())
    if ctx.dev == "cpu" and registered.isdisjoint(ctx.cfg["frozen"]["sha256"].values()):
        return
    try:
        device = torch.device(ctx.dev)
    except (RuntimeError, ValueError) as ex:
        raise BudgetError("invalid job device") from ex
    if (device.type != "cuda" or not torch.cuda.is_available()
            or (device.index is not None and device.index >= torch.cuda.device_count())):
        raise BudgetError("T15 execution requires a visible CUDA/ROCm device")


def _execute_job(ctx: Ctx, clock, repo: Path | None, grid: dict | None, check_hashes: bool, speed) -> int:
    """The job body after the gate: hash checks, the runs, the summary. Returns the exit code."""
    out, log, cfg = ctx.out, ctx.log, ctx.cfg
    try:
        if check_hashes:
            hs = check_frozen_hashes(cfg)
            E.save_json(hs, out / "hashes.json")
            log(f"[hashes] {len(hs)} pre-registered SHA-256 values match")
        ctx.ensure_model(resolve(cfg["frozen"]["base_ckpt"]))
        if grid is None:
            grid = E.read_json(ROOT / cfg["e2_grid"])
            log(f"[grid] E2 fit settings {grid['chosen']} (read only)")
        stop, why = stage_job(ctx, clock, grid, speed=speed)
        if stop == "futility":
            agg = stage_summary(ctx, repo, "futility", why, clock.hours())
            log(f"[stop] futility stop: {why}; core label {agg['core']['label']}")
            return DATA_STOP
        clock.save()
        agg = stage_summary(ctx, repo, "done", gpu_h=clock.hours())
        log(f"[summary] core {agg['core']['label']} harm {agg['harm']['per_arm']} wall h {agg['gpu_hours_wall']:.2f}")
        log("ALL DONE")
        return DONE_OK
    except HashFault as ex:
        log(f"[stop] hash fault: {ex} (label X)")
        stage_summary(ctx, repo, "fault", str(ex), clock.hours())
        return DATA_STOP
    except E.Paused:
        log("pause / stop: exit (resume with the same command)")
        return PAUSED
    except E.CapReached:
        clock.save()
        log(f"GPU cap {cfg['gpu_cap_hours']} h reached: stop; remaining runs not run (N / HN)")
        stage_summary(ctx, repo, "cap", gpu_h=clock.hours())
        return DONE_OK


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Commit guard v2 (first-word commits, harm test)")
    ap.add_argument("stage", choices=("all", "summary", "check", "smoke"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--device", default=None)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args(argv)
    cfg = merged_config()
    out = Path(a.out).resolve()
    if not E.check_out(out, DERIVED, own=OWN):
        print(f"never write into {out}", file=sys.stderr)
        return REFUSED
    if a.stage == "check":
        code, why = gate(cfg, check_presence=True)
        print(code, why)
        return code
    if a.stage == "smoke":
        if out == OUT.resolve() or DERIVED.resolve() in out.parents:
            print("a smoke run needs a scratch --out outside the derived folder", file=sys.stderr)
            return REFUSED
        sys.path.insert(0, str(HERE))
        import synthetic

        return synthetic.smoke_main(out)
    if a.stage == "all":
        code, why = gate(cfg)
        if code != 0:
            print(f"gate: {why}", file=sys.stderr)
            return code
    dev = a.device or ("cuda" if a.stage == "all" else "cpu")
    if dev != "cpu" and a.stage == "all":
        set_normal_priority()
    torch.set_num_threads(a.threads)
    out.mkdir(parents=True, exist_ok=True)
    log = E.Log(out / "run.log")
    ctx = Ctx(cfg, out, dev, log)
    log(f"start stage={a.stage} device={dev} torch={torch.__version__} pid={os.getpid()} "
        f"library cap {library_cap_status()}")
    repo = RESULTS if out == OUT.resolve() else None
    if a.stage == "summary":
        return run_job(ctx, None, repo, summary_only=True)
    try:
        from fidetype.utils.power import set_keep_awake
        set_keep_awake(True)
    except Exception:  # noqa: BLE001
        pass
    try:
        return run_job(ctx, None, repo)
    except Exception as ex:  # noqa: BLE001
        log(f"FAILED: {ex!r}")
        (out / "FAILED").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + f" {ex!r}", encoding="utf-8")
        raise
    finally:
        try:
            from fidetype.utils.power import set_keep_awake
            set_keep_awake(False)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    import cg2 as _cg2  # the classes of a checkpoint pickle as cg2.*, not __main__.*

    sys.exit(_cg2.main())
