"""bigP3BCI adapter: P300 speller EEG -> NeuralTextStream (flashes as stimulus events, choices as hypotheses).

Source: Mainsah, B., Fleeting, C., Balmat, T., Sellers, E., & Collins, L.
(2025). bigP3BCI: An Open, Diverse and Machine Learning Ready P300-based
Brain-Computer Interface Dataset (version 1.0.0). PhysioNet.
https://doi.org/10.13026/0byy-ry86 . Licence **CC BY 4.0**
(https://creativecommons.org/licenses/by/4.0/; PhysioNet ``LICENSE.txt``,
checked 2026-12-03). PhysioNet also asks to cite: Goldberger, A., Amaral, L.,
Glass, L., Hausdorff, J., Ivanov, P. C., Mark, R., ... & Stanley, H. E.
(2000). PhysioBank, PhysioToolkit, and PhysioNet: Components of a new
research resource for complex physiologic signals. Circulation, 101 (23),
e215-e220. The dataset gives each file's SHA-256 in ``SHA256SUMS.txt``.
What we derive from the data: decoder outputs (NTS streams), never the EEG.

This is our own code (Apache-2.0). No code comes with the dataset.

Data layout (dataset README and our checks)
-------------------------------------------
``bigP3BCI-data/Study<S>/<S>_<NN>/SE<NNN>/{Train,Test}/<paradigm>/*.edf``.
One EDF+ file is one run: the participant copy-spells one word, one
character per trial. 256 Hz. The file has these signals:

- ``EEG_<electrode>``: EEG in microvolts (Study A: 32 channels).
- ``<label>_<row>_<col>``: one 0/1 signal per speller item (the grid of
  Study A has 9 rows and 8 columns: 72 items). 1 while the item is lit.
- ``StimulusBegin`` (1 while a flash is on), ``StimulusCode`` (the flash
  group), ``StimulusType`` (1 if the flash holds the target: ground truth),
  ``PhaseInSequence`` (2 during a character trial), ``CurrentTarget``
  (1-based grid index of the target item, ``(row - 1) * cols + col``:
  ground truth).

The adapter reads these with :func:`fidetype.adapters.edf.read_edf`. The
target signals never go into a stream; they are used only to fit and to
score the decoder.

Streams
-------
:func:`write_replay` writes NTS JSON Lines (spec 6.2): per character
trial, one ``fidetype.stimulus`` extension event per flash (time, flash
group, lit items; never the target), one frame at the end of the trial
(log-posterior over the speller items and a last "no selection" column
``<none>``, ``vocab_type="other"``, ``blank_id=None``), one final
``hypothesis`` (the n-best items with their posterior,
``score_semantics="uncalibrated_prob"``; "no selection" has the empty text) and a ``segment_end``
with ``unit="trial"``. A consumer that does not know
``fidetype.stimulus`` ignores it (GEN-4, EXT-2).

Reference decoder
-----------------
:class:`FlashLda` is a small reference decoder (numpy only): bin-mean
amplitudes 0 to 0.8 s after each flash, shrinkage LDA (Ledoit-Wolf) for
target vs. non-target, and a Gaussian model of the LDA scores that turns
each flash into a log-likelihood ratio. :func:`item_log_posteriors` adds
the ratios of the flashes that lit each item, with a "no selection" class
(prior 0.5, ratio 0) so that a trial without any response does not look
sure. It is a baseline, not a result.

No text, no file name and no participant identifier go into ``meta``.
"""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from fidetype import __version__ as _FIDETYPE_VERSION

# --- dataset constants ----------------------------------------------------------

PHYSIONET_DOI = "10.13026/0byy-ry86"
DATASET_VERSION = "1.0.0"
LICENCE = "CC-BY-4.0"
ATTRIBUTION = ("bigP3BCI v1.0.0 by B. Mainsah, C. Fleeting, T. Balmat, E. Sellers and L. Collins (PhysioNet, "
               "https://doi.org/10.13026/0byy-ry86), licensed CC BY 4.0 "
               "(https://creativecommons.org/licenses/by/4.0/). Derived: decoder outputs.")
