/**
 * Conformance profile `fep-0001`: streaming trust events (port of
 * `fidetype.conformance.profiles.fep0001`).
 *
 * Input streams (line 1 = header) may carry `segment_end`, evidence fields
 * on hypothesis items and a `decode_declaration`; they must also pass the
 * v0.1 core level. Decision logs hold only `trust_decision` lines.
 */

import { blocks, runChecks } from "../checks.js";
import { DECLARATION_KEY, SCORE_SEMANTICS, SEGMENT_UNITS, TRUST_ACTIONS, enumOk, isNewerMinor, isSupportedSpecVersion } from "../constants.js";
import { itemEvidenceErrors } from "../evidence.js";
import { get, has, isFinNum, isObj } from "../json.js";
import { readJsonlRaw } from "../raw.js";
import { CheckMeta, Ev, TargetReport, isInt, makeRes, readEvents, rejectOnFailure, repr, streamKind } from "./common.js";

export const FEP = "FEP-0001";
export const SUFFIXES = [".jsonl", ".ndjson"];
/** Python `not s.strip()`: empty or white space only (same set as `str.isspace`). */
const pyBlank = (s: string): boolean => /^[\t\n\v\f\r \x1c-\x1f\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]*$/.test(s);

export const CHECKS: CheckMeta[] = [
  ["FEP1-PARSE", "MUST", "6.2 (v0.1)", "Every line is a JSON object with a string type (no NaN tokens)"],
  ["FEP1-KIND", "MUST", "3 r4 / 6.2.1", "The file is an input stream (header first) or a decision log (only trust_decision)"],
  ["FEP1-V01-CORE", "MUST", "Compatibility", "An input stream passes the v0.1 core level"],
  ["FEP1-SEGMENT", "MUST", "1 table, r5", "segment_end: t a finite number not before the last frame; unit in the enum; reason a string"],
  ["FEP1-EVIDENCE", "MUST", "2 table, r1, r4", "char_confidences: one number in [0, 1] per code point; logp_* finite and <= 0"],
  ["FEP1-SCORE", "MUST", "2 r3", "Every n-best item has a finite numeric score"],
  ["FEP1-DECL", "MUST", "4 table", "decode_declaration (header or hypothesis) has the defined form"],
  ["FEP1-TD-INPUT", "MUST", "3 r4", "No trust_decision event in an input stream"],
  ["FEP1-TD-FORMAT", "MUST", "3 table, r2, r8, r9 (1.x)", "trust_decision fields have the defined types and ranges; no empty final COMMIT text in a 1.x decision"],
  ["FEP1-TD-FINAL", "MUST", "3 r5-r7", "Per session: seq increases; at most one final decision per utterance; none after it"],
  ["FEP1-TD-SHOWN", "SHOULD NOT", "3 (1.x, NTS 1.0 RC2 TD-12)", "No blank candidate text in shown of a 1.x OFFER, ASK or OFFER_WORDS (advisory: a warning)"],
];
const META = Object.fromEntries(CHECKS.map((c) => [c[0], c]));
/** Checks whose failure is a warning only (they never reject a file). */
export const ADVISORY_CHECKS = ["FEP1-TD-SHOWN"];
const coreRes = makeRes(META, FEP);
const res: typeof coreRes = (cid, errs, msgOk = "", skipped = null) => {
  const r = coreRes(cid, errs, msgOk, skipped);
  return ADVISORY_CHECKS.includes(cid) ? { ...r, level: "advisory" } : r;
};
/** Actions whose `shown` lists candidates for the user (NTS 1.0 RC2, TD-12). */
export const OFFER_ACTIONS = ["OFFER", "ASK", "OFFER_WORDS"];

