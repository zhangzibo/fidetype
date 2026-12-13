/** Optional private feedback for complete segments actually inserted by the host. */
import { commitExtent, hasInvalidWordCount, STREAM_EVENT_SCHEMA } from "./commits.js";
import { TIMING_KEYS } from "./constants.js";
import { has, isIntAt, isObj, parseJson } from "./json.js";
import { tdFormatErrors } from "./profiles/fep0001.js";

export class CorrectionError extends Error {}
export interface CorrectionScope {
  readonly session: string;
  readonly destination: string;
  readonly purpose: string;
  readonly retentionSeconds: number;
}
export type CorrectionGrant = Readonly<CorrectionScope>;

const type = "fidetype.text_correction";
const encoder = new TextEncoder();
// The intrinsic getter reads the typed array's internal brand, including across realms.
const typedArrayName = Object.getOwnPropertyDescriptor(
  Object.getPrototypeOf(Uint8Array.prototype), Symbol.toStringTag,
)!.get!;
const words = /[^\p{White_Space}\u001c-\u001f]+/gu;

function fields(target: unknown, replacement: unknown): [string, string] {
  if (typeof target !== "string" || target.length !== 32 || /[^0-9a-f]/.test(target)) {
    throw new CorrectionError("invalid_target");
  }
  // In Unicode mode this range matches only unpaired surrogate code units.
  if (typeof replacement !== "string" || !replacement.length || replacement.length > 4096
      || /[\uD800-\uDFFF]/u.test(replacement) || encoder.encode(replacement).length > 4096) {
    throw new CorrectionError("invalid_replacement");
  }
  return [target, replacement];
}

export function encodeCorrection(target: string, replacement: string): Uint8Array {
  fields(target, replacement);
  return encoder.encode(JSON.stringify({ type, target_id: target, replacement }) + "\n");
}

export function decodeCorrection(line: Uint8Array): [string, string] {
  let obj: unknown;
  try {
    if (!ArrayBuffer.isView(line) || typedArrayName.call(line) !== "Uint8Array") throw new Error();
    // Preserve a leading BOM so the strict JSON parser rejects it.
    let body = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(line);
    if (body.endsWith("\r\n")) body = body.slice(0, -2);
    else if (body.endsWith("\n")) body = body.slice(0, -1);
    if (/[\r\n]/.test(body)) throw new Error();
    obj = parseJson(body, { rejectDuplicateKeys: true });
  } catch {
    throw new CorrectionError("invalid_record");
  }
  if (!isObj(obj) || Object.keys(obj).length !== 3 || obj.type !== type
      || !has(obj, "type") || !has(obj, "target_id") || !has(obj, "replacement")) {
    throw new CorrectionError("invalid_record");
  }
  return fields(obj.target_id, obj.replacement);
}

function bindable(e: Record<string, unknown>, session: string, text: string): boolean {
  if (e.type !== "trust_decision" || (has(e, "session") && e.session !== session)
      || e.is_final !== true || e.schema === STREAM_EVENT_SCHEMA || commitExtent(e) !== "full"
      || hasInvalidWordCount(e) || (has(e, "complete") && typeof e.complete !== "boolean")
      || tdFormatErrors(e).length || !Array.isArray(e.shown) || e.shown[0] !== text
      || typeof text !== "string") return false;
  // Array.every in the wire validator skips holes in application-owned arrays.
  for (let i = 0; i < e.shown.length; i++) {
    if (!Object.prototype.hasOwnProperty.call(e.shown, i) || typeof e.shown[i] !== "string") return false;
  }
  const count = text.match(words)?.length ?? 0;
  if (!count || ["n_words_top1", "n_words_committed"].some(k =>
    e[k] != null && e[k] !== count && e[k] !== BigInt(count))) return false;
  for (const key of ["set_size", "seq", "utterance", "ws_seq", "lsl_clamped", "lsl_dropped_before"]) {
    if (has(e, key) && (!isIntAt(e, key) || (e[key] as number) < (key === "ws_seq" ? 1 : 0))) return false;
  }
  if (["lsl", "ws"].some(k => has(e, k) && !isObj(e[k]))) return false;
  if (["lsl_t", "t_source", "ws_t_sent", "ws_t_recv"].some(k => has(e, k) && !Number.isFinite(e[k]))) return false;
  let previous = -Infinity;
  for (const key of TIMING_KEYS) {
    if (!has(e, key)) continue;
    const value = e[key];
    if (typeof value !== "number" || !Number.isFinite(value) || value < previous) return false;
    previous = value;
  }
  return true;
}

interface Segment { text: string; presented: boolean; replacement?: string }

