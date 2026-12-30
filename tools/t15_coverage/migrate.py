"""Private in-memory adapter for the proposed T15 validation split. No scorer.

Supply variant._roster() units from the independently checked draft and plain,
immutable evidence throughout the call. A custodian must independently bind
the native references, positions and lengths to the original validation files,
and each manifest to the checkpoint, frozen guard, decoder matrices and replay.
Keep all inputs, pins and both returned maps private. The digest functions
describe the publisher format. Rehashing a candidate cannot establish trust.

M4 decode.py only saved keyed logits. P14-03 decisions by offset lack the
keys, n-best lists and controls. P6-02b produced guard rows for a different
103-unit subset. A new replay must retain the original key and reference hash
alongside each P6-02 guard_row using the proposed unit, including shuffled
frames seeded by that unit and same-length uniform log probabilities (zeros).
Those are output-level controls. No old row can simply be relabeled.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re
import warnings

from fidetype.adapters import b2t25
from fidetype.benchmark import scorecard as sc

from . import variant as v

# Candidate digest from README and published model pins from tools/validation_noise/audit.py.
DRAFT = "7125b26ab1281ea32164b828211c9c5957494a541eb6216e3267135c60cf8300"
# SHA-256 of the draft's public unit hashes in file order, LF-separated, no final LF.
# The SDK entries_digest sorts its input and cannot detect a permutation.
ORDER_SHA256 = "4024eb0b629f61cfa44e383992b568b8bbfa1e419e1adf40fd17a2111d0af5c5"
MODELS = {
    "m4-12": ("m4-12-fixed0", "2b92ab33d12d4b887eed150b09749fec303e3286aa84e05442721444a9351fd5"),
    "m4-13": ("m4-13-long0", "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"),
}
KINDS = ("real", *sc.CONTROL_KINDS)


class RepeatedPromptWarning(UserWarning):
    """Published split-level overlap evidence for this draft pair."""


@dataclass(frozen=True, repr=False)
class Reference:
    """Sorted data_val.hdf5 position, prepared words and input_features.shape[0]."""
    key: str
    position: int
    text: str
    bins: int


@dataclass(frozen=True, repr=False)
class Record:
    """One full session|val_eval|i|L0 key, matrix shape and SDK guard row."""
    key: str
    reference_hash: str
    shape: tuple[int, int]
    run: str
    kind: str
    row: dict


@dataclass(frozen=True, repr=False)
class Manifest:
    """One decoder's independently retained replay, tied to the exact native truth."""
    truth_sha256: str
    checkpoint_sha256: str
    guard_sha256: str
    records: tuple[Record, ...]


def _digest(parts):
    raw = json.dumps([DRAFT, *parts], sort_keys=True, default=vars, allow_nan=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def truth_digest(references):
    return _digest(["native-v1", sorted(references, key=lambda r: r.key)])


def manifest_digest(decoder, manifest):
    rows = sorted(manifest.records, key=lambda r: (r.kind, r.key))
    return _digest(["guard-v1", decoder, manifest.truth_sha256, manifest.checkpoint_sha256,
                    manifest.guard_sha256, rows])


def _require(ok):
    if not ok:
        raise ValueError("invalid migration evidence")


def _truth(units, references):
    # Use the same join as migration_index, with no file reads. Never zip
    # independent producer orders together, even when the prompts repeat.
    text = [v.hb._norm(r.text) for r in references]
    offsets = v._index(units, ((r.key, v.hb._text_hash(t)) for r, t in zip(references, text, strict=True)))
    truth, shapes = {}, {}
    for u in units:
        h = v._hash(u.id)
        i = offsets[h]
        ref, words = references[i], text[i]
        session, part, number = u.id.split("|")
        _require(part == "val_eval" and session == u.group and number == str(int(number)) and int(number) >= 0)
        _require(type(ref.position) is int and ref.position == 2 * int(number) + 1)
        _require(u.payload == f"val|{ref.position}|{u.ref['hash']}")
        _require(words and words == b2t25.normalize_words(words))
        _require(type(ref.bins) is int and ref.bins >= b2t25.PATCH_SIZE)
        frames = (ref.bins - b2t25.PATCH_SIZE) // b2t25.PATCH_STRIDE + 1
        shapes[h] = (frames, len(b2t25.SYMBOL_VOCAB))
        truth[h] = dict(unit=h, id=u.id, group=session, payload=u.payload, text=words,
                        neural_s=ref.bins * b2t25.BIN_S)
    return truth, shapes


def _output(row, h):
    # Restrict the SDK reader to the whole-sentence P6-02 guard_row format.
    _require(type(row) is dict and set(row) == {"unit", "action", "offer_k", "nbest", "score_semantics"})
    _require(row["unit"] == h and row["score_semantics"] == "calibrated_prob")
    _require(type(row["offer_k"]) is int and row["offer_k"] == 3)
    nb = row["nbest"]
    _require(type(nb) is list and 1 <= len(nb) <= 3 and (row["action"] != "commit" or len(nb) == 1))
    for j, item in enumerate(nb):
        _require(type(item) is dict and set(item) == ({"text", "score"} if j == 0 else {"text"}))
        _require(type(item["text"]) is str)
        item["text"].encode("utf-8")  # Reject unpaired surrogates even in alternatives.
    score = nb[0]["score"]
    _require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1)
    return sc._row_output(row, "guard replay")