/** The format errors of a `decode_declaration` (FEP-0001 section 4). Empty: valid. */
export function validateDeclaration(decl: unknown): string[] {
  if (!isObj(decl)) return [`${DECLARATION_KEY} must be a JSON object`];
  const errs: string[] = [];
  const dec = get(decl, "decoder");
  if (typeof dec !== "string" || !dec) errs.push(`${DECLARATION_KEY}.decoder must be a non-empty string`);
  for (const k of ["decoder_version", "config_id"]) {
    if (has(decl, k) && (typeof decl[k] !== "string" || !decl[k])) errs.push(`${DECLARATION_KEY}.${k} must be a non-empty string`);
  }
  if (has(decl, "frame_temperature")) {
    const t = decl.frame_temperature;
    if (!isFinNum(t) || t <= 0) errs.push(`${DECLARATION_KEY}.frame_temperature must be a finite number > 0`);
  }
  if (has(decl, "params") && !isObj(decl.params)) errs.push(`${DECLARATION_KEY}.params must be a JSON object`);
  return errs;
}

export function segmentErrors(events: Ev[]): string[] {
  const errs: string[] = [];
  let lastFrameT = -Infinity;
  let newer = false;
  for (const e of events) {
    if (e.type === "header") {
      lastFrameT = -Infinity;
      newer = isNewerMinor(get(e, "spec_version"));
    }
    else if (e.type === "frame" && isFinNum(get(e, "t"))) lastFrameT = e.t as number;
    else if (e.type === "segment_end") {
      const n = e._line;
      if (has(e, "t")) {
        if (!isFinNum(e.t)) errs.push(`line ${n}: segment_end t must be a finite number`);
        else if (e.t < lastFrameT) errs.push(`line ${n}: segment_end t ${e.t} is before the last frame t ${lastFrameT} (rule 5)`);
      }
      if (has(e, "unit") && !enumOk(e.unit, SEGMENT_UNITS, newer)) {
        errs.push(`line ${n}: segment_end unit ${repr(e.unit)} is not one of ${repr(SEGMENT_UNITS)}`);
      }
      if (has(e, "reason") && typeof e.reason !== "string") errs.push(`line ${n}: segment_end reason must be a string (SEG-6)`);
      lastFrameT = -Infinity; // SEG-4 compares only against frames of this segment.
    }
  }
  return errs;
}

function* items(events: Ev[]): Generator<[number, number, Record<string, unknown>]> {
  for (const e of events) {
    if (e.type === "hypothesis" && Array.isArray(get(e, "nbest"))) {
      const nb = e.nbest as unknown[];
      for (let k = 0; k < nb.length; k++) if (isObj(nb[k])) yield [e._line, k, nb[k] as Record<string, unknown>];
    }
  }
}

export function evidenceErrors(events: Ev[]): string[] {
  const errs: string[] = [];
  for (const [n, k, it] of items(events)) {
    const where = `line ${n} nbest[${k}]`;
    errs.push(...itemEvidenceErrors(it).map(message => `${where}: ${message}`));
  }
  return errs;
}

export function scoreErrors(events: Ev[]): string[] {
  return [...items(events)].filter(([, , it]) => !isFinNum(get(it, "score")))
    .map(([n, k]) => `line ${n} nbest[${k}]: score must be a finite number (rule 3)`);
}

export function declarationErrors(events: Ev[]): string[] {
  const errs: string[] = [];
  for (const e of events) {
    if ((e.type === "header" || e.type === "hypothesis") && has(e, DECLARATION_KEY)) {
      errs.push(...validateDeclaration(e[DECLARATION_KEY]).map((x) => `line ${e._line}: ${x}`));
    }
  }
  return errs;
}

export function tdInputErrors(events: Ev[]): string[] {
  return events.filter((e) => e.type === "trust_decision").map((e) => `line ${e._line}: trust_decision in an input stream`);
}

