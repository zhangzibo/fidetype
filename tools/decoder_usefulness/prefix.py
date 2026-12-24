"""Build the missing chronological P11-01 input-shuffle control in memory."""
from hashlib import sha256
import re

import numpy as np

from fidetype.adapters.emg2qwerty import LICENCE, merge_to_key_ctc
from fidetype.benchmark.tracks import id_hash

# P11-01 prep.VOCAB in original column order.
VOCAB = ("<blank>", *map(chr, range(32, 127)), "\u232b", "\u23ce")


def prefix_control(store, model, session_log_probs, prompts, *, session, weights_sha256, initial_count):
    """Use admitted P11-01 SessionStore, CRT and emgdec.session_log_probs.

    prompts is the complete, independently checked validation-session roster.
    Return shuffled_prefix and the producer-side shuffled_control receipt.
    """
    if (type(initial_count) is not int or not 20 <= initial_count < len(prompts)
            or not re.fullmatch("[0-9a-f]{64}", weights_sha256)):
        raise ValueError("invalid prefix or checkpoint")
    group = id_hash("emg2qwerty", session)
    if tuple(store.vocab) != VOCAB:
        raise ValueError("unexpected P11-01 token order")
    n = store.n_frames(session)
    prev_idx = prev_lo = prev_end = -1
    for i, row in enumerate(prompts):
        idx, lo, hi, end = (row[k] for k in ("prompt_index", "lo", "hi", "end"))
        if (row["session"] != session or row["split"] != "val" or row["j"] != 0
                or row["unit"] != f"{group}#{idx}" or any(type(k) is not int for k in (idx, lo, hi, end))
                or idx <= prev_idx or lo < prev_lo or lo < 0 or hi - lo < 2 or hi > n or end != min(hi + 20, n)
                or end < prev_end or (i >= initial_count and lo < prev_end)):
            raise ValueError("invalid validation window or overlapping adaptation boundary")
        prev_idx, prev_lo, prev_end = idx, lo, end

    prefix = prompts[:initial_count]
    stop = prefix[-1]["end"]
    # Use P11-09's seed on the prefix only. Permute entire feature frames
    # (including gaps) before decoding, never logits or separate prompts.
    features = store.feat(session)[:stop]
    if features.shape != (stop, 32, 12) or features.dtype != np.float16:
        raise ValueError("expected P11-01 feature cache")
    seed = int(sha256(f"fidetype-p11-09-2026-11-19|shuffle|{session}".encode()).hexdigest()[:8], 16)
    perm = np.random.default_rng(seed).permutation(stop)
    shuffled = features[perm]
    if not np.isfinite(shuffled).all():
        raise ValueError("invalid prefix features")
    lp = session_log_probs(model, shuffled, "cpu")
    del shuffled
    if lp.shape != (stop, len(VOCAB)):
        raise ValueError("wrong CRT output size")
    windows, hashes = {}, {}
    for row in prefix:
        unit = row["unit"]
        x = merge_to_key_ctc(lp[row["lo"]:row["end"]], store.vocab)
        if not np.allclose(np.logaddexp.reduce(x, axis=1), 0, atol=1e-4):
            raise ValueError("invalid shuffled decoder probabilities")
        windows[unit] = x
        hashes[unit] = sha256(x.astype("<f4", copy=False).tobytes()).hexdigest()
    return windows, {
        "session": session, "weights_sha256": weights_sha256,
        "source_range": "session-start-to-prefix-end", "source_end": stop,
        "data.licence": LICENCE, "data.research_only": True,
        "permutation_sha256": sha256(perm.astype("<i8", copy=False).tobytes()).hexdigest(),
        "window_sha256": hashes,
    }
