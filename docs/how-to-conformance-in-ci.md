# Gate a build on conformance

From a checkout with Fidetype installed, run these as separate CI steps that fail on a nonzero exit. The first compares the reference implementation with the kit's expected verdicts. The second checks one generated decision log from the kit as a producer smoke test.

```sh
python -m fidetype.conformance.nts_conform kit --json kit-report.json
python -m fidetype.conformance.nts_conform check spec/conformance/kit/fep-0001/k16-text-decision-log.jsonl --json producer-report.json
```

For your producer, replace the example log with a fresh synthetic capture from your writer. For your consumer, pass `--cmd "my-validator {path}"` to `kit` and substitute your reader's command. The reader exits zero for accepted inputs and nonzero for rejected inputs. Keep the kit command's exit status as the CI gate and retain the JSON report for diagnosis. [Profiles, levels and reader contracts](conformance.md)
