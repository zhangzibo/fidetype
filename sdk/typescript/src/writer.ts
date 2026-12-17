/**
 * NeuralTextStream JSON Lines writer (spec 6.2), the TypeScript form of
 * the Python `fidetype.StreamWriter`. Each method checks its event and
 * emits one line to the sink. Browser safe: the sink is a function.
 *
 * ```ts
 * const lines: string[] = [];
 * const w = new NtsWriter((line) => lines.push(line), { source: "my-decoder", frame_period: 0.04 });
 * w.frame(0.0, { probs: row });
 * w.segmentEnd();
 * w.end();
 * ```
 */

import { NORM_TOL, SCORE_SEMANTICS, SEGMENT_UNITS, SPEC_VERSION, SQ_UNITS, VOCAB, VOCAB_TYPES } from "./constants.js";
import { itemEvidenceErrors } from "./evidence.js";
import { dumpJson, isIntAt, isObj } from "./json.js";

export interface WriterOptions {
  source: string;
  /** `[]` = a hypothesis-only (or control-only) stream (HDR-12): `blank_id` must be null and frames are refused. */
  vocab?: readonly string[];
  vocab_type?: string;
  blank_id?: number | null;
  frame_period?: number;
  latency?: number;
  meta?: Record<string, unknown>;
  /** Extra header keys (for example `clock_domain`, `decode_declaration`), written before `meta`. Must not hold a key of HEADER_KEYS. */
  extraHeader?: Record<string, unknown>;
}

/** Header keys that the writer sets itself; `extraHeader` must not hold them. */
export const HEADER_KEYS = ["type", "spec_version", "vocab", "vocab_type", "blank_id", "source", "frame_period", "latency", "meta"] as const;
const EMPTY_VOCAB_FRAME = "a stream with an empty vocab must not have frames (HDR-12)";

export interface NbestItem {
  text: string;
  score?: number;
  char_confidences?: number[];
  logp_acoustic?: number;
  logp_lm?: number;
  [key: string]: unknown;
}

const round = (x: number, d: number): number => {
  const f = 10 ** d;
  return Math.round(x * f) / f;
};

function logMass(row: number[]): number {
  let max = -Infinity;
  for (const v of row) max = Math.max(max, v);
  return max + Math.log(row.reduce((sum, v) => sum + Math.exp(v - max), 0));
}

function frameValues(row: number[], total: number): (number | null)[] {
  // Keep the usual six decimals only if both the wire and reader rows pass.
  const normalized = (values: number[]) => Math.abs(logMass(values)) <= NORM_TOL;
  let values = row.map((v) => {
    const rounded = round(v, 6);
    // Scaling by 1e6 can overflow even when the original score is finite.
    return Number.isFinite(rounded) ? rounded : v;
  });
  if (!normalized(values) || !normalized(values.map(Math.fround))) {
    values = row;
    if (!normalized(row.map(Math.fround))) {
      // Move the whole distribution inward by half a rounding unit.
      const shift = Math.sign(total) * 5e-7;
      values = row.map((v) => v - shift);
      if (!normalized(values) || !normalized(values.map(Math.fround))) {
        throw new RangeError("the frame loses normalization in float32");
      }
    }
  }
  return values.map((v, i) => (row[i] === -Infinity ? null : v));
}

function num(x: unknown, name: string): number {
  if (typeof x !== "number" || !Number.isFinite(x)) throw new RangeError(`${name} must be a finite number`);
  return x;
}

