import { writeFileSync } from "node:fs";
import { checkStream, toJsonl } from "@fidetype/sdk";

const stream = toJsonl({
  source: "generated", vocab: ["_", "a"], frame_period: 0.04,
  meta: {
    "device.modality": "eeg", "decoder.name": "generated", "decoder.version": "1",
    "decoder.causal": true, "decoder.calibration_method": "none", "calibration.applied": false,
    "data.derived": true, "lm.name": "none", language: "en",
  },
}, writer => {
  writer.frame(0, { probs: [0.25, 0.75] });
  writer.frame(0.04, { probs: [0.75, 0.25] });
  writer.segmentEnd(0.04);
});

const file = process.argv[2] ?? "first-ts.jsonl";
const report = checkStream(file, Buffer.from(stream), "trust-ready");
if (!report.ok) throw new Error(JSON.stringify(report.failures));
writeFileSync(file, stream);
console.log(file + ": 2 frames, " + report.level);