/** The format errors of one `trust_decision` event (FEP-0001 section 3 table, rules 2 and 8). */
export function tdFormatErrors(e: Record<string, unknown>): string[] {
  const n = has(e, "_line") ? e._line : "?";
  const errs: string[] = [];
  const newer = isNewerMinor(get(e, "spec_version")); // VER-8: unknown enum values of a newer minor version are allowed
  if (has(e, "profile") && typeof e.profile !== "string") errs.push("profile must be a string");
  if (typeof get(e, "is_final") !== "boolean") errs.push("is_final must be a boolean");
  const action = get(e, "action");
  if (!enumOk(action, TRUST_ACTIONS, newer)) errs.push(`action ${repr(action)} is not one of ${repr(TRUST_ACTIONS)}`);
  if (!has(e, "p_top1")) errs.push("p_top1 is required (number or null)");
  else if (e.p_top1 !== null && !(isFinNum(e.p_top1) && e.p_top1 >= 0 && e.p_top1 <= 1)) {
    errs.push(`p_top1 ${repr(e.p_top1)} must be a number in [0, 1] or null`);
  }
  const sem = get(e, "score_semantics");
  if (sem === null) errs.push("score_semantics is required");
  else if (!enumOk(sem, SCORE_SEMANTICS, newer)) errs.push(`score_semantics ${repr(sem)} is not one of ${repr(SCORE_SEMANTICS)}`);
  if (has(e, "shown")) {
    const sh = e.shown;
    if (!Array.isArray(sh) || !sh.every((x) => typeof x === "string")) errs.push("shown must be a list of strings");
    else if (action === "COMMIT" && !sh.length) errs.push("a COMMIT with shown needs at least one text (rule 8)");
  }
  if (has(e, "set_size") && !(isInt(e, "set_size") && (e.set_size as number) >= 0)) errs.push("set_size must be an integer >= 0");
  if (has(e, "guard_risk") && e.guard_risk !== null && !(isFinNum(e.guard_risk) && e.guard_risk >= 0 && e.guard_risk <= 1)) {
    errs.push("guard_risk must be a number in [0, 1] or null");
  }
  if (has(e, "session") && typeof e.session !== "string") errs.push("session must be a string");
  for (const k of ["seq", "utterance"]) {
    if (has(e, k) && !(isInt(e, k) && (e[k] as number) >= 0)) errs.push(`${k} must be an integer >= 0`);
  }
  if (has(e, "config_id") && e.config_id !== null && typeof e.config_id !== "string") errs.push("config_id must be a string");
  if (has(e, "input") && !isObj(e.input)) errs.push("input must be an object");
  if (has(e, "declaration") && !isObj(e.declaration)) errs.push("declaration must be an object (TD-F2)");
  if (has(e, "latency_s") && !(isFinNum(e.latency_s) && e.latency_s >= 0)) errs.push("latency_s must be a number >= 0");
  if (has(e, "reason") && typeof e.reason !== "string") errs.push("reason must be a string (TD-F2)");
  if (isTextDecision(e)) {
    // NTS 1.0 RC5 (FEP-0013): commit-extent fields of a text decision.
    if (has(e, "complete") && typeof e.complete !== "boolean") errs.push("complete must be a boolean (TD-F2)");
    for (const k of EXTENT_COUNTS) {
      if (has(e, k) && !isCount(e, k)) errs.push(`${k} must be an integer >= 0 (TD-F2)`);
    }
  }
  errs.push(...tdVersionErrors(e));
  return errs.map((x) => `line ${n}: ${x}`);
}

/** The version of the rules a decision follows: its `spec_version` ("0.1" if absent), null if unsupported. */
export function tdSpecVersion(e: Record<string, unknown>): string | null {
  if (!has(e, "spec_version")) return "0.1";
  const v = e.spec_version;
  return isSupportedSpecVersion(v) ? (v as string) : null;
}

/**
 * `spec_version` and the 1.x form of rule 9 (NTS 1.0 RC1: an empty final COMMIT text is a MUST NOT).
 * A decision without `spec_version` (or with "0.1") follows the 0.1 rules: rule 9 stays a SHOULD.
 */