// HYP-5. Check the original span objects so isIntAt retains parsed float-literal metadata.
function checkHypothesis(ev: Record<string, unknown>): void {
  if (ev.revision_of !== undefined && ev.revision_of !== null && typeof ev.revision_of !== "string") {
    throw new RangeError("revision_of must be a string or null");
  }
  for (const key of ["t_start", "t_end"]) if (ev[key] !== undefined) num(ev[key], key);
  if (!Array.isArray(ev.nbest)) throw new RangeError("nbest must be a list");
  for (const item of ev.nbest) {
    if (!isObj(item)) throw new RangeError("each n-best item must be an object");
    if (item.spans === undefined) continue;
    if (!Array.isArray(item.spans)) throw new RangeError("spans must be a list");
    for (const span of item.spans) {
      if (!isObj(span)) throw new RangeError("each spans entry must be an object");
      for (const key of ["char_start", "char_end"]) {
        if (span[key] !== undefined && (!isIntAt(span, key) || (span[key] as number) < 0)) {
          throw new RangeError(`spans.${key} must be a nonnegative safe integer`);
        }
      }
      for (const key of ["t_start", "t_end", "score"]) {
        if (span[key] !== undefined) num(span[key], `spans.${key}`);
      }
    }
  }
}

export class NtsWriter {
  readonly vocab: string[];
  readonly V: number;
  nFrames = 0;
  private lastT = -Infinity;
  private writingFrame = false;
  private ids = new Set<string>();
  private ended = false;
  private deliveryDepth = 0;

  constructor(private readonly sink: (line: string) => void, opts: WriterOptions) {
    const vocab = [...(opts.vocab ?? VOCAB)];
    if (!vocab.every((v) => typeof v === "string") || new Set(vocab).size !== vocab.length) {
      throw new RangeError("vocab must be a list of unique strings");
    }
    const vt = opts.vocab_type ?? "char";
    if (!(VOCAB_TYPES as readonly string[]).includes(vt)) throw new RangeError(`vocab_type must be one of ${VOCAB_TYPES.join(", ")}`);
    const blank = opts.blank_id === undefined ? 0 : opts.blank_id;
    if (!vocab.length && blank !== null) throw new RangeError("blank_id must be null when vocab is empty (HDR-6, HDR-12)");
    if (blank !== null && !(Number.isInteger(blank) && blank >= 0 && blank < vocab.length)) throw new RangeError("blank_id is out of range");
    if (!opts.source) throw new RangeError("source must not be empty");
    const extra = opts.extraHeader ?? {};
    const clash = HEADER_KEYS.find((k) => Object.prototype.hasOwnProperty.call(extra, k));
    if (clash !== undefined) throw new RangeError(`extraHeader must not set '${clash}' (the writer sets it)`);
    this.vocab = vocab;
    this.V = vocab.length;
    const head: Record<string, unknown> = { type: "header", spec_version: SPEC_VERSION, vocab, vocab_type: vt, blank_id: blank, source: opts.source };
    if (opts.frame_period !== undefined) {
      head.frame_period = num(opts.frame_period, "frame_period");
      if (!(head.frame_period as number > 0)) throw new RangeError("frame_period must be > 0");
    }
    if (opts.latency !== undefined) {
      head.latency = num(opts.latency, "latency");
      if ((head.latency as number) < 0) throw new RangeError("latency must be >= 0");
    }
    Object.assign(head, extra);
    head.meta = { ...(opts.meta ?? {}) };
    this.write(head);
  }

