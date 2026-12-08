import { createReadStream } from "node:fs";
import { DecisionTracker, readNtsEvents } from "../../sdk/typescript/dist/index.js";

const file = process.argv[2];
if (!file) throw new Error("usage: node replay.mts decisions.jsonl");
const tracker = new DecisionTracker();
let count = 0;
for await (const event of readNtsEvents(createReadStream(file))) {
  const score = event.p_top1;
  const result = tracker.push(event);
  if (event.type !== "trust_decision" || event.is_final !== true || result.errors.length ||
      typeof score !== "number" || !Number.isFinite(score) || score < 0 || score > 1) {
    throw new Error("invalid final replay decision");
  }
  // Only a forwardable commit can type. An offer needs a separate user choice.
  const action = result.forward ? "commit" : result.offered.length ? "offer" : "withhold";
  console.log(`${action} p_top1=${score.toFixed(6)}`);
  count++;
}
if (!count) throw new Error("empty decision log");
