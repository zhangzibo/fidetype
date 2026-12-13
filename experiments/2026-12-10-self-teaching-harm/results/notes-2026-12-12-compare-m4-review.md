# Private M4 comparison review, 2026-12-12

**Changes requested.** The comparison passed the writer and content checks. One CLI error path disclosed a private argument.

1. In `compare_m4_v2.py`, `main` calls `parser.parse_args(argv)` before the generic diagnostic handler. With two valid generated snapshot directories and an extra generated path, the subprocess returned 2 with empty stdout, but argparse printed the extra path verbatim on stderr. A path containing spaces pasted without quoting can expose its trailing components the same way. Give argument errors a fixed diagnostic and add a subprocess regression that checks both output streams for a path canary.

## Verified behavior

- All 12 supplied tests passed on CPU. They cover identical bytes, changed element bits including signed zero, malformed inputs, duplicate JSON keys and ZIP members, ordering, and corresponding files linked across snapshots.
- An independent check ran the actual preparation writer's serialization code with generated rows, stubbed source reading and phonemization, and temporary output paths. It used the public count table at revision `1e944799daaaab6e3f9961a2ce5189244d20c4af`. The generated text index covered 45 sessions, and the seven compared archives covered 1,327 trials. The comparison CLI accepted different JSON formatting, ZIP compression, and Fortran storage order for feature matrices. It reported nine content matches, both index byte-match flags false, and zero byte-identical archives.
- Changing a single generated text entry in a session outside the seven archive indices produced exit 2, empty stdout and only the generic comparison diagnostic. Neither snapshot paths nor text appeared in that diagnostic.

The result bears on serialization and snapshot agreement. Independent rebuild provenance, historical byte identity and replay accuracy require separate evidence. All snapshot contents used here were generated. No training ran.

| File | Reviewed Git blob |
|---|---|
| compare_m4_v2.py | b0ff84e7f6b1cfffa41f19fcc171e260e4d3f06e |
| test_compare_m4_v2.py | 35751297081c9792a5893aa2f8a11db09916eac7 |
| compare-m4-v2.md | 0d2f0030a955c1527d44e4ba3e0be555c3c0ead2 |
| M4 preparation writer, prep.py | 1f85d097e9ca27b44822a0d1b75504c062afa174 |

## Private CLI diagnostic recheck

**PASS.** Verified compare_m4_v2.py at 81683e5218d1deb7262d4150f540f11afdcc342d and test_compare_m4_v2.py at 700dff3daa56018dff3b51da6ba49d742886df1b. Both focused subprocess regressions passed. Four independent generated invocations covered an extra path, an unknown option with a value, a missing positional argument and a path split at spaces. Each returned exit 2 with empty stdout and the same fixed stderr message. Neither stream disclosed a supplied path or option value. This recheck closes the CLI diagnostic finding.