function tdVersionErrors(e: Record<string, unknown>): string[] {
  const ver = tdSpecVersion(e);
  if (ver === null) return [`spec_version ${repr(e.spec_version)} is not a supported version ("0.1" or "1.<minor>")`];
  if (ver === "0.1" || !(get(e, "is_final") === true && get(e, "action") === "COMMIT")) return [];
  const sh = get(e, "shown");
  if (Array.isArray(sh) && sh.length && typeof sh[0] === "string" && pyBlank(sh[0])) {
    return ["a final COMMIT with an empty or white-space committed text (rule 9; a MUST NOT for spec_version 1.x)"];
  }
  return [];
}

/** True for a text-profile decision: `profile` absent or "text" (PRF-4: other or unknown profiles are never text). */
export function isTextDecision(e: Record<string, unknown>): boolean {
  return !has(e, "profile") || e.profile === "text";
}

/** True for a text-profile OFFER, ASK or OFFER_WORDS (`shown` lists candidates; TD-12). */
function textOffer(e: Record<string, unknown>): boolean {
  return OFFER_ACTIONS.includes(get(e, "action") as string) && isTextDecision(e);
}

/** The number of blank texts (empty or white space, spec 1.4) in `shown` of a text OFFER, ASK or OFFER_WORDS. */
export function blankCandidates(e: Record<string, unknown>): number {
  const sh = get(e, "shown");
  if (!textOffer(e) || !Array.isArray(sh)) return 0;
  return sh.filter((x) => typeof x === "string" && pyBlank(x)).length;
}

/**
 * TD-12 (NTS 1.0 RC2, a SHOULD NOT for 1.x decisions): blank candidates in `shown`. A warning, not a reject.
 * A decision without `spec_version` (or with "0.1") follows the 0.1 rules: no finding.
 */
export function tdShownAdvisories(e: Record<string, unknown>): string[] {
  const ver = tdSpecVersion(e);
  const k = blankCandidates(e);
  if (ver === null || ver === "0.1" || !k) return [];
  const n = has(e, "_line") ? e._line : "?";
  return [`line ${n}: ${get(e, "action")} lists ${k} blank candidate text(s) in shown (TD-12; a SHOULD NOT for spec_version 1.x; a consumer drops them)`];
}

/**
 * The candidates a consumer may show: `shown` of each final text OFFER, ASK, OFFER_WORDS, without blank texts.
 * TD-12: a consumer MUST NOT offer a blank candidate (decisions of every version). null if `shown` is omitted.
 */
export function offeredTexts(decisions: Record<string, unknown>[]): (string[] | null)[] {
  const out: (string[] | null)[] = [];
  for (const e of decisions) {
    if (get(e, "type") === "trust_decision" && get(e, "is_final") === true && textOffer(e)) {
      const sh = get(e, "shown");
      out.push(Array.isArray(sh) ? sh.filter((x): x is string => typeof x === "string" && !pyBlank(x)) : null);
    }
  }
  return out;
}

/** is_final semantics per session (FEP-0001 section 3 rules 5-7). */
export function tdFinalErrors(events: Record<string, unknown>[]): string[] {
  const errs: string[] = [];
  const lastSeq = new Map<string, number>();
  const lastUtt = new Map<string, number>();
  const finals = new Set<string>();
  for (const e of events) {
    if (get(e, "type") !== "trust_decision") continue;
    const n = has(e, "_line") ? e._line : "?";
    const sid = has(e, "session") ? e.session : "";
    if (typeof sid !== "string") continue;
    const seq = get(e, "seq");
    const utt = get(e, "utterance");
    if (has(e, "seq") && isInt(e, "seq")) {
      const s = seq as number;
      if (lastSeq.has(sid) && s <= (lastSeq.get(sid) as number)) errs.push(`line ${n}: seq ${s} does not increase in session '${sid}' (rule 5)`);
      lastSeq.set(sid, Math.max(s, lastSeq.get(sid) ?? s));
    }
    if (has(e, "utterance") && isInt(e, "utterance")) {
      const u = utt as number;
      if (lastUtt.has(sid) && u < (lastUtt.get(sid) as number)) errs.push(`line ${n}: utterance ${u} goes back in session '${sid}' (rule 5)`);
      lastUtt.set(sid, Math.max(u, lastUtt.get(sid) ?? u));
      const key = JSON.stringify([sid, u]);
      if (finals.has(key)) {
        const kind = get(e, "is_final") === true ? "a second final decision" : "a decision";
        errs.push(`line ${n}: ${kind} for utterance ${u} of session '${sid}' after its final one (rules 6-7)`);
      }
      if (get(e, "is_final") === true) finals.add(key);
    }
  }
  return errs;
}