DATASET_SLUG = "bigp3bci"
ADAPTER_NAME = "fidetype.adapters.bigp3bci"
SOURCE = "bigp3bci-replay"
STIMULUS_EVENT = "fidetype.stimulus"

#: Catalogue metadata: read by fidetype.adapters.registry -> docs/adapters.md.
ADAPTER_INFO = {
    "id": "bigp3bci", "kind": "dataset-replay", "signal": "eeg", "status": "tested",
    "target": "bigP3BCI (PhysioNet, P300 speller EEG): flashes as stimulus events, speller choices as "
              "hypotheses, LDA reference decoder",
    "licence": "Code Apache-2.0. Data CC BY 4.0 (PhysioNet bigP3BCI v1.0.0).",
    "tests": ["tests/test_adapter_bigp3bci.py"], "docs": "docs/p300-speller.md",
    "support": "replay-only", "transport": ["dataset", "file"],
    "real_data_evidence": ["docs/p300-speller.md"],
    "test_covers": "CI: a synthetic P300 speller run written as an EDF file in the bigP3BCI layout, read back, "
                   "decoded and written as NTS. Real: Study A (13 participants, row-column paradigm) in a local "
                   "run; the numbers are in docs/p300-speller.md.",
    "frame_clock": "One NTS frame per selection, timed at the last included flash sample divided by sample "
                   "rate plus the response window end. A single frame cannot establish order within a "
                   "selection.",
    "limits": "Reads the EDF+ files of bigP3BCI. Row-column paradigm tested (Study A); checkerboard and random "
              "paradigms and other grids untested. The LDA decoder is a baseline. Replay only, no live speller.",
}

#: Display text of the speller items that are not one printable character.
ITEM_TEXT = {"Sp": " ", "Prd": ".", "Ret": "\n"}

_ITEM_RE = re.compile(r"^(.+)_(\d+)_(\d+)$")
_CONTROL = ("StimulusBegin", "StimulusCode", "StimulusType", "PhaseInSequence", "CurrentTarget")


@dataclass
class P300Run:
    """One speller run. ``flash_is_target`` and ``trial_target`` are ground truth: never put them in a stream."""

    eeg: np.ndarray  # (N, C) float32, microvolts
    channel_names: list[str]
    sample_rate: float
    item_labels: list[str]  # (V,) speller items, grid order (row by row)
    grid: tuple[int, int]  # (rows, cols)
    flash_samples: np.ndarray  # (F,) int: onset sample of each flash
    flash_codes: np.ndarray  # (F,) int: flash group (StimulusCode)
    flash_items: np.ndarray  # (F, V) bool: items lit by the flash
    flash_trial: np.ndarray  # (F,) int: character trial of the flash, -1 outside a trial
    flash_is_target: np.ndarray  # (F,) bool: truth
    trial_target: np.ndarray  # (n_trials,) int: item index of the target, -1 if unknown (truth)
    info: dict[str, Any] = field(default_factory=dict)

    @property
    def n_trials(self) -> int:
        return int(len(self.trial_target))

    @property
    def n_codes(self) -> int:
        """Number of flash groups per sequence (rows + columns for the row-column paradigm)."""
        c = self.flash_codes[self.flash_codes > 0]
        return int(len(np.unique(c))) if c.size else 0

    def target_text(self) -> str:
        """The spelled word (truth), for scoring only."""
        return "".join(item_text(self.item_labels[t]) if t >= 0 else "?" for t in self.trial_target)


def item_text(label: str) -> str:
    """Screen text of a speller item: the character, or ``[label]`` for a command key."""
    if not label:
        return ""
    if label in ITEM_TEXT:
        return ITEM_TEXT[label]
    return label if len(label) == 1 else f"[{label}]"


# --- reading ----------------------------------------------------------------------


