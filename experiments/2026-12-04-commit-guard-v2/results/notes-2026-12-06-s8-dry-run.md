# S8 CPU dry-run receipt

**PASS.** One invocation of `dry_s8.py` started at 2026-12-06 08:53:14 UTC and exited 0 after 399.4 seconds. The run used PyTorch 2.9.1+cpu, one thread and both device masks set to `-1`.

F and FB completed S08a and S08b. All runner identity checks passed. FB resumed at S08b from its S08a checkpoint. Its private item records matched the uninterrupted run byte for byte in both sessions, and the checked final state matched.

| Source | Reviewed Git blob used |
|---|---|
| `cg2.py` | `a43b03b94305144a82fbdb7e420623fdc80c93fa` |
| `dry_s8.py` | `f3b8c96532e6c45b021f1ddf1a3ede15d10e0b2b` |
