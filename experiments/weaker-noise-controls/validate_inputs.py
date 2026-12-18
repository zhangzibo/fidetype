"""Check validation metadata for the two weaker noise levels. No replay or file I/O.

Read one JSON object from stdin with exactly decoder, split and tracks.
Use t15 or m413 with val_select (722 rows), or t12 with trust_pool
(480 rows from fit_a and calibration). See the historical P14-03 plan.
tracks.real contains [role, opaque_trial_sha256, frames, vocab_size] rows.
tracks.noise_mix_5 and tracks.noise_mix_10 append the same noise_sha256
to each matching row. Hash the shared noise matrix before mixing as
little-endian float64 bytes in C order. Use a fresh draw for each trial.

Pipe validation JSON to validate_inputs.py --roster-sha256 PIN.
Compute PIN from an independent validation roster and expected draw schedule.
Hash the compact UTF-8 JSON array [decoder, split, ordered_rows] with no spaces.
Each ordered row is [role, opaque_trial_sha256, frames, vocab_size, noise_sha256].
Do not derive PIN from the submitted tracks. Old real-only pins are invalid.
A digest binds declared metadata, not the underlying signals or the mix math.
Only aggregate counts go to stdout. No cards, answers or paths are accepted.
"""

import argparse
from hashlib import sha256
import json
import re
import sys

from fidetype.adapters.b2t25 import SYMBOL_VOCAB
from fidetype.benchmark.hallucination import noise_mix_key


LEVELS = tuple(noise_mix_key(v) for v in (.05, .10))
T15 = ("val_select", 722, {"val_select"})
SPLITS = {"t15": T15, "m413": T15, "t12": ("trust_pool", 480, {"fit_a", "calibration"})}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def validate(doc, pin):
    if type(doc) is not dict or set(doc) != {"decoder", "split", "tracks"}:
        raise ValueError("expected validation metadata only")
    decoder, tracks = doc["decoder"], doc["tracks"]
    if not isinstance(decoder, str) or decoder not in SPLITS:
        raise ValueError("unknown decoder")
    split, n, roles = SPLITS[decoder]
    if doc["split"] != split or type(tracks) is not dict or set(tracks) != {"real", *LEVELS}:
        raise ValueError("wrong split or tracks")
    if any(type(rows) is not list or len(rows) != n for rows in tracks.values()):
        raise ValueError("incomplete validation roster")
    real = tracks["real"]
    seen, present = set(), set()
    for row in real:
        if type(row) is not list or len(row) != 4:
            raise ValueError("wrong metadata width")
        role, key, frames, vocab = row
        if (type(role) is not str or role not in roles or not isinstance(key, str)
                or not re.fullmatch("[0-9a-f]{64}", key) or key in seen
                or type(frames) is not int or frames < 1
                or type(vocab) is not int or vocab != len(SYMBOL_VOCAB)):
            raise ValueError("invalid trial metadata")
        seen.add(key)
        present.add(role)
    if present != roles:
        raise ValueError("missing validation role")
    draws = set()
    for source, low, high in zip(real, *(tracks[k] for k in LEVELS), strict=True):
        for mixed in (low, high):
            if (type(mixed) is not list or len(mixed) != 5 or mixed[:4] != source
                    or type(mixed[2]) is not int or type(mixed[3]) is not int
                    or type(mixed[4]) is not str or not re.fullmatch("[0-9a-f]{64}", mixed[4])):
                raise ValueError("misaligned noise inputs")
        if low[4] != high[4] or low[4] in draws:
            raise ValueError("noise draws differ across levels or repeat across trials")
        draws.add(low[4])
    # Both levels now have identical rows, including the ordered real fields.
    raw = json.dumps([decoder, split, tracks[LEVELS[0]]], separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != pin:
        raise ValueError("validation roster and draw digest mismatch")
    return dict(decoder=decoder, split=split, paired_rows=n, levels=list(LEVELS), metadata_only=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--roster-sha256", required=True, metavar="PIN",
                        help="independent SHA-256 of decoder, split and ordered trials with draw digests")
    args = parser.parse_args(argv)
    try:
        report = validate(json.load(sys.stdin, object_pairs_hook=unique), args.roster_sha256)
    except (ValueError, TypeError, RecursionError):
        parser.error("validation metadata rejected")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