def _rising(x: np.ndarray) -> np.ndarray:
    on = x > 0.5
    return np.flatnonzero(on & ~np.concatenate([[False], on[:-1]]))


def run_from_signals(signal: np.ndarray, labels: Sequence[str], sample_rate: float) -> P300Run:
    """Build a :class:`P300Run` from the signals of one file (``(N, S)``, one label per column)."""
    labels = list(labels)
    sig = np.asarray(signal)
    missing = [c for c in _CONTROL if c not in labels]
    if missing:
        raise ValueError(f"not a bigP3BCI speller file: no {missing[0]!r} signal")
    eeg_idx = [i for i, n in enumerate(labels) if n.startswith("EEG_")]
    if not eeg_idx:
        raise ValueError("no EEG_* signal")
    items = []
    for i, n in enumerate(labels):
        m = _ITEM_RE.match(n)
        if m and not n.startswith("EEG_"):
            items.append((int(m.group(2)), int(m.group(3)), m.group(1), i))
    if not items:
        raise ValueError("no speller item signals (<label>_<row>_<col>)")
    items.sort()
    rows, cols = max(r for r, _, _, _ in items), max(c for _, c, _, _ in items)
    pos = {(r, c): k for k, (r, c, _, _) in enumerate(items)}
    g = {c: sig[:, labels.index(c)] for c in _CONTROL}
    on = _rising(g["StimulusBegin"])
    flash_items = sig[on][:, [i for *_, i in items]] > 0.5
    # character trials: runs of PhaseInSequence == 2
    p2 = np.round(g["PhaseInSequence"]).astype(int) == 2
    starts = _rising(p2.astype(float))
    stops = np.flatnonzero(p2 & ~np.concatenate([p2[1:], [False]])) + 1
    trial = np.full(len(on), -1, dtype=np.int64)
    targets = []
    for k, (a, b) in enumerate(zip(starts, stops)):
        trial[(on >= a) & (on < b)] = k
        ct = np.round(g["CurrentTarget"][a:b]).astype(int)
        ct = ct[ct > 0]
        t = -1
        if ct.size:
            v = int(np.bincount(ct).argmax())
            r, c = (v - 1) // cols + 1, (v - 1) % cols + 1
            t = pos.get((r, c), -1)
        targets.append(t)
    return P300Run(
        eeg=np.ascontiguousarray(sig[:, eeg_idx], dtype=np.float32),
        channel_names=[labels[i] for i in eeg_idx], sample_rate=float(sample_rate),
        item_labels=[lab for _, _, lab, _ in items], grid=(rows, cols), flash_samples=on.astype(np.int64),
        flash_codes=np.round(g["StimulusCode"][on]).astype(np.int64), flash_items=flash_items,
        flash_trial=trial, flash_is_target=g["StimulusType"][on] > 0.5,
        trial_target=np.asarray(targets, dtype=np.int64),
    )


def read_run(path: str | PathLike[str]) -> P300Run:
    """Read one bigP3BCI EDF+ file (untrusted input: the EDF reader checks the header and the size)."""
    from fidetype.adapters.edf import read_edf

    r = read_edf(path)
    run = run_from_signals(r["signal"], r["labels"], r["sample_rate"])
    run.info["format"] = r["format"]
    return run


def find_runs(root: str | PathLike[str], study: str = "A", paradigm: str = "RC") -> dict[str, dict[str, list[Path]]]:
    """``{subject: {"train": [files], "test": [files]}}`` under ``bigP3BCI-data`` (or a folder inside it)."""
    base = Path(root)
    if (base / "bigP3BCI-data").is_dir():
        base = base / "bigP3BCI-data"
    sdir = base / f"Study{study}" if (base / f"Study{study}").is_dir() else base
    out: dict[str, dict[str, list[Path]]] = {}
    for f in sorted(sdir.glob(f"*/SE*/*/{paradigm}/*.edf")):
        phase = f.parent.parent.name.lower()
        if phase not in ("train", "test"):
            continue
        subj = f.parent.parent.parent.parent.name
        out.setdefault(subj, {"train": [], "test": []})[phase].append(f)
    return {s: v for s, v in out.items() if v["train"] and v["test"]}


