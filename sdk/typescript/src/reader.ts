/**
 * NeuralTextStream JSON Lines readers: from a complete text, or
 * incrementally from a byte or text stream (a `fetch` body, a WebSocket
 * message queue, a Node file stream). Browser safe.
 */

import { isBlank, isObj, parseJson } from "./json.js";
import { byteParts, fileLines } from "./raw.js";
import { PushResult, StreamEventError, StreamValidator } from "./validate.js";

export type ByteOrText = Uint8Array | string;
export type ChunkSource = AsyncIterable<ByteOrText> | Iterable<ByteOrText> | ReadableStream<ByteOrText>;

/** Parse a complete JSON Lines text into events (each must be an object with a string `type`). */
export function parseNtsText(text: string | Uint8Array): Record<string, unknown>[] {
  const out: Record<string, unknown>[] = [];
  let n = 0;
  for (const line of fileLines(text)) {
    n++;
    if (typeof line !== "string") throw line;
    if (isBlank(line)) continue;
    let ev: unknown;
    try {
      ev = parseJson(line);
    } catch (e) {
      throw new StreamEventError(`line ${n}: not JSON: ${(e as Error).message}`);
    }
    if (!isObj(ev) || typeof ev.type !== "string") throw new StreamEventError(`line ${n}: not an object with a string type`);
    out.push(ev);
    if (ev.type === "end") break;
  }
  return out;
}

async function* chunksOf(src: ChunkSource): AsyncGenerator<ByteOrText> {
  const rs = src as ReadableStream<ByteOrText>;
  if (typeof (src as AsyncIterable<ByteOrText>)[Symbol.asyncIterator] !== "function" && typeof rs.getReader === "function") {
    const reader = rs.getReader();
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) return;
        yield value;
      }
    } finally {
      reader.releaseLock();
    }
  }
  yield* src as AsyncIterable<ByteOrText>;
}

/** Split a byte or text stream into lines (`\n`, `\r\n` or `\r`). UTF-8 is decoded strictly across chunk borders. */
export async function* readLines(src: ChunkSource): AsyncGenerator<string> {
  const dec = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  let buf = "";
  let afterCR = false;
  for await (const chunk of chunksOf(src)) {
    // A nonempty text chunk cannot complete a pending UTF-8 byte sequence.
    if (typeof chunk === "string" && chunk.length) dec.decode();
    for (const part of typeof chunk === "string" ? [chunk] : byteParts(chunk)) {
      let text = typeof part === "string" ? part : dec.decode(part, { stream: true });
      if (!text) continue;
      if (afterCR && text.startsWith("\n")) text = text.slice(1);
      afterCR = text.endsWith("\r");
      const lines = text.split(/\r\n|\n|\r/);
      lines[0] = buf + lines[0];
      buf = lines.pop()!;
      yield* lines;
    }
  }
  buf += dec.decode();
  if (buf) yield buf;
}

/** Read events from a stream, one per non-blank line. */
export async function* readNtsEvents(src: ChunkSource): AsyncGenerator<Record<string, unknown>> {
  let n = 0;
  for await (const line of readLines(src)) {
    n++;
    if (isBlank(line)) continue;
    let ev: unknown;
    try {
      ev = parseJson(line);
    } catch (e) {
      throw new StreamEventError(`line ${n}: not JSON: ${(e as Error).message}`);
    }
    if (!isObj(ev) || typeof ev.type !== "string") throw new StreamEventError(`line ${n}: not an object with a string type`);
    const end = ev.type === "end";
    yield ev;
    if (end) return;
  }
}

/**
 * Read and validate events from a live stream (header first, increasing
 * frame times, normalised rows, valid hypotheses). Throws
 * {@link StreamEventError} at the first bad event.
 */
export async function* validateNtsStream(src: ChunkSource): AsyncGenerator<{ event: Record<string, unknown>; result: PushResult }> {
  const v = new StreamValidator();
  for await (const event of readNtsEvents(src)) yield { event, result: v.push(event) };
}
