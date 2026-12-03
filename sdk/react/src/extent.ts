/**
 * Full commit or prefix commit: the same rules as the Python reference
 * (`fidetype.commits.commit_extent`) for a final text `trust_decision` COMMIT.
 *
 * - key `complete`: true = full, false = prefix; any other value = prefix (fail-safe).
 * - else `n_words_committed` < `n_words_top1` = prefix.
 * - else `commit_unit` other than "sentence" = prefix.
 * - else full.
 */
export type CommitExtent = "full" | "prefix";

const asInt = (x: unknown): number | null =>
  typeof x === "number" && Number.isFinite(x) && Number.isInteger(x) ? x : null;

/** The extent of a final text COMMIT event, or null if the event is not one. */
export function commitExtent(ev: Record<string, unknown>): CommitExtent | null {
  if ((ev.type ?? "trust_decision") !== "trust_decision") return null;
  if ((ev.profile ?? "text") !== "text" || ev.action !== "COMMIT" || ev.is_final === false) return null;
  const c = ev.complete;
  if (typeof c === "boolean") return c ? "full" : "prefix";
  if (c !== undefined && c !== null) return "prefix";
  const k = asInt(ev.n_words_committed);
  const m = asInt(ev.n_words_top1);
  if (k !== null && m !== null) return k < m ? "prefix" : "full";
  const unit = ev.commit_unit;
  if (unit !== undefined && unit !== null && unit !== "sentence") return "prefix";
  return "full";
}