  private write(ev: Record<string, unknown>): void {
    if (this.ended) throw new Error("the stream has ended");
    const hypothesis = ev.type === "hypothesis";
    let hypothesisId: string | undefined;
    let ending = ev.type === "end";
    const checkWire = hypothesis || "toJSON" in ev;
    if (hypothesis) checkHypothesis(ev);
    const line = dumpJson(ev);
    // Boxed primitives and toJSON can change the shape. Check the exact line sent to the sink.
    if (checkWire) {
      const wire: unknown = JSON.parse(line);
      ending = isObj(wire) && wire.type === "end";
      if (hypothesis && (!isObj(wire) || wire.type !== "hypothesis")) {
        throw new RangeError("expected a serialized hypothesis");
      }
      if (isObj(wire) && wire.type === "hypothesis") {
        checkHypothesis(wire);
        if (typeof wire.id === "string") hypothesisId = wire.id;
      }
    }
    // Serialization can call back into the writer. Reserve only after validation.
    if (this.ended) throw new Error("the stream has ended");
    if (ending && this.deliveryDepth > 0) throw new Error("cannot end the stream during sink delivery");
    if (hypothesisId !== undefined) {
      if (this.ids.has(hypothesisId)) throw new RangeError(`hypothesis id '${hypothesisId}' is already used`);
      this.ids.add(hypothesisId);
    }
    // A synchronous sink may call back into this writer before it returns.
    if (ending) this.ended = true;
    this.deliveryDepth++;
    try {
      this.sink(line);
    } catch (error) {
      if (hypothesisId !== undefined) this.ids.delete(hypothesisId);
      if (ending) this.ended = false;
      throw error;
    } finally {
      this.deliveryDepth--;
    }
  }

  /** Write any other event (an object with a string `type`) as it is. With an empty vocab, a `frame` event is refused (HDR-12). */
  event(ev: Record<string, unknown>): void {
    if (typeof ev.type !== "string") throw new RangeError("an event needs a string type");
    if (ev.type === "frame" && this.V === 0) throw new RangeError(EMPTY_VOCAB_FRAME);
    this.write({ ...ev });
  }

  /**
   * Write one frame at time `t` (seconds). Give exactly one of `logProbs`
   * (natural log, -Infinity allowed), `probs` ([0, 1]) or `logits` (log-softmax
   * is applied). The row must sum to 1 within the spec tolerance; times must
   * increase strictly. With an empty vocab every frame is refused (HDR-12).
   */
  frame(t: number, values: { logProbs?: ArrayLike<number>; probs?: ArrayLike<number>; logits?: ArrayLike<number> }): void {
    if (this.writingFrame) throw new Error("reentrant frame write");
    if (this.V === 0) throw new RangeError(EMPTY_VOCAB_FRAME);
    const given = [values.logProbs, values.probs, values.logits].filter((x) => x !== undefined).length;
    if (given !== 1) throw new RangeError("give exactly one of logProbs, probs or logits");
    let row: number[];
    if (values.logits) {
      const x = Array.from(values.logits);
      const m = Math.max(...x);
      const lse = m + Math.log(x.reduce((s, v) => s + Math.exp(v - m), 0));
      row = x.map((v) => v - lse);
    } else if (values.probs) {
      const p = Array.from(values.probs);
      if (p.some((v) => !(v >= 0) || v > 1 + NORM_TOL)) throw new RangeError("probs must be in [0, 1]");
      row = p.map((v) => Math.log(v));
    } else row = Array.from(values.logProbs as ArrayLike<number>);
    if (row.length !== this.V) throw new RangeError(`a frame needs ${this.V} values, got ${row.length}`);
    if (row.some((v) => Number.isNaN(v) || v === Infinity)) throw new RangeError("log-probabilities must not be NaN or +inf");
    const fin = row.filter((v) => Number.isFinite(v));
    if (!fin.length) throw new RangeError("a frame needs at least one finite log-probability");
    const total = logMass(fin);
    if (Math.abs(total) > NORM_TOL) throw new RangeError(`the frame does not sum to 1 (logsumexp = ${total}); use logits for raw scores`);
    const timestamp = num(round(num(t, "t"), 9), "t");
    if (timestamp <= this.lastT) throw new RangeError("frame times must increase strictly (spec 2)");
    this.writingFrame = true;
    try {
      this.write({ type: "frame", t: timestamp, log_probs: frameValues(row, total) });
      this.lastT = timestamp;
      this.nFrames++;
    } finally {
      this.writingFrame = false;
    }
  }

  /** Write many frames: `times` (T) and T rows. */
  frames(times: ArrayLike<number>, rows: ArrayLike<ArrayLike<number>>): void {
    if (times.length !== rows.length) throw new RangeError("give one time per row");
    for (let k = 0; k < times.length; k++) this.frame(times[k], { logProbs: rows[k] });
  }

