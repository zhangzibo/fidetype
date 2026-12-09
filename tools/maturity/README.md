# Check maturity assessments

From a checkout with Python 3.12 or later and PyYAML 6.0.3, run:

```sh
python tools/maturity/evidence.py --check
python tools/maturity/evidence.py --json
```

The first command compares the [declared states](../../docs/maturity-levels.json) with local evidence. The second prints the full comparison as JSON. Both commands exit with 1 on a disagreement and 2 on unreadable or invalid inputs. Diagnostics go to stderr. The commands read files and write their reports to stdout.

Each row has a component, criterion, declared component level, stated check state, evidence note and assessment method. A **derived** row adds the source, the check performed and the resulting state. A **manual** row retains the human assessment and the evidence or limitation recorded for it. Project-wide notes and assessment dates travel with the machine-readable report.

The checker examines guide sections, example-test wiring, configured CI steps, package versions, support policies, model manifests and published conformance reports. The Rust, TypeScript, collector and on-device guide checks use the source of the reviewed executable examples. The pretrained check covers the documented empty-cache failure. A changed test or CI route can require another assessment. CI wiring describes what the job is configured to run. Consult the hosted job for its result.

For SDK conformance, the checker compares validator identity, kit version, candidate label, test inputs, entry roster, individual verdicts and totals. The input digest covers the kit index followed by the SHA-256 digest of each input in index order. Text uses LF line endings, and NPZ inputs use their original bytes. The resulting state describes the archived consumer run against the draft specification.

A pre-1.0 source version can rule out Stable. A later version needs release and compatibility evidence. A missing weights URL can rule out downloadable weights. A URL alone cannot establish a successful download. Physical hardware, outside use, independent audits, registry publication and owner decisions require their own evidence. Declared component levels remain under the project's [governance process](../../GOVERNANCE.md).

Run the focused tests with `python -m pytest -q tools/maturity/test_evidence.py`. They exercise the normal command on disposable copies, including changed CI steps, mismatched SDK reports and contradictory declared states.
