"""Gaddy & Klein silent-speech facial EMG dataset: discovery, split, features, phoneme targets.

Source: D. Gaddy, D. Klein, "Digital Voicing of Silent Speech", EMNLP 2020
(doi 10.18653/v1/2020.emnlp-main.445). Data: Zenodo record 4064409
("Silent Speech EMG", v1.0, 2020-10-02), **CC BY 4.0** (attribution needed,
commercial use allowed). One file ``emg_data.tar.gz``.

This module is our own code (Apache-2.0). It copies no code from the
authors' repository ``dgaddy/silent_speech`` (MIT). We use two things that
the paper describes: the time-domain EMG features of Jou et al. (2006)
(paper section 3.1) and the published test / validation split (the file
``testset_largedev.json`` of that repository, MIT, read as data by
:func:`load_split`).

Layout of the extracted archive (``<root>/emg_data/``)::

    silent_parallel_data/<M-D>_silent/<i>_{emg.npy,info.json,button.npy,audio.flac,audio_clean.flac}
    voiced_parallel_data/<M-D>/<i>_...           same sentences as the silent session, read aloud
    nonparallel_data/<M-D>[_2]/<i>_...           read aloud only (no silent copy)
    closed_vocab/silent/<M-D>_silent/<i>_...     dates and times, silent
    closed_vocab/voiced/<M-D>/<i>_...            dates and times, aloud

``<i>_emg.npy`` is a (T, 8) array of raw EMG at 1000 Hz. ``<i>_info.json``
holds ``book``, ``sentence_index`` and ``text``. Recordings with
``sentence_index == -1`` and empty text are not sentences (we call them
"non-speech" recordings; the dataset does not define them).

The module has four parts, all numpy / scipy / standard library:

1. Discovery: :func:`parse_info`, :func:`discover`.
2. Split: :func:`load_split`, :func:`assign_split` (open vocabulary, the
   split of Gaddy & Klein 2020 / 2021 and of later papers).
3. Features: :func:`td_features` (5 time-domain features per channel and
   frame) plus :func:`stft_features` (16-point STFT magnitudes), 100 Hz frames.
4. Targets: :func:`normalize_sentence`, :func:`phoneme_target` (CMUdict
   pronunciations in the ``phoneme.arpabet-39-sil.sym1`` symbol vocabulary of
   :mod:`fidetype.adapters.b2t25`, so the existing phoneme -> word decoder
   :mod:`fidetype.lm.phoneme_words` reads the output without change).

Treat the extracted archive as untrusted data: :func:`load_emg` never
unpickles (``allow_pickle=False``); :func:`discover` and :func:`load_split`
check the file size before they read a JSON file, and :func:`parse_info` /
:func:`parse_split` turn malformed JSON (also too deep nesting) into
``ValueError``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import numpy as np

# --- dataset constants -----------------------------------------------------------

ZENODO_RECORD = 4064409
ZENODO_DOI = "10.5281/zenodo.4064409"
ARCHIVE_NAME = "emg_data.tar.gz"
ARCHIVE_SIZE = 3_919_507_637
ARCHIVE_MD5 = "7f97d2182b896652999b1b2d0c69fd7b"  # Zenodo
ARCHIVE_SHA256 = "1a4b205195185d2972923ed4fdaa71bb51cc01462c6b1ab279ed4d00acbd0089"  # computed by us, 2026-12-11
LICENCE = "CC-BY-4.0"
ATTRIBUTION = ("Gaddy, D. & Klein, D. (2020). Digital Voicing of Silent Speech. EMNLP 2020. "
               "Data: Silent Speech EMG, Zenodo, doi:10.5281/zenodo.4064409 (CC BY 4.0).")
#: The published split (repository ``dgaddy/silent_speech``, MIT): 200 validation + 100 test sentences.
SPLIT_FILE = "testset_largedev.json"

SAMPLE_RATE_HZ = 1000
N_CHANNELS = 8
#: Electrode sites (paper Table 3), channel order 1..8.
ELECTRODES = (
    "left cheek just above mouth", "left corner of chin", "below chin back 3 cm",
    "throat 3 cm left from Adam's apple", "mid-jaw right", "right cheek just below mouth",
    "right cheek 2 cm from nose", "back of right cheek, 4 cm in front of ear",
)

#: (group, folder under emg_data, mode, vocabulary)
GROUPS: tuple[tuple[str, str, str, str], ...] = (
    ("silent_parallel", "silent_parallel_data", "silent", "open"),
    ("voiced_parallel", "voiced_parallel_data", "voiced", "open"),
    ("nonparallel", "nonparallel_data", "voiced", "open"),
    ("closed_silent", "closed_vocab/silent", "silent", "closed"),
    ("closed_voiced", "closed_vocab/voiced", "voiced", "closed"),
)

_INFO_RE = re.compile(r"^(\d+)_info\.json$")
_INFO_MAX_BYTES = 1_000_000


def _read_small(path: Path, max_bytes: int = _INFO_MAX_BYTES) -> bytes:
    """Read a small file. Check the size on disk first, so a huge file is never read into memory."""
    if path.stat().st_size > max_bytes:
        raise ValueError(f"file too large: {path.name}")
    data = path.read_bytes()
    if len(data) > max_bytes:  # the file grew between stat() and read
        raise ValueError(f"file too large: {path.name}")
    return data


def _json_loads(data: bytes) -> object:
    """``json.loads`` of UTF-8 bytes. Every parse failure (also too deep nesting) becomes ``ValueError``."""
    try:
        return json.loads(data.decode("utf-8"))
    except RecursionError:
        raise ValueError("JSON nested too deeply") from None
    except UnicodeDecodeError as e:
        raise ValueError(f"not UTF-8: {e}") from None


# --- 1. discovery ----------------------------------------------------------------

@dataclass(frozen=True)
class Utterance:
    """One recording of the dataset (paths and labels, no signal)."""

    group: str           # silent_parallel / voiced_parallel / nonparallel / closed_silent / closed_voiced
    mode: str            # silent / voiced
    vocab: str           # open / closed
    session: str         # folder name, e.g. "5-10_silent"
    index: int           # the <i> of the file names
    book: str
    sentence_index: int
    text: str
    n_chunks: int
    emg_path: Path

    @property
    def key(self) -> tuple[str, int]:
        """The sentence identity used by the published split: ``(book, sentence_index)``."""
        return (self.book, self.sentence_index)

    @property
    def is_speech(self) -> bool:
        """True for a sentence recording (not a non-speech recording)."""
        return self.sentence_index >= 0 and bool(self.text.strip())

    @property
    def session_day(self) -> str:
        """The recording day, the same for a silent session and its voiced twin (``5-10``)."""
        return self.session.removesuffix("_silent")


def parse_info(data: bytes) -> dict:
    """Parse and check one ``<i>_info.json``. Return ``book``, ``sentence_index``, ``text``, ``n_chunks``."""
    if len(data) > _INFO_MAX_BYTES:
        raise ValueError("info file too large")
    d = _json_loads(data)
    if not isinstance(d, dict):
        raise ValueError("info is not an object")
    book = d.get("book", "")
    si = d.get("sentence_index", -1)
    text = d.get("text", "")
    chunks = d.get("chunks", [])
    if not isinstance(book, str) or not isinstance(text, str) or isinstance(si, bool) or not isinstance(si, int):
        raise ValueError("bad info field types")
    if not isinstance(chunks, list):
        raise ValueError("bad chunks")
    return {"book": book, "sentence_index": si, "text": text, "n_chunks": len(chunks)}


def find_root(path: str | PathLike[str]) -> Path:
    """Return the ``emg_data`` folder (accepts it or its parent)."""
    p = Path(path)
    if (p / "emg_data").is_dir():
        p = p / "emg_data"
    if not p.is_dir():
        raise FileNotFoundError(p)
    return p


def discover(root: str | PathLike[str]) -> list[Utterance]:
    """List every recording under ``root`` (sorted by group, session, index).

    Files that do not follow the layout are ignored. A recording needs both
    ``<i>_info.json`` and ``<i>_emg.npy``.
    """
    base = find_root(root)
    out: list[Utterance] = []
    for group, folder, mode, vocab in GROUPS:
        gdir = base / folder
        if not gdir.is_dir():
            continue
        for sdir in sorted(p for p in gdir.iterdir() if p.is_dir()):
            for f in sorted(sdir.iterdir()):
                m = _INFO_RE.match(f.name)
                if not m:
                    continue
                i = int(m.group(1))
                emg = sdir / f"{i}_emg.npy"
                if not emg.is_file():
                    continue
                info = parse_info(_read_small(f))
                out.append(Utterance(group, mode, vocab, sdir.name, i, info["book"], info["sentence_index"],
                                     info["text"], info["n_chunks"], emg))
    out.sort(key=lambda u: (u.group, u.session, u.index))
    return out


# --- 2. split --------------------------------------------------------------------

@dataclass(frozen=True)
class Split:
    """The published split: sentence keys ``(book, sentence_index)`` for validation and test."""

    dev: frozenset[tuple[str, int]]
    test: frozenset[tuple[str, int]]
    n_dev_entries: int = 0   # list length in the file (may hold duplicates)
    n_test_entries: int = 0


def parse_split(data: bytes, strict: bool = True) -> Split:
    """Parse a split file: ``{"dev": [[book, idx], ...], "test": [[book, idx], ...]}``.

    ``strict``: raise if dev and test share a key. (The published
    ``testset_largedev.json`` has none; the older ``testset_origdev.json`` has 2.)
    Duplicate entries inside one list are allowed: the published test list has
    100 entries and 99 distinct keys.
    """
    d = _json_loads(data)
    if not isinstance(d, dict) or "dev" not in d or "test" not in d:
        raise ValueError("split needs 'dev' and 'test'")

    def keys(v: object) -> frozenset[tuple[str, int]]:
        if not isinstance(v, list):
            raise ValueError("split entries must be a list")
        out = set()
        for e in v:
            if (not isinstance(e, list) or len(e) != 2 or not isinstance(e[0], str)
                    or isinstance(e[1], bool) or not isinstance(e[1], int)):
                raise ValueError(f"bad split entry {e!r}")
            out.add((e[0], e[1]))
        return frozenset(out)

    s = Split(keys(d["dev"]), keys(d["test"]), len(d["dev"]), len(d["test"]))
    if strict and s.dev & s.test:
        raise ValueError("dev and test overlap")
    return s


def load_split(path: str | PathLike[str], strict: bool = True) -> Split:
    """Read a split file (at most 1 MB, checked before the read). See :func:`parse_split`."""
    return parse_split(_read_small(Path(path)), strict)


def assign_split(utts: Iterable[Utterance], split: Split) -> dict[str, list[Utterance]]:
    """Assign open-vocabulary sentence recordings to ``train`` / ``dev`` / ``test``.

    - ``test`` and ``dev``: **silent** recordings whose sentence key is in the split
      (the literature evaluates on silent EMG only).
    - ``held_out_voiced``: voiced recordings of a dev or test sentence. They are
      not used for training (no sentence text of dev / test reaches training).
    - ``train``: every other open-vocabulary sentence recording, silent or voiced.

    Closed-vocabulary and non-speech recordings are not assigned.
    """
    out: dict[str, list[Utterance]] = {"train": [], "dev": [], "test": [], "held_out_voiced": []}
    for u in utts:
        if u.vocab != "open" or not u.is_speech:
            continue
        if u.key in split.test or u.key in split.dev:
            if u.mode == "silent":
                out["test" if u.key in split.test else "dev"].append(u)
            else:
                out["held_out_voiced"].append(u)
        else:
            out["train"].append(u)
    return out


# --- 3. signal and features ------------------------------------------------------

def load_emg(path: str | PathLike[str], max_samples: int = 2_000_000) -> np.ndarray:
    """Load one ``<i>_emg.npy`` as float32 (T, 8). No pickles; shape and value checks."""
    x = np.load(path, allow_pickle=False, mmap_mode="r")
    if x.ndim != 2 or x.shape[1] != N_CHANNELS:
        raise ValueError(f"expected (T, {N_CHANNELS}), got {x.shape}")
    if x.shape[0] > max_samples:
        raise ValueError(f"too many samples: {x.shape[0]}")
    x = np.asarray(x, dtype=np.float32)
    if not np.isfinite(x).all():
        raise ValueError("non-finite EMG values")
    return x


def clean_emg(x: np.ndarray, fs: float = SAMPLE_RATE_HZ, highpass_hz: float = 2.0,
              mains_hz: float = 60.0, n_harmonics: int = 8, notch_q: float = 30.0) -> np.ndarray:
    """Remove drift (Butterworth high-pass) and mains hum (notches at ``mains_hz`` and harmonics).

    Zero-phase (forward-backward) filters, as the paper describes for its
    recording pipeline. Input and output (T, C).
    """
    from scipy import signal

    y = np.asarray(x, dtype=np.float64)
    padlen = min(y.shape[0] - 1, 3 * 64)
    if y.shape[0] < 16:
        return (y - y.mean(axis=0, keepdims=True)).astype(np.float32)
    sos = signal.butter(3, highpass_hz, btype="highpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, y, axis=0, padlen=padlen)
    for k in range(1, n_harmonics + 1):
        f0 = mains_hz * k
        if f0 >= fs / 2:
            break
        b, a = signal.iirnotch(f0, notch_q, fs=fs)
        y = signal.filtfilt(b, a, y, axis=0, padlen=padlen)
    return y.astype(np.float32)


def triangular_kernel(fs: float = SAMPLE_RATE_HZ, cutoff_hz: float = 134.0) -> np.ndarray:
    """A triangular low-pass FIR (two equal moving averages) whose -3 dB point is nearest ``cutoff_hz``."""
    best, best_err = np.array([1.0]), np.inf
    for half in range(2, 64):
        ma = np.ones(half) / half
        k = np.convolve(ma, ma)
        f = np.linspace(0, fs / 2, 2048)
        h = np.abs(np.exp(-2j * np.pi * np.outer(f / fs, np.arange(k.size))) @ k)
        idx = np.argmax(h < np.sqrt(0.5))
        err = abs(f[idx] - cutoff_hz)
        if err < best_err:
            best, best_err = k, err
    return best


def frame_count(n_samples: int, frame_len: int, hop: int) -> int:
    """Number of whole frames."""
    return 0 if n_samples < frame_len else 1 + (n_samples - frame_len) // hop


def _frames(x: np.ndarray, frame_len: int, hop: int) -> np.ndarray:
    """(T, C) -> (F, frame_len, C) strided view."""
    n = frame_count(x.shape[0], frame_len, hop)
    s0, s1 = x.strides
    return np.lib.stride_tricks.as_strided(x, (n, frame_len, x.shape[1]), (hop * s0, s0, s1), writeable=False)


def td_features(x: np.ndarray, fs: float = SAMPLE_RATE_HZ, frame_ms: float = 27.0, hop_ms: float = 10.0,
                cutoff_hz: float = 134.0) -> np.ndarray:
    """Jou et al. (2006) time-domain features, (F, 5 * C), channel-major.

    Per channel and frame: mean of x_low^2, mean of x_low, mean of x_high^2,
    mean of |x_high|, zero-crossing rate of x_high. ``x_low`` is the
    triangular low-pass of the channel, ``x_high = x - x_low``.
    """
    x = np.ascontiguousarray(x, dtype=np.float32)
    k = triangular_kernel(fs, cutoff_hz)
    low = np.stack([np.convolve(x[:, c], k, mode="same") for c in range(x.shape[1])], axis=1).astype(np.float32)
    high = np.ascontiguousarray(x - low)
    fl, hop = int(round(frame_ms * fs / 1000)), int(round(hop_ms * fs / 1000))
    lf, hf = _frames(low, fl, hop), _frames(high, fl, hop)
    sign = np.signbit(hf)
    zcr = (sign[:, 1:, :] != sign[:, :-1, :]).mean(axis=1)
    feats = np.stack([(lf ** 2).mean(axis=1), lf.mean(axis=1), (hf ** 2).mean(axis=1), np.abs(hf).mean(axis=1), zcr],
                     axis=2)  # (F, C, 5)
    return feats.reshape(feats.shape[0], x.shape[1] * 5).astype(np.float32)


def stft_features(x: np.ndarray, fs: float = SAMPLE_RATE_HZ, frame_ms: float = 27.0, hop_ms: float = 10.0,
                  n_fft: int = 16) -> np.ndarray:
    """Magnitudes of an ``n_fft``-point FFT per frame: the ``n_fft`` samples at the frame centre, Hann
    window. Shape (F, (n_fft // 2 + 1) * C), channel-major."""
    x = np.ascontiguousarray(x, dtype=np.float32)
    fl, hop = int(round(frame_ms * fs / 1000)), int(round(hop_ms * fs / 1000))
    fr = _frames(x, fl, hop)  # (F, fl, C)
    n = min(n_fft, fl)
    off = (fl - n) // 2
    seg = fr[:, off:off + n, :] * np.hanning(n)[None, :, None].astype(np.float32)
    mag = np.abs(np.fft.rfft(seg, n=n_fft, axis=1))  # (F, n_fft//2+1, C)
    return np.transpose(mag, (0, 2, 1)).reshape(fr.shape[0], mag.shape[1] * x.shape[1]).astype(np.float32)


def emg_features(x: np.ndarray, fs: float = SAMPLE_RATE_HZ, clean: bool = True, with_stft: bool = True) -> np.ndarray:
    """The default 100 Hz feature frames: cleaned signal -> TD features (+ STFT), log-compressed energies.

    Energy-like columns (powers, mean |x|, STFT magnitudes) get ``log(1e-6 + v)``;
    the mean and the zero-crossing rate stay linear. 8 channels -> 40 TD (+ 72 STFT) = 112 columns.
    """
    y = clean_emg(x, fs) if clean else np.asarray(x, dtype=np.float32)
    td = td_features(y, fs)
    c = y.shape[1]
    td = td.reshape(td.shape[0], c, 5)
    td[:, :, [0, 2, 3]] = np.log(1e-6 + td[:, :, [0, 2, 3]])
    parts = [td.reshape(td.shape[0], -1)]
    if with_stft:
        parts.append(np.log(1e-6 + stft_features(y, fs)))
    return np.concatenate(parts, axis=1).astype(np.float32)


def fit_norm(feats: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Per-column mean and std over a list of (F, D) arrays (std floored at 1e-3)."""
    cat = np.concatenate([f for f in feats if f.size], axis=0).astype(np.float64)
    return cat.mean(axis=0).astype(np.float32), np.maximum(cat.std(axis=0), 1e-3).astype(np.float32)


# --- 4. text and phoneme targets -------------------------------------------------

_QUOTES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "`": "'"})
#: Letters that NFKD does not split into an ASCII letter plus a mark (applied after lower-casing).
_LIGATURES = str.maketrans({"æ": "ae", "œ": "oe", "ß": "ss", "ø": "o", "đ": "d", "ð": "d", "þ": "th", "ł": "l",
                            "ı": "i"})


def _fold(text: str) -> str:
    """Lower case, curly apostrophes -> ``'``, ligatures expanded, accents removed (NFKD)."""
    t = unicodedata.normalize("NFKD", text.translate(_QUOTES).lower().translate(_LIGATURES))
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def normalize_sentence(text: str) -> str:
    """Lower case, curly apostrophes -> ``'``, keep ``a``-``z``, digits and inner apostrophes, single spaces.

    Ligatures become two letters (``æ`` -> ``ae``, ``œ`` -> ``oe``) and accents are removed
    (``café`` -> ``cafe``). Every other character becomes a word break. So a **hyphen splits a
    word**: ``well-known`` -> ``well known`` (two CMUdict look-ups; the dash ``——`` also becomes
    a break). A letter outside ``a``-``z`` that survives this folding (for example Greek) is dropped
    here; :func:`dropped_letters` lists such letters, and :func:`phoneme_target` treats a word that
    lost one as out of vocabulary.
    """
    t = _fold(text)
    t = "".join(ch if ("a" <= ch <= "z" or "0" <= ch <= "9" or ch == "'") else " " for ch in t)
    words = [w.strip("'") for w in t.split()]
    return " ".join(w for w in words if w)


def dropped_letters(text: str) -> list[str]:
    """Letters (Unicode category ``L*``) that :func:`normalize_sentence` drops, in order of appearance."""
    out: list[str] = []
    for ch in _fold(text):
        if unicodedata.category(ch).startswith("L") and not ("a" <= ch <= "z"):
            if ch not in out:
                out.append(ch)
    return out


def phoneme_target(text: str, prons: Mapping[str, Sequence[str]]) -> tuple[str | None, list[str]]:
    """Return ``(symbols, oov)``: the symbol string of the first CMUdict pronunciation of each word,
    words joined by a space (the SIL token), and the list of words without a pronunciation.

    ``prons`` maps a word to its symbol strings (:attr:`fidetype.lm.phoneme_words.PronLexicon.prons`).
    ``symbols`` is ``None`` when a word is out of vocabulary. If the text holds a letter that the
    normalisation drops (:func:`dropped_letters`), the target is ``None`` too and ``oov`` holds
    ``"<dropped:x>"`` for each such letter: a word that lost a letter would get a wrong pronunciation.
    """
    words = normalize_sentence(text).split()
    oov = [w for w in words if not prons.get(w)] + [f"<dropped:{c}>" for c in dropped_letters(text)]
    if oov or not words:
        return None, oov
    return " ".join(prons[w][0] for w in words), []


def ctc_min_frames(ids: Sequence[int]) -> int:
    """The fewest CTC output frames that can emit ``ids``: its length plus one blank per adjacent repeat."""
    return len(ids) + sum(1 for a, b in zip(ids[:-1], ids[1:]) if a == b)


def count_ctc_infeasible(target_lens: Iterable[int], out_lens: Iterable[int]) -> int:
    """How many items have a CTC target that needs more frames than the model outputs.

    ``target_lens`` are :func:`ctc_min_frames` values. CTC cannot align such an item (its loss is
    infinite; ``zero_infinity`` sets it to 0, so the item teaches nothing). Log this count.
    """
    return sum(1 for t, o in zip(target_lens, out_lens) if t > o)


def symbol_ids(symbols: str) -> np.ndarray:
    """Symbol string -> int64 ids in :data:`fidetype.adapters.b2t25.SYMBOL_VOCAB` (0 is the CTC blank)."""
    from fidetype.adapters.b2t25 import SYMBOL_VOCAB

    index = {s: i for i, s in enumerate(SYMBOL_VOCAB)}
    try:
        return np.array([index[c] for c in symbols], dtype=np.int64)
    except KeyError as e:
        raise ValueError(f"unknown symbol {e.args[0]!r}") from None


def load_prons(path: str | PathLike[str]) -> dict[str, list[str]]:
    """CMUdict -> ``{word: [symbol string, ...]}`` in the b2t25 symbol vocabulary."""
    from fidetype.adapters.b2t25 import phonemes_to_symbols
    from fidetype.lm.phoneme_words import PronLexicon

    lex = PronLexicon.from_cmudict(path, phonemes_to_symbols, keep=lambda w: bool(re.fullmatch(r"[a-z']+", w)))
    return lex.prons


# --- inventory -------------------------------------------------------------------

def inventory(utts: Sequence[Utterance], split: Split | None = None,
              n_samples: Mapping[Path, int] | None = None) -> dict:
    """Counts per group (recordings, sentence recordings, sessions, unique sentences, hours if
    ``n_samples`` is given) and the split sizes. No text in the result."""
    rep: dict = {"groups": {}}
    for group, _, mode, vocab in GROUPS:
        us = [u for u in utts if u.group == group]
        sp = [u for u in us if u.is_speech]
        g = {"mode": mode, "vocab": vocab, "recordings": len(us), "sentence_recordings": len(sp),
             "non_speech_recordings": len(us) - len(sp), "sessions": sorted({u.session for u in us}),
             "unique_sentences": len({u.key if u.vocab == "open" else u.text for u in sp})}
        if n_samples is not None:
            g["hours_all"] = round(sum(n_samples[u.emg_path] for u in us) / SAMPLE_RATE_HZ / 3600, 3)
            g["hours_sentences"] = round(sum(n_samples[u.emg_path] for u in sp) / SAMPLE_RATE_HZ / 3600, 3)
        rep["groups"][group] = g
    rep["books"] = dict(Counter(u.book for u in utts if u.is_speech and u.vocab == "open"))
    if split is not None:
        a = assign_split(utts, split)
        rep["split"] = {k: len(v) for k, v in a.items()}
        rep["split"]["dev_keys"] = len(split.dev)
        rep["split"]["test_keys"] = len(split.test)
        rep["split"]["dev_entries"] = split.n_dev_entries
        rep["split"]["test_entries"] = split.n_test_entries
        found = {u.key for u in a["test"]}
        rep["split"]["test_keys_found_silent"] = len(found)
        rep["split"]["dev_keys_found_silent"] = len({u.key for u in a["dev"]})
        if n_samples is not None:
            for k in ("train", "dev", "test"):
                rep["split"][f"{k}_hours"] = round(sum(n_samples[u.emg_path] for u in a[k]) / SAMPLE_RATE_HZ / 3600, 3)
    return rep