  /** Write a text n-best list (spec 3.6). Items are best first. Returns the hypothesis id. */
  hypothesis(nbest: (NbestItem | [string, number] | string)[], opts: {
    isFinal: boolean; id?: string; revisionOf?: string | null; scoreSemantics?: string; tStart?: number; tEnd?: number;
  }): string {
    const sem = opts.scoreSemantics ?? "none";
    if (!(SCORE_SEMANTICS as readonly string[]).includes(sem)) throw new RangeError(`scoreSemantics must be one of ${SCORE_SEMANTICS.join(", ")}`);
    const items = nbest.map((it) => {
      if (typeof it === "string") return { text: it, score: 0.0 };
      if (Array.isArray(it)) return { text: it[0], score: num(it[1], "score") };
      if (typeof it.text !== "string") throw new RangeError("each n-best item needs a string text");
      const d: NbestItem = { ...it, score: num(it.score ?? 0, "score") };
      // Optional properties set to undefined are absent on the JSON wire.
      for (const key of ["char_confidences", "logp_acoustic", "logp_lm"]) {
        if (d[key] === undefined) delete d[key];
      }
      const errors = itemEvidenceErrors(d);
      if (errors.length) throw new RangeError(errors.join("; "));
      return d;
    });
    if (!items.length) throw new RangeError("nbest must not be empty");
    let id = opts.id;
    if (id == null) {
      let next = this.ids.size + 1;
      while (this.ids.has(`h${next}`)) next++;
      id = `h${next}`;
    }
    if (this.ids.has(id)) throw new RangeError(`hypothesis id '${id}' is already used`);
    const ev: Record<string, unknown> = { type: "hypothesis", id, is_final: Boolean(opts.isFinal), score_semantics: sem, nbest: items };
    if (opts.revisionOf !== undefined) ev.revision_of = opts.revisionOf;
    if (opts.tStart !== undefined) ev.t_start = num(opts.tStart, "tStart");
    if (opts.tEnd !== undefined) ev.t_end = num(opts.tEnd, "tEnd");
    this.write(ev);
    return id;
  }

  /** Write a signal-quality event (spec 3.9). `index` values are in [0, 1]. */
  signalQuality(t: number, value: number, unit = "index"): void {
    num(value, "value");
    if (!(SQ_UNITS as readonly string[]).includes(unit)) throw new RangeError(`unit must be one of ${SQ_UNITS.join(", ")}`);
    if (unit === "index" && !(value >= 0 && value <= 1)) throw new RangeError("an index value must be in [0, 1]");
    this.write({ type: "signal_quality", t: num(t, "t"), value, unit });
  }

  /** Mark the end of a segment (`segment_end`, spec 4.3). `unit` absent = `utterance` (SEG-5). */
  segmentEnd(t?: number, unit?: "utterance" | "word" | "trial"): void {
    const ev: Record<string, unknown> = { type: "segment_end" };
    if (t !== undefined) ev.t = num(t, "t");
    if (unit !== undefined) {
      if (!(SEGMENT_UNITS as readonly string[]).includes(unit)) throw new RangeError(`unit must be one of ${SEGMENT_UNITS.join(", ")}`);
      ev.unit = unit;
    }
    this.write(ev);
  }

  /** Write the `end` event. Later writes throw. */
  end(): void {
    if (!this.ended) this.write({ type: "end" });
  }
}

/** Build a complete JSON Lines text (header, frames, events, end) in memory. */
export function toJsonl(opts: WriterOptions, build: (w: NtsWriter) => void, end = true): string {
  const lines: string[] = [];
  const w = new NtsWriter((l) => lines.push(l), opts);
  build(w);
  if (end) w.end();
  return lines.join("\n") + "\n";
}
