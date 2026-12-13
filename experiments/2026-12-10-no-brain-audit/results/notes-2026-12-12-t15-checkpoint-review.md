# T15 checkpoint cold review, 2026-12-12

**Changes required for private output handling.** Reviewed [adapter](../t15_audit.py) `c266125f340e`, [tests](../test_t15_audit.py) `2a5a0d14c587` and [run instructions](../t15-run.md) `57abfaf9e23e`. All checks used generated CPU inputs.

**Finding.** At `_checkpoint_path`, checking the resolved database pathname permits existing hard links. In a temporary directory, a checkpoint hard-linked to an ordinary file outside the permitted audit directory wrote both generated hypotheses to that file. A separate probe used a singly linked database and hard-linked its empty `-journal` to an outside file. An ordinary SQLite insert left 8,720 bytes at the outside path, including the preceding hypothesis, after SQLite removed the private journal name. Check the database and SQLite sidecar paths before connecting, including link targets and link counts. Add negative tests that leave outside files untouched.

**Restart and binding.** All four adapter tests passed, including exact aggregate parity after interruption at 5 of 14 decodes and rejection of changed signal bytes, decoder settings and condition order. An independent subprocess exited abruptly inside the second decode transaction. A fresh process reused the first decode and ran only the second. The next process reused both. Editing one stored hypothesis caused digest verification to fail on reuse.

## Focused privacy recheck

**PASS for the reported hard-link finding.** Adapter `851712b0385d71ee3f5bc4678263f48a6cc72918`; tests `c72b3c64611ed9a2d46fae5a76de67296c027672`. An independent generated SQLite probe exercised rollback-journal and WAL modes. In both modes the guard rejected a pre-existing hard link on each of the database, `-journal`, `-wal` and `-shm` before connection. All eight outside files retained their original bytes. Ordinary transactions and integrity checks passed in both modes.

The generated adapter suite had 14 passes, including restart parity and Windows junction checks. Eight file-symlink cases skipped because this Windows account lacks the required privilege. The public-roster test was excluded from this synthetic-only recheck.