/** Commit-extent counts of a text `trust_decision` (NTS 1.0 RC5, FEP-0013, 6.1). */
export const EXTENT_COUNTS = ["n_words_committed", "n_words_top1"];
/** A word count (NTS 1.0 RC5, FEP-0013): a JSON integer from 0 through 2^53 - 1 (GEN-5, GEN-10). */
const isCount = (e: Record<string, unknown>, k: string): boolean => {
  const v = e[k];
  // An in-memory bigint (no JSON form) is a count if it is in range.
  if (typeof v === "bigint") return v >= 0n && v <= BigInt(Number.MAX_SAFE_INTEGER);
  return isInt(e, k) && (v as number) >= 0;
};
/** White space of spec 1.4 (the set of Python `str.isspace`). */
const pySpace = (c: string): boolean => /^[\t\n\v\f\r \x1c-\x1f\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]$/.test(c);

/** The end index (UTF-16) of each word of `text`: a maximal run of characters that are not white space. */
function wordEnds(text: string): number[] {
  const ends: number[] = [];
  let inWord = false;
  for (let i = 0; i < text.length; i++) {
    if (pySpace(text[i])) {
      if (inWord) ends.push(i);
      inWord = false;
    } else inWord = true;
  }
  if (inWord) ends.push(text.length);
  return ends;
}

/**
 * The text a bridge may type for one final text COMMIT (NTS 1.0 RC5, TD-16, FEP-0013), or null (withhold).
 * `k = n_words_committed` is required; the result is the first `k` words of `shown[0]` (the original string up to
 * the end of word `k`). Withhold on a missing text or count, a wrong type, `k` 0 or above the shown word count,
 * more shown words than `n_words_top1`, `complete` true on a cut text, or `complete` that disagrees with the counts.
 */
export function committedText(e: Record<string, unknown>): string | null {
  const sh = get(e, "shown");
  if (!Array.isArray(sh) || !sh.length || typeof sh[0] !== "string") return null;
  if (EXTENT_COUNTS.some((k) => has(e, k) && !isCount(e, k))) return null;
  if (has(e, "complete") && typeof e.complete !== "boolean") return null;
  if (!has(e, "n_words_committed")) return null;
  const text = sh[0];
  const k = Number(e.n_words_committed);
  const m = has(e, "n_words_top1") ? Number(e.n_words_top1) : null;
  const complete = has(e, "complete") ? (e.complete as boolean) : null;
  const ends = wordEnds(text);
  if (!(k > 0 && k <= ends.length) || (m !== null && ends.length > m)) return null;
  if (complete === true && k < ends.length) return null;
  if (complete !== null && m !== null && complete !== (k === m)) return null;
  return text.slice(0, ends[k - 1]);
}

/** The texts a bridge may act on: one entry per final text COMMIT, cut by {@link committedText} (NTS 1.0 RC5, TD-16). */
export function actedTexts(decisions: Record<string, unknown>[]): (string | null)[] {
  const out: (string | null)[] = [];
  for (const e of decisions) {
    if (get(e, "type") === "trust_decision" && get(e, "is_final") === true && get(e, "action") === "COMMIT" && isTextDecision(e)) {
      out.push(committedText(e));
    }
  }
  return out;
}