export class LocalCorrections {
  #grant: CorrectionGrant | null = null;
  #deadline = 0;
  #wallDeadline = 0;
  #timer?: ReturnType<typeof setTimeout>;
  #occurrences = new Map<string, string>();
  #segments = new Map<string, Segment>();

  #clear(): void {
    clearTimeout(this.#timer);
    this.#grant = null;
    this.#occurrences.clear();
    this.#segments.clear();
  }

  #remaining(): number {
    return Math.min(this.#deadline - performance.now(), this.#wallDeadline - Date.now());
  }

  #authorize(grant: CorrectionGrant): void {
    if (this.#grant && this.#remaining() <= 0) this.#clear();
    if (!this.#grant || this.#grant !== grant) throw new CorrectionError("inactive_grant");
  }

  enable(scope: CorrectionScope & { consent: boolean }): CorrectionGrant {
    this.#clear();
    if (!scope || scope.consent !== true) throw new CorrectionError("invalid_grant");
    const { session, destination, purpose, retentionSeconds } = scope;
    if (![session, destination, purpose].every(s => typeof s === "string" && s.trim())
        || typeof retentionSeconds !== "number" || !Number.isFinite(retentionSeconds * 1000) || retentionSeconds <= 0) {
      throw new CorrectionError("invalid_grant");
    }
    const ms = retentionSeconds * 1000;
    const grant = Object.freeze({ session, destination, purpose, retentionSeconds });
    // Reading application-owned scope fields may have opened another grant.
    if (this.#grant) this.#clear();
    this.#grant = grant;
    this.#deadline = performance.now() + ms;
    this.#wallDeadline = Date.now() + ms;
    const expire = () => {
      if (this.#grant !== grant) return;
      const remaining = this.#remaining();
      if (remaining <= 0) this.#clear();
      else {
        this.#timer = setTimeout(expire, Math.min(0x7fffffff, Math.ceil(remaining)));
        // A pending expiry need not keep a Node application alive.
        (this.#timer as unknown as { unref?: () => void }).unref?.();
      }
    };
    expire();
    return grant;
  }

  revoke(grant: CorrectionGrant): void {
    if (this.#grant === grant) this.#clear();
  }

  protected randomTargetBytes(): Uint8Array {
    return globalThis.crypto.getRandomValues(new Uint8Array(16));
  }

  delivered(grant: CorrectionGrant, occurrence: string, decision: unknown, text: string): string | null {
    this.#authorize(grant);
    if (typeof occurrence !== "string" || !occurrence) throw new CorrectionError("invalid_occurrence");
    try {
      if (!isObj(decision) || !bindable(decision, grant.session, text)) return null;
    } catch { return null; }
    this.#authorize(grant);
    let target: string | undefined;
    for (;;) {
      this.#authorize(grant);
      const existing = this.#occurrences.get(occurrence);
      if (existing !== undefined) {
        if (this.#segments.get(existing)!.text !== text) throw new CorrectionError("occurrence_conflict");
        return existing;
      }
      if (target !== undefined && !this.#segments.has(target)) break;
      try {
        target = Array.from(this.randomTargetBytes(), b => b.toString(16).padStart(2, "0")).join("");
      } catch { throw new CorrectionError("random_unavailable"); }
    }
    this.#occurrences.set(occurrence, target);
    this.#segments.set(target, { text, presented: false });
    return target;
  }

  #segment(grant: CorrectionGrant, target: string): Segment {
    this.#authorize(grant);
    const segment = this.#segments.get(target);
    if (!segment) throw new CorrectionError("unknown_target");
    return segment;
  }

  present(grant: CorrectionGrant, target: string): string {
    const segment = this.#segment(grant, target);
    segment.presented = true;
    return segment.text;
  }

  submit(grant: CorrectionGrant, target: string, replacement: string, confirmed: boolean): boolean {
    this.#authorize(grant);
    if (confirmed !== true || !this.#segments.get(target)?.presented) throw new CorrectionError("submission_not_confirmed");
    return this.receive(grant, encodeCorrection(target, replacement));
  }

  receive(grant: CorrectionGrant, line: Uint8Array): boolean {
    this.#authorize(grant);
    const [target, replacement] = decodeCorrection(line);
    const segment = this.#segment(grant, target);
    if (segment.replacement === replacement) return false;
    if (segment.replacement !== undefined) throw new CorrectionError("replacement_conflict");
    segment.replacement = replacement;
    return true;
  }

  read(grant: CorrectionGrant, target: string): Uint8Array | null {
    const { replacement } = this.#segment(grant, target);
    if (replacement === undefined) return null;
    const line = encodeCorrection(target, replacement);
    this.#authorize(grant);
    return line;
  }
}
