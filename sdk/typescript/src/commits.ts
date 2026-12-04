/**
 * Full commits and prefix commits: the same rules as the Python reference
 * `fidetype.commits.commit_extent` for event objects (dicts in Python).
 *
 * A trust guard can commit a whole sentence (a full commit) or only the
 * first words of it (a prefix commit). An app must show a prefix commit as
 * a sentence that is not finished (docs/typing-ui.md).
 *
 * Rules for a `trust_decision` event (in this order):
 * 1. Not a final text COMMIT (a preview, an offer, an intent or control decision): null.
 * 2. Key `complete`: `true` = full, `false` = prefix; any other value that is not null = prefix (fail-safe).
 * 3. A count (`n_words_committed`, `n_words_top1`) that is present (not missing, not null) but is not a
 *    valid word count: prefix (fail-safe). A valid word count is an integer >= 0: a whole, finite `number`
 *    (a float literal such as `4.0` or `1e300` too) or a `bigint`. A string such as `"5"`, a fraction, NaN,
 *    +/- infinity, a negative number, a boolean, an array or an object is not valid.
 * 4. `n_words_committed` and `n_words_top1` both valid (`number` or `bigint`, mixed too): prefix if
 *    fewer words were committed. A `bigint` is exact. If either count is a `number` beyond +/- (2^53 - 1) that was not written as a float literal, the
 *    result is prefix (fail-safe): JSON parsing rounds such numbers, so two different counts can
 *    compare as equal. (Float literals such as `1e300` are floats in Python too and compare exactly.)
 * 5. `commit_unit` other than `"sentence"` (and not null): prefix.
 * 6. Else full.
 *
 * A streaming commit event (`schema` = {@link STREAM_EVENT_SCHEMA}) is full
 * only if `complete` is `true`, else prefix.
 *
 * Known difference from Python:
 * - Both counts are integers but one is an integer literal beyond 2^53 - 1
 *   (or any count beyond it, in an event from `JSON.parse`): Python compares
 *   the exact values; here the result is always prefix. JavaScript cannot
 *   hold such a count exactly, and a prefix commit must never read as full.
 *   Real word counts are far below 2^53.
 *
 * Finality: this function treats a missing `is_final` as final (as Python
 * does, for older logs). A consumer acts only on `is_final = true`. Use
 * `HandledDecision.extent` from `DecisionTracker`: it is set only on a final
 * text COMMIT.
 */

import { get, isFloatLiteral } from "./json.js";

/** The extent of a commit: the whole sentence or only its first words. */
export type CommitExtent = "full" | "prefix";

/** {@link commitExtent} of a commit that claims the whole sentence. */
export const FULL_COMMIT: CommitExtent = "full";
/** {@link commitExtent} of a commit of only the first words of the sentence. */
export const PREFIX_COMMIT: CommitExtent = "prefix";
/** Schema of a streaming commit event (Python `fidetype.trust.stream_commit`). */
export const STREAM_EVENT_SCHEMA = "fidetype.stream-commit-event/0.1";

/**
 * Python `_as_count`: a valid word count, an integer >= 0 (a `bigint`, or a whole, finite `number`), else null.
 * Not a boolean, a string, NaN or +/- infinity. `<` compares a `bigint` and a `number` exactly.
 */
function asCount(x: unknown): number | bigint | null {
  if (typeof x === "bigint") return x >= 0n ? x : null;
  return typeof x === "number" && Number.isFinite(x) && Number.isInteger(x) && x >= 0 ? x : null;
}

/**
 * True if `n_words_committed` or `n_words_top1` is set (not null) but is not a valid word count (an integer
 * >= 0). Such a commit is a prefix commit ({@link commitExtent}), and nobody knows how many words the guard
 * committed: a consumer must type or send **no** words of it (withhold), not the whole `shown[0]`. Python:
 * `fidetype.commits.has_invalid_word_count`.
 */
export function hasInvalidWordCount(event: Record<string, unknown>): boolean {
  for (const key of ["n_words_committed", "n_words_top1"]) {
    const raw = get(event, key);
    if (raw !== null && raw !== undefined && asCount(raw) === null) return true;
  }
  return false;
}

/**
 * True if the count holds the same value as in Python: a safe integer, or a number written as a float literal
 * (recorded by `parseJson`; Python reads it as the same float). An event from `JSON.parse` has no such record,
 * so there every count beyond 2^53 - 1 is treated as rounded.
 */
function exactCount(ev: Record<string, unknown>, key: string, v: number | bigint): boolean {
  return typeof v === "bigint" || Number.isSafeInteger(v) || isFloatLiteral(ev, key);
}

/**
 * `"full"`, `"prefix"`, or null if the event is not a final text COMMIT
 * (nor a streaming commit event). Same result as Python
 * `fidetype.commits.commit_extent(event)` for a dict.
 */
export function commitExtent(event: Record<string, unknown>): CommitExtent | null {
  const ev = event;
  if (get(ev, "schema") === STREAM_EVENT_SCHEMA) return get(ev, "complete") === true ? FULL_COMMIT : PREFIX_COMMIT;
  // Python ev.get(k, default): the default only when the key is absent (an explicit null is not the default).
  const type = Object.prototype.hasOwnProperty.call(ev, "type") ? ev.type : "trust_decision";
  if (type !== "trust_decision") return null;
  const profile = Object.prototype.hasOwnProperty.call(ev, "profile") ? ev.profile : "text";
  if (profile !== "text" || get(ev, "action") !== "COMMIT" || get(ev, "is_final") === false) return null;
  const c = get(ev, "complete");
  if (typeof c === "boolean") return c ? FULL_COMMIT : PREFIX_COMMIT;
  if (c !== null && c !== undefined) return PREFIX_COMMIT; // a mark that is not a boolean: do not claim the whole sentence
  // A count that is present but not a valid word count: do not claim the whole sentence (fail-safe).
  if (hasInvalidWordCount(ev)) return PREFIX_COMMIT;
  const k = asCount(get(ev, "n_words_committed"));
  const m = asCount(get(ev, "n_words_top1"));
  if (k !== null && m !== null) {
    // An integer literal beyond 2^53 - 1 was rounded by the JSON parser, so the comparison cannot prove a full
    // commit (fail-safe). A float literal (`1e300`) is a float in Python too: the same value, compared exactly.
    if (!exactCount(ev, "n_words_committed", k) || !exactCount(ev, "n_words_top1", m)) return PREFIX_COMMIT;
    return k < m ? PREFIX_COMMIT : FULL_COMMIT;
  }
  const unit = get(ev, "commit_unit");
  if (unit !== null && unit !== undefined && unit !== "sentence") return PREFIX_COMMIT;
  return FULL_COMMIT;
}

/** True if the event is a prefix commit (see {@link commitExtent}). */
export function isPrefixCommit(event: Record<string, unknown>): boolean {
  return commitExtent(event) === PREFIX_COMMIT;
}

/** True if the event is a full commit (see {@link commitExtent}). */
export function isFullCommit(event: Record<string, unknown>): boolean {
  return commitExtent(event) === FULL_COMMIT;
}