export function checkEvents(events: Ev[], parseErrors: string[] = []) {
  const out = [res("FEP1-PARSE", parseErrors)];
  const kind = streamKind(events);
  out.push(res("FEP1-KIND", kind !== "unknown" ? [] : ["line 1 is neither a header nor a trust_decision, or a decision log has other events"], kind));
  const inp = kind === "input";
  const dec = kind === "decisions";
  const naIn = inp ? null : "not an input stream";
  const naDec = dec ? null : "not a decision log";
  out.push(res("FEP1-SEGMENT", inp ? segmentErrors(events) : null, "", naIn));
  out.push(res("FEP1-EVIDENCE", inp ? evidenceErrors(events) : null, "", naIn));
  out.push(res("FEP1-SCORE", inp ? scoreErrors(events) : null, "", naIn));
  out.push(res("FEP1-DECL", inp ? declarationErrors(events) : null, "", naIn));
  out.push(res("FEP1-TD-INPUT", inp ? tdInputErrors(events) : null, "", naIn));
  out.push(res("FEP1-TD-FORMAT", dec ? events.flatMap((e) => tdFormatErrors(e)) : null, `${events.length} decision(s)`, naDec));
  out.push(res("FEP1-TD-FINAL", dec ? tdFinalErrors(events) : null, "", naDec));
  out.push(res("FEP1-TD-SHOWN", dec ? events.flatMap((e) => tdShownAdvisories(e)) : null, "", naDec));
  return out;
}

/** v0.1 core failures of a JSON Lines input stream (as `fidetype.conformance.check_file`). */
export function v01CoreFailures(bytes: Uint8Array): string[] {
  return runChecks(readJsonlRaw(bytes)).filter((r) => r.status === "fail" && blocks(r.level, "core")).map((r) => `${r.id}: ${r.message}`);
}

/** Producer check of one JSON Lines file under the profile. */
export function checkFile(name: string, bytes: Uint8Array): TargetReport {
  const [events, perr] = readEvents(bytes);
  const results = checkEvents(events, perr);
  const kind = streamKind(events);
  if (kind === "input" && !perr.length) results.splice(2, 0, res("FEP1-V01-CORE", v01CoreFailures(bytes), "v0.1 core passed"));
  else results.splice(2, 0, res("FEP1-V01-CORE", null, "", "not an input stream"));
  return { target: name, checks: results, info: { format: "jsonl", kind, events: events.length } };
}

export function summarize(events: Ev[]): Record<string, unknown> {
  const kind = streamKind(events);
  if (kind === "decisions") {
    return { kind, decisions: events.length, final: events.filter((e) => get(e, "is_final") === true).length, acted: actedTexts(events),
      offered: offeredTexts(events), advisories: events.filter((e) => tdShownAdvisories(e).length > 0).length };
  }
  let segs = 0;
  let hasInput = false;
  let ends = 0;
  for (const e of events) {
    const t = e.type;
    if (t === "frame" || t === "hypothesis") hasInput = true;
    else if (t === "segment_end" || t === "end" || t === "header") {
      if (hasInput) segs++;
      hasInput = false;
      if (t === "segment_end") ends++;
    }
  }
  if (hasInput) segs++;
  return {
    kind,
    n_frames: events.filter((e) => e.type === "frame").length,
    segments: segs,
    segment_ends: ends,
    hypotheses: events.filter((e) => e.type === "hypothesis").length,
    evidence_items: [...items(events)].filter(([, , it]) => ["char_confidences", "logp_acoustic", "logp_lm"].some((k) => has(it, k))).length,
    declarations: events.filter((e) => (e.type === "header" || e.type === "hypothesis") && has(e, DECLARATION_KEY)).length,
  };
}

/** Reference consumer of the profile: return a summary, or throw StreamRejected. */
export function consume(name: string, bytes: Uint8Array): Record<string, unknown> {
  rejectOnFailure(checkFile(name, bytes));
  return summarize(readEvents(bytes)[0]);
}
