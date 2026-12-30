"""P19-10 generated CPU inference after selection and separate test release.

Pass fit.Inputs for the test role only. Raw pins cover unaugmented float32
[K,306,50] windows. UBM pins cover float16 [K,3072] pooled keys, including
for the respective timing controls. Use a second, independent receipt for
Readout's two unpadded logit arrays. Neither receipt is issued here.

The caller authenticates the selected U1 (result.model, result.subject_map)
or U2 adapt() pair for this study, arm, target and k, and keeps it fixed.
A model alone cannot prove its provenance or that selection is complete.
No loaders, activation, fitting, checkpoint access or publication.
"""

import torch

from . import decoder, fit, readout, release
from .study import check


class _TestSentences(decoder.U2SourceSentences):
    """Share the verified window and pooled accessors, never the source role."""

    def __init__(self, role, mapping, arm, inputs):
        decoder._check_inputs(arm, inputs.signal, inputs.pooled)
        data = role.open(inputs.segments, inputs.features, expected=inputs.expected)
        self._refs = data.features
        # Mapping order is the SDK train order plus the held-out row for U2.
        decoder._Sentences.__init__(self, data.items, mapping, "test", data.segments,
                                    arm, inputs.signal, inputs.pooled)
        check(self.subject_map == mapping and self.augment is None)


def _batches(dataset, model, size):
    # Same contiguous role-local batches as SDK infer_sentence.decode_split.
    for start in range(0, len(dataset), size):
        indices = range(start, min(start + size, len(dataset)))
        batch, out = decoder.batch_forward(dataset, indices, model)
        yield {key: batch[key] for key in ("index", "subjects", "participant", "subject_id", "key_mask")}, out


def scores(inventory, arm, *, model, subject_map, inputs: fit.Inputs, reader: readout.Readout,
           logit_refs, expected_logits: release.Receipt, target=None, k=None):
    """Return four private Score rows per item. U1 omits target and k. U2 requires both."""
    check(type(inventory) is release.Inventory and type(inputs) is fit.Inputs)
    check(type(reader) is readout.Readout and type(expected_logits) is release.Receipt)
    check(type(inputs.expected) is release.Receipt and inputs.expected.manifest != expected_logits.manifest)
    check(type(model) is decoder.SentenceContextDecoder and not any(m.training for m in model.modules()))
    check(torch.get_default_device().type == "cpu" and torch.get_default_dtype() == torch.float32)
    check(all(p.device.type == "cpu" and p.dtype == torch.float32 and torch.isfinite(p).all()
              for p in model.parameters()))
    role = inventory.scoring(arm, target=target, k=k)
    mapping = readout._mapping(inventory, arm, target)
    check(type(subject_map) is dict and subject_map == mapping and all(type(i) is int for i in subject_map.values()))
    size = fit._recipe()["data"]["batch_size"]
    dataset = _TestSentences(role, mapping, arm, inputs)
    check(model.cfg == dataset.model_config)
    # Readout opens the independent logit manifest before consuming this lazy
    # iterator. Its verifier checks both heads for every item before decoding.
    with torch.inference_mode(), torch.autocast("cpu", enabled=False):
        return reader.scores(inventory, arm, target=target, k=k, subject_map=subject_map,
                             segments=dataset.segments, logit_refs=logit_refs, expected=expected_logits,
                             batches=_batches(dataset, model, size))
