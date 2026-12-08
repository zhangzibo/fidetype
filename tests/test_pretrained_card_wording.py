"""Check the public card for every packaged manifest without loading model weights."""

import json
import re
from pathlib import Path

import pytest

from fidetype.pretrained.manifest import all_manifests, load_manifest


def string_fields(value, path=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from string_fields(child, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from string_fields(child, (*path, index))
    elif isinstance(value, str):
        yield path, value


@pytest.mark.parametrize("manifest", all_manifests(), ids=lambda m: m.name)
def test_packaged_manifest_prose_has_no_internal_codes(manifest):
    # Check raw text, including nested notes and release history. Only exempt
    # the reference token itself: prose alongside a file path is still checked.
    model_names = {m.name for m in all_manifests()}
    technical_refs = re.compile(r"\b(?:experiments|derived|docs|guards)/[\w./#-]+"
                                r"|\bfidetype-p\d+-\d+-\d{4}-\d{2}-\d{2}\b")
    internal = re.compile(r"\b(?:[PM]\d+-\d+[a-z]?|[DGR]-?\d+[a-z]?|R-all-s\d+"
                          r"|gaps? \d+|user decisions?|tcfg-[a-f0-9]{6,})\b", re.I)
    for path, value in string_fields(manifest.raw):
        if manifest.name == "willett-hw" and path[:2] == ("readouts", "lm"):
            # These are keys in the published selection/config files. An EEG
            # electrode called C5 in another model would be legitimate prose.
            if path in {("readouts", "lm", "gate_source_candidate"), ("readouts", "lm", "settings_source_key")}:
                continue
            assert not re.search(r"\b(?:C5|decoder F)\b", value, re.I), (path, value)
        if path[-1] in {"config_id", "source_config_id", "previous_config_id"} and re.fullmatch(r"tcfg-[0-9a-f]{16}", value):
            continue
        if path == ("output", "vocab_id") and value == "fidetype-p11-01-keys-v1":
            continue
        text = technical_refs.sub("", value)
        for name in model_names:
            text = text.replace(name, "")
        if path == ("training", "run"):
            text = text.replace("m4-13-long0", "")  # Historical run directory.
        assert not internal.search(text), (manifest.name, path, value)


def test_willett_lm_provenance_keys_resolve_to_the_selected_settings():
    lm = load_manifest("willett-hw").raw["readouts"]["lm"]
    experiments = Path(__file__).resolve().parents[1] / "experiments"
    config = json.loads((experiments / "2026-11-20-p15-25-e1-same-lm/config.json").read_bytes())
    selection = json.loads((experiments / "2026-11-20-p14-49-willett-gate-blocked-lm/results/results.json").read_bytes())
    assert lm["gate_source_candidate"] == selection["select"]["chosen"]
    assert lm["settings_source_key"] == config["primary_decoder"]
    chosen = config["decoders"][lm["settings_source_key"]]
    settings = lm["settings"]
    assert (settings["lm_weight"], settings["bonus"], settings["beam"]) == (chosen["w"], chosen["beta"], chosen["B"])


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