# --- reference decoder -------------------------------------------------------------

#: Feature window of the reference decoder, seconds after the flash onset.
WINDOW_S = (0.0, 0.8)
N_BINS = 16
HIGHPASS_S = 1.0


def flash_features(run: P300Run, window_s: tuple[float, float] = WINDOW_S, n_bins: int = N_BINS,
                   highpass_s: float = HIGHPASS_S) -> np.ndarray:
    """Bin means of the EEG after each flash: ``(F, n_bins * C)`` float64.

    A causal high-pass first: each sample minus the mean of the last
    ``highpass_s`` seconds. Windows that leave the recording are clipped.
    """
    x = np.asarray(run.eeg, dtype=np.float64)
    N, C = x.shape
    fs = run.sample_rate
    cs = np.vstack([np.zeros((1, C)), np.cumsum(x, axis=0)])
    w = max(1, int(round(highpass_s * fs)))
    t = np.arange(N)
    lo = np.maximum(t + 1 - w, 0)
    x = x - (cs[t + 1] - cs[lo]) / (t + 1 - lo)[:, None]
    cs = np.vstack([np.zeros((1, C)), np.cumsum(x, axis=0)])
    edges = np.linspace(window_s[0] * fs, window_s[1] * fs, n_bins + 1).round().astype(int)
    idx = np.clip(run.flash_samples[:, None] + edges[None, :], 0, N)  # (F, nb + 1)
    sums = cs[idx]  # (F, nb + 1, C)
    width = np.maximum(np.diff(idx, axis=1), 1)[:, :, None]
    return (np.diff(sums, axis=1) / width).reshape(len(idx), -1)


def _ledoit_wolf(Z: np.ndarray) -> np.ndarray:
    """Ledoit-Wolf shrinkage covariance of centred rows ``Z`` (n, p)."""
    n, p = Z.shape
    S = Z.T @ Z / n
    mu = np.trace(S) / p
    d2 = float(np.sum((S - mu * np.eye(p)) ** 2))
    b2 = float(np.sum(np.sum(Z * Z, axis=1) ** 2)) / n**2 - float(np.sum(S * S)) / n
    lam = 0.0 if d2 <= 0 else min(max(b2 / d2, 0.0), 1.0)
    return (1 - lam) * S + lam * mu * np.eye(p)


