# Native IBus loopback test

## Manual GitHub Actions check

On a reviewed revision, choose **Actions → Private native IBus loopback → Run workflow**.
The [workflow](../../.github/workflows/native-ibus.yml) runs only on manual dispatch.
It uses a fresh Ubuntu 24.04 runner and generated input. It needs no desktop,
hardware, personal input or credentials for the test.

The job uses Ubuntu's `/usr/bin/python3` (3.12) and a temporary virtual environment
with `--system-site-packages`. This keeps [PyGObject](https://pygobject.gnome.org/getting_started.html)
(`python3-gi`) and its compiled extension on the matching interpreter. The job
installs `python3-venv`, `python3-pytest`, `python3-numpy`, `dbus-daemon`, `ibus`,
`ibus-data` and [`gir1.2-ibus-1.0`](https://packages.ubuntu.com/gir1.2-ibus-1.0).
A temporary `.pth` file makes the checkout's `src` directory available to the
isolated child even after it changes directory.

The job checks the imported package path, daemon executables and IBus
`has-focus-id` property. It fails on a skipped test or if either
`test_private_native_ibus` or `test_timeout_reaps_regrouped_children` does not pass.

## Local Linux check

Use a disposable Linux environment with the same dependencies and an installed
Fidetype checkout. From the repository root, run

```sh
OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  FIDETYPE_TEST_NATIVE_IBUS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  .venv/bin/python -I -B -m pytest -q -rs --noconftest -p no:cacheprovider sdk/linux-ibus/test_native_ibus.py
```

Confirm that both process tests ran and that no test skipped. The environment
and path checks alone can pass without native execution.

## Isolation and coverage

The two process tests require Linux and explicit opt-in.
The child starts with a fresh home, private XDG directories, explicit Unix
socket addresses and no display variables. A private session bus has no service
activation directories. A foreground IBus daemon runs without a panel,
configuration service or emoji extension. The system bus address points to an
unused path inside the temporary directory. The parent bounds the entire run
to 40 seconds. It launches both foreground daemons and the scenario as direct children,
requests IBus termination at the disconnect checkpoint, and kills and reaps each
remaining child individually before removing the temporary directory. A separate
opt-in regression forces a timeout with generated daemon substitutes that change
process groups and checks that both have been reaped. The supervisor validates
the entire launch environment and fresh private destinations before starting
services. The scenario checks the environment and socket locations again.

The disposable client owns three real IBus input contexts. It changes focus
and content purpose, listens for native `commit-text` signals, and keeps the
generated text in memory. The engine host uses the bridge's public `attach`
and `bind` calls. The test checks identified focus, password and PIN content
signals that reject bindings before a permissive ordinary-field fallback is consulted, duplicate prefix delivery, stale callbacks
across focus changes, fresh delivery after rapid switching, and revocation on
native bus disconnect. A distinct final prefix checks delivery order.

Native execution remains unverified until a Linux run passes these checks.
The separate generated bridge suite covers the exporter and bridge logic.
The native loopback checks the daemon, factory and client callbacks. Insertion
into an external editor remains outside its scope.
