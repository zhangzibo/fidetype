"""Check the public card for every packaged manifest without loading model weights."""

import re

import pytest

from fidetype.pretrained.manifest import all_manifests


@pytest.mark.parametrize("manifest", all_manifests(), ids=lambda m: m.name)
def test_card_public_wording(manifest):
    card = manifest.card()
    assert card.startswith(f"{manifest.name} v{manifest.version}: ")

    # Lowercase model names are public lookup keys. Exact guard identities belong on their own labelled lines.
    prose = re.sub(r"^(  guard id(?: \(readout [^()]+\))?: )tcfg-[0-9a-f]+\+ogate-[0-9a-f]+",
                  r"\1", card, flags=re.MULTILINE)
    assert not re.search(r"\b(?:[PM]\d+-\d+[a-z]?|[DGR]-?\d+[a-z]?|R-all-s\d+)\b", prose)
    assert not re.search(r"\b(?:gaps? \d+|user decisions?|tcfg-[0-9a-f]{6,})\b", prose, re.IGNORECASE)
    for metric in manifest.metrics:
        assert f" = {metric['value']} ({metric['split']})" in card