@dataclass
class FlashLda:
    """Shrinkage LDA, target vs. non-target flash, plus a Gaussian score model (numpy only)."""

    w: np.ndarray  # (D,)
    b: float
    mu: np.ndarray  # (D,) feature centre
    scale: np.ndarray  # (D,) feature scale
    m_target: float = 1.0
    m_nontarget: float = -1.0
    var: float = 1.0

    @classmethod
    def fit(cls, X: np.ndarray, y: np.ndarray) -> "FlashLda":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=bool)
        if X.ndim != 2 or len(X) != len(y) or y.all() or not y.any():
            raise ValueError("X must be (F, D) with target and non-target flashes")
        mu, sd = X.mean(0), X.std(0) + 1e-9
        Z = (X - mu) / sd
        m1, m0 = Z[y].mean(0), Z[~y].mean(0)
        R = Z - np.where(y[:, None], m1, m0)
        w = np.linalg.solve(_ledoit_wolf(R), m1 - m0)
        b = -float(w @ (m1 + m0)) / 2
        model = cls(w, b, mu, sd)
        return model.fit_scores(model.score(X), y)

    def score(self, X: np.ndarray) -> np.ndarray:
        return ((np.asarray(X, dtype=np.float64) - self.mu) / self.scale) @ self.w + self.b

    def fit_scores(self, s: np.ndarray, y: np.ndarray) -> "FlashLda":
        """Fit the Gaussian score model (class means, pooled variance). Use held-out scores for honest ratios."""
        s, y = np.asarray(s, dtype=np.float64), np.asarray(y, dtype=bool)
        m1, m0 = float(s[y].mean()), float(s[~y].mean())
        var = float(np.concatenate([s[y] - m1, s[~y] - m0]).var()) + 1e-12
        return FlashLda(self.w, self.b, self.mu, self.scale, m1, m0, var)

    def llr(self, s: np.ndarray) -> np.ndarray:
        """Log-likelihood ratio target / non-target of each flash score."""
        s = np.asarray(s, dtype=np.float64)
        return (self.m_target - self.m_nontarget) / self.var * (s - (self.m_target + self.m_nontarget) / 2)

    def to_bytes(self) -> bytes:
        """The weights as ``.npz`` bytes."""
        buf = io.BytesIO()
        np.savez(buf, w=self.w, b=np.float64(self.b), mu=self.mu, scale=self.scale,
                 gauss=np.array([self.m_target, self.m_nontarget, self.var]))
        return buf.getvalue()

    def weights_sha256(self) -> str:
        """SHA-256 of :meth:`to_bytes` (for ``decoder.weights_sha256``)."""
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def save(self, path: str | PathLike[str]) -> str:
        """Write the weights as ``.npz`` and return their SHA-256 (for ``decoder.weights_sha256``)."""
        b = self.to_bytes()
        Path(path).write_bytes(b)
        return hashlib.sha256(b).hexdigest()

    @classmethod
    def load(cls, path: str | PathLike[str]) -> "FlashLda":
        with np.load(path, allow_pickle=False) as z:
            g = z["gauss"]
            return cls(z["w"], float(z["b"]), z["mu"], z["scale"], float(g[0]), float(g[1]), float(g[2]))


def trial_flashes(run: P300Run, sequences: int | None = None) -> list[np.ndarray]:
    """Flash indices of each trial; with ``sequences``, only the first ``sequences * n_codes`` flashes."""
    out = []
    keep = None if sequences is None else int(sequences) * max(run.n_codes, 1)
    for k in range(run.n_trials):
        f = np.flatnonzero(run.flash_trial == k)
        out.append(f if keep is None else f[:keep])
    return out


#: Column of the "no selection" class (the user did not attend to any item). Its hypothesis text is empty.
NONE_TOKEN = "<none>"
#: Prior probability of "no selection". The other items share the rest uniformly.
NONE_PRIOR = 0.5


def vocab(run: P300Run) -> list[str]:
    """The stream vocabulary: the speller items, then :data:`NONE_TOKEN`."""
    return [*run.item_labels, NONE_TOKEN]


def item_log_posteriors(run: P300Run, llr: np.ndarray, sequences: int | None = None,
                        none_prior: float = NONE_PRIOR) -> np.ndarray:
    """``(n_trials, V + 1)`` log-posterior of each speller item and of "no selection" (last column).

    Flashes are treated as independent. Item ``c`` has the summed ratio of
    the flashes that lit it; "no selection" (no target among the flashes)
    has ratio 0. Without the "no selection" class, the posterior of a trial
    with no response anywhere can still be sharp, because it is normalised
    over the items only.
    """
    llr = np.asarray(llr, dtype=np.float64)
    V = len(run.item_labels)
    if not 0.0 <= none_prior < 1.0:
        raise ValueError("none_prior must be in [0, 1)")
    with np.errstate(divide="ignore"):
        prior = np.concatenate([np.full(V, np.log((1 - none_prior) / V)), [np.log(none_prior)]])
    out = np.tile(prior, (run.n_trials, 1))
    for k, f in enumerate(trial_flashes(run, sequences)):
        if f.size == 0:
            continue
        L = prior + np.concatenate([run.flash_items[f].T.astype(np.float64) @ llr[f], [0.0]])
        m = L.max()
        out[k] = L - m - np.log(np.exp(L - m).sum())
    out[np.isnan(out)] = -np.inf
    return out


