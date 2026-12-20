# Replay attempted speech word by word

See how a guard handles recorded attempts from one participant in
Brain-to-Text ’24 (Willett et al., 2023, CC0 1.0). The page shows
decoder output. It cannot establish what the person intended to say.

## Run offline

Use a checkout with Fidetype, NumPy and SciPy installed. The
[packaged decoder](pretrained-decoders.md) and its word readout must
already be available locally. The command checks the packaged assets,
uses the CPU and downloads nothing.

From the repository root, run

```sh
python -I -B tools/benchmark/replay_words.py
```

The data folder defaults to `~/bci-data`. Set `FIDETYPE_BCI_DATA` or
pass `--data-root PATH` to choose another local folder. It must contain
the extracted test sessions under `raw/b2t24/extracted/competitionData/test`
and the verified `t12-v2` assets under `pretrained`.

Wait for decoding to finish. Open the private loopback link printed in
the terminal and press **Play**. Keep the tab visible. **Pause** holds
your place, **Restart** clears the cards and **Speed** changes the pace.
The default is 1×. The page pauses when hidden.

The default run takes three consecutive attempts from the start of the
earliest held-out test session in the replay. Use `--limit 1` through
`--limit 8` to change the count. To check the recordings, decoder, guard
and page generation without starting a server, add `--check`. It reports
only the action totals for each input.

## Read the cards

The player waits for each attempt's recorded duration, calculated from
the number of input bins and the bin duration in the decoder manifest.
It then shows the entire decision. It omits gaps between attempts and
computing time. It has no individual word timestamps.

Every displayed word **inherits the whole utterance's guard decision**.
The symbols and colors follow the [typing page](typing-ui.md).

| State | What appears |
| --- | --- |
| ✓ COMMIT | The guard released a complete utterance. A commit can be wrong. |
| ? OFFER | A suggestion. Expand alternatives to inspect their words. No choice is accepted automatically. |
| ∅ ABSTAIN | A status card without words, guesses or alternatives. |

Nothing is typed into another application. A short run may show only one
state. The player never adds examples to fill in missing states.

## Compare with zero input

For each attempt the same decoder and guard also run with every normalized
input value replaced by zero. Session, shape and duration stay fixed.
For each displayed word, the page compares its exact spelling and position
with every committed or offered alternative from the zero run.

- **Zero match** means at least one alternative had that word there.
- **Zero differs** means none did, including when all alternatives were shorter.
- **Zero withheld** means the zero run abstained. There is no comparison.

This is a binary contrast where both outputs are available. A shifted
sentence can change many positions. The comparison gives no probability,
causal signal share, accuracy score or estimate of real idle behavior.
See the [decoder and guard limitations](pretrained-results.md#t12-v2).

## Keep the replay private

The server listens on `127.0.0.1` with a random private link. Anyone on
the computer with that link can read the prepared output until you stop
the server. The page removes the link token from the address bar. To
reopen it, use the terminal link again.

The page is served from memory with caching disabled. It contains the
prepared display words, including upcoming decisions. It receives no raw
signals, reference text, zero-input text or session identifiers. Avoid
sharing the link, saving the page or recording the screen. Close the tab
and press **Ctrl+C** in the terminal when done.
