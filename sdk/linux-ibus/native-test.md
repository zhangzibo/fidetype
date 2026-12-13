# Native IBus loopback test

Use a Linux test environment with the Fidetype CPU Python environment, pytest,
PyGObject, the IBus 1.0 typelib with `has-focus-id`, and the `dbus-daemon` and
`ibus-daemon` executables on the system path. From the checkout, run:

```sh
OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  FIDETYPE_TEST_NATIVE_IBUS=1 .venv/bin/python -I -B -m pytest -q sdk/linux-ibus/test_native_ibus.py
```

The environment and path checks run on generated directories. The two process tests require Linux and explicit opt-in.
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

Native execution is pending until this command passes on Linux. The generated
bridge suite can run separately. Its results cover the exporter and bridge
logic, while this test requires the native daemon, factory and client callbacks.
