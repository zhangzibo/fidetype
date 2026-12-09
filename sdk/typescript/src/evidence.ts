import { cpLen, get, has, isFinNum } from "./json.js";

// Rounding tolerance used by the FEP-0001 conformance profile.
const LOGP_TOL = 1e-9;

/** Check the optional evidence fields of one n-best item before use. */
export function itemEvidenceErrors(it: Record<string, unknown>): string[] {
  const errs: string[] = [];
  if (has(it, "char_confidences")) {
    const cc = it.char_confidences;
    const text = get(it, "text");
    if (!Array.isArray(cc)) errs.push(`char_confidences must be a list`);
    else {
      if (typeof text === "string" && cc.length !== cpLen(text)) {
        errs.push(`char_confidences has ${cc.length} values, text has ${cpLen(text)} code points (rule 1)`);
      }
      if (Array.from(cc).some((c) => !isFinNum(c) || !(c >= 0 && c <= 1))) errs.push(`char_confidences values must be numbers in [0, 1]`);
    }
  }
  for (const key of ["logp_acoustic", "logp_lm"]) {
    if (has(it, key)) {
      const v = it[key];
      if (!isFinNum(v)) errs.push(`${key} must be a finite number`);
      else if (v > LOGP_TOL) errs.push(`${key} ${v} is a log-probability and must be <= 0 (rule 4)`);
    }
  }
  return errs;
}