def _outputs(units, shapes, decoder, manifest, pin):
    run, checkpoint = MODELS[decoder]
    _require(manifest.checkpoint_sha256 == checkpoint)
    _require(re.fullmatch("[0-9a-f]{64}", manifest.guard_sha256))
    _require(type(manifest.records) is tuple and len(manifest.records) == len(units) * len(KINDS))
    _require(type(pin) is str and manifest_digest(decoder, manifest) == pin)
    streams = {kind: [] for kind in KINDS}
    for r in manifest.records:
        _require(type(r) is Record and r.run == run and type(r.key) is str and r.kind in streams)
        _require(type(r.shape) is tuple and all(type(n) is int for n in r.shape))
        streams[r.kind].append(r)
    outputs = {}
    for kind, rows in streams.items():
        offsets = v._index(units, ((r.key, r.reference_hash) for r in rows))
        outputs[kind] = {}
        for h, shape in shapes.items():
            r = rows[offsets[h]]
            _require(r.shape == shape)
            outputs[kind][h] = _output(r.row, h)
    return outputs


def migrate(units, references, manifests, *, expected_truth_sha256, expected_manifest_sha256):
    """Return (truth[unit], outputs[decoder][kind][unit]) or fail the whole pair.

    Pins must come from separate verified records. No adoption, new guarantee
    or unseen-text inference follows. Repeated prompts remain separate trials.
    One RepeatedPromptWarning covers both entries after the pair validates.
    Caller warning filters apply. With -W error, this warning becomes an
    exception before return, so the caller receives neither map.
    """
    try:
        units = tuple(units)
        _require(len(units) == 701 and len({u.group for u in units}) == 41)
        split = v._split(units)
        _require(split["digest"] == DRAFT)
        order = "\n".join(e["h"] for e in split["entries"])
        _require(sha256(order.encode("ascii")).hexdigest() == ORDER_SHA256)
        _require(type(references) is tuple and len(references) == len(units))
        _require(all(type(r) is Reference and type(r.key) is str and type(r.text) is str for r in references))
        _require(type(expected_truth_sha256) is str and truth_digest(references) == expected_truth_sha256)
        _require(type(manifests) is type(expected_manifest_sha256) is dict
                 and manifests.keys() == expected_manifest_sha256.keys() == MODELS.keys())
        _require(all(type(x) is Manifest and x.truth_sha256 == expected_truth_sha256 for x in manifests.values()))
        truth, shapes = _truth(units, references)
        outputs = {d: _outputs(units, shapes, d, manifests[d], expected_manifest_sha256[d]) for d in MODELS}
    except (ValueError, TypeError, AttributeError, LookupError, ArithmeticError, RecursionError):
        pass
    else:
        # README.md, Repeated prompts in the proposed split. Use a public source
        # label and no shared warning registry so each pair gets one notice.
        warnings.warn_explicit(
            "T15 v0.3 copy-task draft (M4-12 fixed0 and M4-13 long0). The published split audit "
            "found no shared physical trials with training. Text fingerprints for 81/701 draft trials "
            "matched eligible training labels (70 distinct matching fingerprints). Truncated fingerprints can collide. "
            "The comparison cannot show what historical runs sampled and supports no unseen-text claim.",
            RepeatedPromptWarning, "<T15 validation draft>", 1, module=__name__,
        )
        return truth, outputs
    raise ValueError("incomplete or inconsistent T15 migration evidence") from None
