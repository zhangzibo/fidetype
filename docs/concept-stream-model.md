# Stream model

The header tells a reader how to interpret every later frame. A frame gives scores over that vocabulary at a particular time. A `segment_end` marks a boundary within the stream. The next segment can use the same header.

**Example.** Suppose the vocabulary is `["<blank>", "a", "b"]` with `blank_id` 0. In a dense frame the second score belongs to `a`, even when `b` has the highest score. Keep the vocabulary order when passing frames to a decoder.

[Diagram: Data flow](../wiki/diagrams/index.html#s7)

## Related rules

[HDR-1](../spec/nts-1.0-rc5.md#31-header-fields) requires the header first in JSON. [FRM-1](../spec/nts-1.0-rc5.md#42-frame) requires one score per vocabulary entry in a dense frame.

## Next steps

[Create and validate a stream](getting-started.md). [All concept guides](concepts.md).
