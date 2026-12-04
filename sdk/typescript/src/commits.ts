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
 * 3. `n_words_committed` and `n_words_top1` both integers: prefix if fewer words were committed.
 * 4. `commit_unit` other than `"sentence"` (and not null): prefix.
 * 5. Else full.
 *
 * A streaming commit event (`schema` = {@link STREAM_EVENT_SCHEMA}) is full
 * only if `complete` is `true`, else prefix.
 *
 * Known difference from Python: a count of +/- infinity makes Python raise
 * (`int(float("inf"))`); here it is not an integer, so the next rule applies.
 */

import { get } from "./json.js";

/** The extent of a commit: the whole sentence or only its first words. */
export type CommitExtent = "full" | "prefix";

/** {@link commitExtent} of a commit that claims the whole sentence. */
export const FULL_COMMIT: CommitExtent = "full";
/** {@link commitExtent} of a commit of only the first words of the sentence. */
export const PREFIX_COMMIT: CommitExtent = "prefix";
/** Schema of a streaming commit event (Python `fidetype.trust.stream_commit`). */
export const STREAM_EVENT_SCHEMA = "fidetype.stream-commit-event/0.1";

/** Python `_as_int`: an integer value (int, or a whole float), not a boolean, not NaN. */
function asInt(x: unknown): number | null {
  return typeof x === "number" && Number.isFinite(x) && Number.isInteger(x) ? x : null;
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
  const k = asInt(get(ev, "n_words_committed"));
  const m = asInt(get(ev, "n_words_top1"));
  if (k !== null && m !== null) return k < m ? PREFIX_COMMIT : FULL_COMMIT;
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
