"""Adapters: convert the output of third-party decoders into NeuralTextStream.

Each adapter is our own code (Apache-2.0). It reads a public dataset file
and emits streams that follow ``spec/neuraltextstream-v0.1.md``.

- :mod:`fidetype.adapters.b2t25`: Brain-to-Text '25 (Card et al. 2024,
  intracortical attempted speech, participant T15). Phoneme CTC logits.
- :mod:`fidetype.adapters.toronto_semg`: Toronto sEMG typing dataset
  (Achituve et al. 2025, forearm sEMG, 19 participants, CC BY 4.0). Own
  Intan RHD reader, keylog alignment, key-press streams
  (``vocab_type="key"``) and their CTC character form.
- :mod:`fidetype.adapters.willett_handwriting`: Willett et al. 2021
  handwriting BCI (intracortical, CC0). The real-time RNN character
  output of the closed-loop sentences (one frame per emitted character)
  and its CTC form. Reads ``sentences.mat`` with scipy (``[data]``).
- :mod:`fidetype.adapters.kt_semg`: KT-sEMG (Nokia, forearm sEMG during
  natural typing, CC BY 4.0). CSV and key-log readers, UTC-offset
  inference, key-press streams (32 W3C key codes) and a small LDA
  reference decoder.
- :mod:`fidetype.adapters.emg2qwerty`: emg2qwerty (Meta, wrist sEMG
  during touch typing, 108 users, CC BY-NC-SA 4.0, research use only).
  Read-only HDF5 reader (``[emg2qwerty]`` extra, h5py), keylogger and
  prompt parsing, one key-press stream per text prompt (the KT-sEMG
  32-key vocabulary) and a session-calibrated LDA baseline.
- :mod:`fidetype.adapters.lsl`: Lab Streaming Layer, live. LSL inlets ->
  NTS events -> the streaming trust layer; NTS files -> LSL outlets.
  Needs the optional ``pylsl`` (extra ``[lsl]``) only for the network.
- :mod:`fidetype.adapters.ctc_logits`: generic. The ``(T, V)`` CTC
  scores of any decoder (logits, probabilities or log-probabilities;
  batches with lengths; JSON / ``vocab.json`` / ``tokens.txt``
  vocabularies) -> a validated frame stream. CLI for ``.npy`` / ``.npz``.
- :mod:`fidetype.adapters.text_nbest`: generic. The text output of any
  decoder (CSV ``id,text`` or JSON Lines n-best lists) -> a
  hypothesis-only stream (``vocab = []``, spec HDR-12, 4.7).
"""

from collections.abc import Mapping, Sequence
from itertools import groupby
from typing import Any


def check_replay_times(events: Sequence[Mapping[str, Any]]) -> None:
    """Check each recording's frame clock in file order before replay opens a transport."""
    from fidetype.trust.integrity import check_events

    for is_header, section in groupby(events, key=lambda event: event.get("type") == "header"):
        if not is_header:
            report = check_events(list(section))
            if not report.ok:
                raise ValueError(report.reason())
