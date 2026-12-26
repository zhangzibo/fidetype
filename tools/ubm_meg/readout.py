"""Private P19-10 scoring after selection and separate test release.

Pass (SDK collated batch, decoder output) pairs with role-local indices.
Only metadata and final logits are needed. For this scoring release the
FeatureRefs pin the final outputs of the independently authenticated model:
per item, concatenate unpadded key_logits then logits, each [K, 27] in
C-order little-endian float32. Supply the publisher's scoring receipt
independently. Never derive it from the candidate batches. Input feature
verification, checkpoint identity and permission to score remain external.
"""

from hashlib import sha256
from io import BytesIO
from math import isfinite

import numpy as np
import torch

from fidetype import lm
from fidetype.decoders.keystroke import KEY_CLASSES, keystroke_stream
from fidetype.decoders.sentence_context import greedy_text
from fidetype.eval.metrics import cer
from fidetype.streams.vocab import VOCAB

from . import release, score
from .study import check

# Preprint adapter sb_meg.py (3e3434d6bc32). Reject changes to SDK defaults.
LM_SHA256 = "f5f39f1c0302f684d7e5c35c52bd761729f93139d03d954ea915082023d0cbb1"


def _settings():
    settings = dict(lm.RETUNED)
    check(settings == dict(search="vector", beam=256, n_best=20, prune_topk=None,
                           prune_logp=-6., space_rules=True, lm_weight=1.25, insertion_bonus=1.))
    return settings


def _mapping(inventory, arm, target):
    train = inventory.fit("train", arm, target=target)
    val = inventory.fit("val", arm, target=target)
    people = sorted({x.person for x in train.items})
    check(target not in people and all(x.person in people for x in val.items))
    if target is not None:
        people.append(target)  # adapt.adapt appends a single row for all recording aliases.
    check(len(people) == 19)
    return {p: i for i, p in enumerate(people)}


def _verified(data, batches, mapping):
    """Bind both heads before decoding. Undefined padded logits never enter the digest or softmax."""
    rows = [None] * len(data.items)
    for batch, out in batches:
        check({"index", "key_mask", "subjects", "participant", "subject_id"} <= batch.keys()
              and {"key_mask", "logits", "key_logits"} <= out.keys())
        ids = batch["index"]
        mask = batch["key_mask"]
        subjects = batch["subjects"]
        check(mask.dtype == out["key_mask"].dtype == torch.bool and mask.ndim == 2
              and mask.equal(out["key_mask"]) and len(ids) == len(mask) > 0)
        check(subjects.dtype == torch.long and subjects.shape == (len(ids),)
              and len(batch["participant"]) == len(batch["subject_id"]) == len(ids))
        heads = (out["key_logits"], out["logits"])
        check(all(x.is_floating_point() and x.shape == (*mask.shape, len(KEY_CLASSES)) for x in heads))
        for j, i in enumerate(ids):
            check(type(i) is int and 0 <= i < len(rows) and rows[i] is None)
            seg = data.segments[i]
            n = len(seg.key_abs)
            check(batch["participant"][j] == seg.participant and batch["subject_id"][j] == seg.subject
                  and subjects[j].item() == mapping[seg.participant])
            check(n <= mask.shape[1] and mask[j, :n].all() and not mask[j, n:].any())
            pair = torch.stack([x[j, :n].detach().float().cpu() for x in heads])
            check(torch.isfinite(pair).all())
            data.features[i].verify(pair.numpy().astype("<f4", copy=False))
            rows[i] = pair.log_softmax(-1)
            check(torch.isfinite(rows[i]).all())
    check(all(row is not None for row in rows))
    return rows


class Readout:
    """Load the pinned Spanish 6-gram once from immutable bytes, without a path or tuning options."""

    def __init__(self, lm_bytes: bytes):
        check(type(lm_bytes) is bytes and sha256(lm_bytes).hexdigest() == LM_SHA256)
        self._lm = lm.CharNgramLM.load(BytesIO(lm_bytes))
        check(self._lm.order == 6 and self._lm.smoothing == "mkn" and tuple(self._lm.vocab) == VOCAB)

    def scores(self, inventory, arm, *, segments, logit_refs, expected, subject_map, batches,
               target=None, k=None) -> tuple[score.Score, ...]:
        """Return four private scores per item, or fail the entire role. Use score.summarize across roles."""
        check(type(inventory) is release.Inventory)
        role = inventory.scoring(arm, target=target, k=k)
        mapping = _mapping(inventory, arm, target)
        check(type(subject_map) is dict and subject_map == mapping
              and all(type(v) is int for v in subject_map.values()))
        check(all(x.trial.split == "test" and (target is None or x.person == target) for x in role.items))
        settings = _settings()
        data = role.open(segments, logit_refs, expected=expected)
        rows = _verified(data, batches, mapping)
        scores = []
        for item, seg, pair in zip(data.items, data.segments, rows, strict=True):
            for head, lp in zip(("key", "sentence"), pair, strict=True):
                # Full-r1 greedy keeps every key, including repeats and spaces.
                greedy = greedy_text(lp, len(lp))
                stream = keystroke_stream(lp.numpy().astype(np.float64), np.arange(len(lp)) * .25, {})
                best = lm.ctc_prefix_beam_search(stream, self._lm, align=False, **settings)
                check(best and isfinite(best[0].score))
                beam = " ".join(best[0].text.split())
                for mode, text in (("greedy", greedy), ("beam", beam)):
                    scores.append(score.Score(item, target, k, arm, head, mode, cer(seg.target_text, text)))
        return tuple(scores)
