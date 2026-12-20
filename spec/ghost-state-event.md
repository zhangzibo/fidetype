# Draft companion stream for NeuralTextStream

## StateEvent, contract 1

A producer writes one UTF-8 JSON object per line on a separate derived-event
stream. Do not insert these records into an RC5 event array. This draft makes
no change to the RC5 validator. All fields below are required. No other fields
are permitted. Use unique member names and finite numbers.

| Field | Type | Meaning |
|---|---|---|
| contract | string | Exactly `"1"` |
| state | string | One of the [registered draft values](semconv/manifest.yaml) |
| p | number | Probability in [0, 1] that the state was present in the window |
| abstain | boolean | When true, report p but never act on the result |
| calibration_id | string | Calibration identifier |
| sources | string array | One or more of eeg, emg, gaze, face, behaviour, ai, synthetic, in producer order |
| t0 | number | Window start, LSL clock seconds |
| t1 | number | Window end on that clock, at or after t0 |
| t_emit | number | Emission time on that clock |
| model | string | Detector identifier |
| model_version | string | Detector revision |
| provenance | object | String keys and string values for lineage. Use {} when absent at source |

The state names mean an observed error response (`error`), oddball response
(`surprise`), explicit confirmation gesture (`confirm`), sustained task load
(`workload`), attention to content (`attention`) or memory proxy (`mattered`).
They do not authorize an action. Exclude raw data and identifying text.

Compare decoded values using the [shared vectors](conformance/ghost/state-events.json).
Object order and numeric formatting are immaterial. The draft SDK entry points
are Python `fidetype.ghost.io.events`, TypeScript `sdk/typescript/src/ghost.ts`
and the Rust path crate `sdk/rust/ghost`.