def nbest(log_post: np.ndarray, labels: Sequence[str], n: int = 5) -> list[tuple[str, float]]:
    """The ``n`` best of one trial: ``[(text, log-posterior), ...]``, best first; "no selection" has text ``""``."""
    lp = np.asarray(log_post, dtype=np.float64)
    order = [i for i in np.argsort(-lp, kind="stable") if np.isfinite(lp[i])][: max(1, int(n))]
    return [("" if labels[i] == NONE_TOKEN else str(labels[i]), float(lp[i])) for i in order]


# --- streams ------------------------------------------------------------------------


def _licence_meta(licence: str) -> dict[str, Any]:
    from fidetype.trust.licence import licence_meta

    return licence_meta(licence)


def stream_meta(run: P300Run | None = None, decoder_name: str = "fidetype-p300-lda-baseline",
                decoder_version: str = "0", weights_sha256: str | None = None, sequences: int | None = None,
                stream_id: str | None = None, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The ``meta`` of a speller replay stream (spec 3.4 keys). No text, no participant id."""
    replay: dict[str, Any] = {"dataset": DATASET_SLUG, "doi": PHYSIONET_DOI, "version": DATASET_VERSION,
                              "licence": LICENCE, "attribution": ATTRIBUTION}
    if sequences is not None:
        replay["sequences"] = int(sequences)
    m: dict[str, Any] = {
        "device.modality": "eeg",
        "device.model": "g.tec biosignal amplifier, scalp EEG (BCI2000 recording)",
        "device.invasive": False,
        "device.regulatory_status": "research",
        "decoder.name": decoder_name,
        "decoder.version": decoder_version,
        "decoder.causal": True,
        "decoder.lookahead_s": WINDOW_S[1],
        "decoder.calibration_method": "none",
        "adapter.name": ADAPTER_NAME,
        "adapter.version": _FIDETYPE_VERSION,
        "lm.name": "none",
        "user.personalized": True,
        "calibration.applied": False,
        "language": "en",
        "data.derived": True,
        **_licence_meta(LICENCE),
        "fidetype.vocab_id": "p300-speller.items+none",
        "fidetype.vocab_note": "speller item labels as the dataset names them (row by row; 'Sp' = space, "
                               "'Bs' = backspace, ...), then '<none>' = no item selected",
        "fidetype.timing": "one frame per character trial, at the last flash of the trial plus the feature "
                           "window; flash times from the StimulusBegin signal, seconds from the first sample",
        "fidetype.replay": replay,
    }
    if run is not None:
        m["device.channel_count"] = len(run.channel_names)
        m["fidetype.speller"] = {"grid": list(run.grid), "flash_groups": run.n_codes}
    if weights_sha256 is not None:
        m["decoder.weights_sha256"] = weights_sha256
    if stream_id is not None:
        m["stream.id"] = stream_id
    if extra:
        m.update(extra)
    return m


def write_replay(target: Any, run: P300Run, log_post: np.ndarray, *, sequences: int | None = None,
                 n_best: int = 5, meta: Mapping[str, Any] | None = None) -> int:
    """Write one run as NTS JSON Lines. Return the number of character trials written.

    ``target`` is a path or an open text file. Events per trial: one
    ``fidetype.stimulus`` per flash, one frame (log-posterior over the
    items), one final ``hypothesis`` (n-best, posterior probabilities),
    ``segment_end`` (``unit="trial"``). Trials without flashes are skipped.
    """
    from fidetype.writer import StreamWriter

    lp = np.asarray(log_post, dtype=np.float64)
    voc = vocab(run)
    if lp.shape != (run.n_trials, len(voc)):
        raise ValueError(f"log_post must be ({run.n_trials}, {len(voc)}), got {lp.shape}")
    fs = run.sample_rate
    md = dict(meta) if meta is not None else stream_meta(run, sequences=sequences)
    n = 0
    with StreamWriter(target, vocab=voc, vocab_type="other", blank_id=None, source=SOURCE,
                      latency=WINDOW_S[1], meta=md) as w:
        for k, f in enumerate(trial_flashes(run, sequences)):
            if f.size == 0:
                continue
            for i in f:
                w.event({"type": STIMULUS_EVENT, "t": round(float(run.flash_samples[i]) / fs, 6),
                         "stimulus": "flash", "code": int(run.flash_codes[i]),
                         "items": [run.item_labels[j] for j in np.flatnonzero(run.flash_items[i])]})
            t0 = float(run.flash_samples[f[0]]) / fs
            t_end = float(run.flash_samples[f[-1]]) / fs + WINDOW_S[1]
            w.frame(t_end, lp[k])
            w.hypothesis([(lab, float(np.exp(s))) for lab, s in nbest(lp[k], voc, n_best)],
                         is_final=True, id=f"trial-{k}", score_semantics="uncalibrated_prob",
                         t_start=t0, t_end=t_end)
            w.segment_end(t_end, unit="trial")
            n += 1
    return n


# --- synthetic runs (tests and the no-data demo) --------------------------------------

SYNTH_GRID = ("ABCDEF", "GHIJKL", "MNOPQR", "STUVWX", "YZ1234", "56789_")


def synthetic_run(word: str, rng: np.random.Generator, *, sequences: int = 5, n_channels: int = 8,
                  sample_rate: float = 128.0, amplitude: float = 4.0, noise: float = 6.0,
                  isi_s: float = 0.125) -> P300Run:
    """A synthetic row-column speller run that spells ``word`` on a 6 x 6 grid (``_`` = space).

    Target flashes add a positive bump near 0.35 s (a P300-like response)
    over posterior channels; the noise is white plus a slow drift.
    Synthetic data only: it is not a model of real EEG.
    """
    labels = [("Sp" if ch == "_" else ch) for row in SYNTH_GRID for ch in row]
    rows, cols = len(SYNTH_GRID), len(SYNTH_GRID[0])
    word = word.upper().replace(" ", "_")
    pos = {ch: (r, c) for r, row in enumerate(SYNTH_GRID) for c, ch in enumerate(row)}
    fs = float(sample_rate)
    isi = int(round(isi_s * fs))
    pre, post = int(round(1.0 * fs)), int(round(1.5 * fs))
    per_trial = pre + sequences * (rows + cols) * isi + post
    N = per_trial * len(word) + int(fs)
    t_ax = np.arange(int(round(0.8 * fs))) / fs
    bump = np.exp(-0.5 * ((t_ax - 0.35) / 0.08) ** 2)
    spatial = np.linspace(0.3, 1.0, n_channels)
    eeg = noise * rng.standard_normal((N, n_channels)) + np.cumsum(0.05 * rng.standard_normal((N, n_channels)), 0)
    flashes, codes, items, trial, is_t, targets = [], [], [], [], [], []
    for k, ch in enumerate(word):
        r0, c0 = pos[ch]
        targets.append(r0 * cols + c0)
        s = k * per_trial + pre
        for _ in range(sequences):
            for code in rng.permutation(rows + cols) + 1:
                lit = np.zeros(rows * cols, bool)
                if code <= rows:
                    lit[(code - 1) * cols:(code - 1) * cols + cols] = True
                else:
                    lit[(code - rows - 1)::cols] = True
                hit = bool(lit[r0 * cols + c0])
                if hit:
                    n = min(len(bump), N - s)
                    eeg[s:s + n] += amplitude * bump[:n, None] * spatial[None, :]
                flashes.append(s)
                codes.append(code)
                items.append(lit)
                trial.append(k)
                is_t.append(hit)
                s += isi
    return P300Run(eeg=eeg.astype(np.float32), channel_names=[f"EEG_S{i + 1}" for i in range(n_channels)],
                   sample_rate=fs, item_labels=labels, grid=(rows, cols),
                   flash_samples=np.asarray(flashes, np.int64), flash_codes=np.asarray(codes, np.int64),
                   flash_items=np.asarray(items, bool), flash_trial=np.asarray(trial, np.int64),
                   flash_is_target=np.asarray(is_t, bool), trial_target=np.asarray(targets, np.int64),
                   info={"synthetic": True, "per_trial_samples": per_trial, "pre_samples": pre})


def run_signals(run: P300Run, flash_s: float = 0.0625) -> tuple[np.ndarray, list[str]]:
    """The bigP3BCI signals of a run (EEG, items, control signals): ``(N, S)`` and the labels.

    The inverse of :func:`run_from_signals` for a run whose trials are
    contiguous (as :func:`synthetic_run` makes them).
    """
    N, C = run.eeg.shape
    fs = run.sample_rate
    rows, cols = run.grid
    V = len(run.item_labels)
    dur = max(1, int(round(flash_s * fs)))
    items = np.zeros((N, V), np.float32)
    begin, code, stype = (np.zeros(N, np.float32) for _ in range(3))
    for i, s in enumerate(run.flash_samples):
        sl = slice(int(s), min(int(s) + dur, N))
        items[sl] = run.flash_items[i]
        begin[sl], code[sl], stype[sl] = 1, run.flash_codes[i], float(run.flash_is_target[i])
    phase, target = np.zeros(N, np.float32), np.zeros(N, np.float32)
    for k in range(run.n_trials):
        f = run.flash_samples[run.flash_trial == k]
        if f.size == 0:
            continue
        a, b = int(f[0]), min(int(f[-1]) + dur + 1, N)
        phase[a:b] = 2
        if run.trial_target[k] >= 0:
            target[a:b] = run.trial_target[k] + 1
    labels = [*run.channel_names,
              *(f"{lab}_{j // cols + 1}_{j % cols + 1}" for j, lab in enumerate(run.item_labels)),
              "StimulusType", "PhaseInSequence", "StimulusBegin", "StimulusCode", "CurrentTarget"]
    sig = np.hstack([run.eeg, items, np.stack([stype, phase, begin, code, target], 1)])
    return sig, labels


def write_edf(path: str | PathLike[str], signal: np.ndarray, labels: Sequence[str], sample_rate: float,
              record_s: float = 1.0) -> Path:
    """Write a plain 16-bit EDF file (for synthetic test fixtures; no patient fields)."""
    sig = np.asarray(signal, dtype=np.float64)
    N, ns = sig.shape
    n = int(round(sample_rate * record_s))
    nrec = -(-N // n)
    sig = np.vstack([sig, np.zeros((nrec * n - N, ns))])
    pmin, pmax = sig.min(0), sig.max(0)
    same = pmax - pmin < 1e-9
    pmin, pmax = np.where(same, pmin - 1, pmin), np.where(same, pmax + 1, pmax)
    dmin, dmax = -32768, 32767
    dig = np.round((sig - pmin) / (pmax - pmin) * (dmax - dmin) + dmin).clip(dmin, dmax).astype("<i2")

    def f(v: Any, w: int) -> bytes:
        s = str(v).encode("ascii")[:w]
        return s + b" " * (w - len(s))

    def num(v: float) -> str:
        s = f"{v:.6g}"
        return s if len(s) <= 8 else f"{v:.2e}"

    h = (f("0", 8) + f("X X X X", 80) + f("Startdate X X X X", 80) + f("01.01.01", 8) + f("00.00.00", 8)
         + f(256 * (ns + 1), 8) + f("", 44) + f(nrec, 8) + f(num(record_s), 8) + f(ns, 4))
    cols = [[f(lab, 16) for lab in labels], [f("", 80)] * ns, [f("uV", 8)] * ns,
            [f(num(v), 8) for v in pmin], [f(num(v), 8) for v in pmax], [f(dmin, 8)] * ns, [f(dmax, 8)] * ns,
            [f("", 80)] * ns, [f(n, 8)] * ns, [f("", 32)] * ns]
    h += b"".join(b"".join(c) for c in cols)
    body = dig.reshape(nrec, n, ns).transpose(0, 2, 1).tobytes()
    p = Path(path)
    p.write_bytes(h + body)
    return p
