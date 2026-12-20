/** JSON for one derived ghost-layer StateEvent (contract v1). */
import { has, isFinNum, isObj, parseJson } from "./json.js";

const states = ["error", "surprise", "confirm", "workload", "attention", "mattered"] as const;
const sources = ["eeg", "emg", "gaze", "face", "behaviour", "ai", "synthetic"] as const;
type Source = typeof sources[number];

export interface StateEvent {
  contract: "1";
  state: typeof states[number];
  p: number;
  /** Keep p when true, but do not act on it. */
  abstain: boolean;
  calibration_id: string;
  sources: readonly [Source, ...Source[]];
  t0: number;
  t1: number;
  t_emit: number;
  model: string;
  model_version: string;
  provenance: Readonly<Record<string, string>>;
}

const fields = [
  "contract", "state", "p", "abstain", "calibration_id", "sources",
  "t0", "t1", "t_emit", "model", "model_version", "provenance",
] as const;

function oneOf<T extends string>(choices: readonly T[], value: unknown): value is T {
  return choices.some(choice => choice === value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  if (!isObj(value)) return false;
  const proto = Object.getPrototypeOf(value);
  return (proto === null || proto === Object.prototype)
    && Reflect.ownKeys(value).length === Object.keys(value).length;
}

function checkedSources(value: unknown): [Source, ...Source[]] {
  if (!Array.isArray(value) || !value.length || Reflect.ownKeys(value).length !== value.length + 1) {
    throw new TypeError("Expected a nonempty sources array");
  }
  const at = (i: number): Source => {
    const item = value[i];
    if (!has(value, String(i)) || !oneOf(sources, item)) throw new TypeError("Invalid source");
    return item;
  };
  const result: [Source, ...Source[]] = [at(0)];
  for (let i = 1; i < value.length; i++) result.push(at(i));
  return result;
}

// Serialize the checked values themselves, without re-reading caller properties
// or invoking a caller's toJSON. Object.fromEntries keeps __proto__ as data.
function checkedEvent(value: unknown): StateEvent {
  if (!isRecord(value) || Object.keys(value).length !== fields.length || !fields.every(k => has(value, k))) {
    throw new TypeError("Expected exactly the StateEvent v1 fields");
  }
  const { contract, state, p, abstain, calibration_id, t0, t1, t_emit, model, model_version, provenance } = value;
  if (contract !== "1") throw new TypeError("Expected contract string 1");
  if (!oneOf(states, state)) throw new TypeError("Invalid state");
  if (!isFinNum(p) || p < 0 || p > 1) throw new TypeError("Expected p in [0, 1]");
  if (typeof abstain !== "boolean") throw new TypeError("Expected boolean abstain");
  if (typeof calibration_id !== "string" || typeof model !== "string" || typeof model_version !== "string") {
    throw new TypeError("Expected string calibration_id, model and model_version");
  }
  if (!isFinNum(t0) || !isFinNum(t1) || !isFinNum(t_emit) || t1 < t0) {
    throw new TypeError("Expected finite times and t0 <= t1");
  }
  const surrogate = /[\uD800-\uDFFF]/u;
  if ([calibration_id, model, model_version].some(s => surrogate.test(s))) {
    throw new TypeError("Invalid Unicode in event");
  }
  if (!isRecord(provenance)) throw new TypeError("Expected provenance object");
  const pairs = Object.entries(provenance).map(([key, item]) => {
    if (typeof item !== "string") throw new TypeError("Expected string provenance values");
    if (surrogate.test(key) || surrogate.test(item)) throw new TypeError("Invalid Unicode in provenance");
    return [key, item] as const;
  });
  return {
    contract, state, p, abstain, calibration_id, sources: checkedSources(value.sources),
    t0, t1, t_emit, model, model_version, provenance: Object.fromEntries(pairs),
  };
}

/** Read a single JSON object. Reject duplicate keys and invalid events. */
export function readStateEvent(text: string): StateEvent {
  if (typeof text !== "string") throw new TypeError("Expected StateEvent JSON text");
  return checkedEvent(parseJson(text, { rejectDuplicateKeys: true }));
}

/** Validate before encoding so JSON.stringify cannot silently replace nonfinite numbers. */
export function writeStateEvent(event: StateEvent): string {
  return JSON.stringify(checkedEvent(event));
}
