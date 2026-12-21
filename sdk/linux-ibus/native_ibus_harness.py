"""Child of test_native_ibus.py. All services and clients use private Unix sockets."""

import os
from pathlib import Path
import re
import sys
import time


def until(predicate, description, pump=lambda: None):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        pump()
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError(f"timeout waiting for {description}")


def focus_context(ctx, client, purpose, observations, wait, activate=None):
    path = ctx.get_object_path()
    if activate is not None:
        # SetEngine requires focus. IBus 1.5.29 queries FocusId asynchronously
        # and can send plain FocusIn on attachment. Repeated FocusIn while
        # focused is ignored. End setup with a real, identified focus loss.
        ctx.focus_in()
        activate(ctx)
        leaving = len(observations)
        ctx.focus_out()
        wait(lambda: ("blur", path) in observations[leaving:], "native setup focus loss ID")

    start = len(observations)
    ctx.focus_in()
    ctx.set_content_type(purpose, 0)
    wait(lambda: ("focus", path, client) in observations[start:], "native focus ID")
    return start


def exercise():
    import gi

    gi.require_version("IBus", "1.0")
    from gi.repository import Gio, GLib, IBus

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from engine_bridge import attach

    IBus.init()
    bus = IBus.Bus.new()
    assert bus.is_connected()
    connection = bus.get_connection()
    peer = connection.get_stream().get_socket().get_remote_address()
    assert peer.get_path() == str(Path.cwd() / "ibus")
    loop = GLib.MainContext.default()

    def wait(predicate, name):
        until(predicate, name, lambda: loop.iteration(False))

    name = "fidetype-generated"
    component = IBus.Component.new("org.example.FidetypeFixture", name, "1", "Apache-2.0",
                                   "fixture", "", "", "")
    component.add_engine(IBus.EngineDesc.new(name, name, name, "en", "Apache-2.0",
                                             "fixture", "", "us"))
    factory = IBus.Factory.new(connection)
    engines = []
    bridges = {}
    focus = {}
    enabled = set()
    observations = []

    def focused(engine, path, client):
        focus[engine] = path
        observations.append(("focus", path, client))

    def blurred(engine, path):
        focus.pop(engine, None)
        observations.append(("blur", path))

    def content(engine, purpose, hints):
        observations.append(("content", focus.get(engine), int(purpose), int(hints)))

    def create(_factory, requested):
        assert requested == name
        engine = IBus.Engine(engine_name=name, connection=connection, has_focus_id=True,
                             object_path=f"/org/example/Engine{len(engines)}")
        engines.append(engine)
        bridges[engine] = attach(engine)
        engine.connect("enable", lambda e: enabled.add(e))
        engine.connect("disable", lambda e: enabled.discard(e))
        engine.connect("focus-in-id", focused)
        engine.connect("focus-out-id", blurred)
        engine.connect("set-content-type", content)
        return engine

    factory.connect("create-engine", create)
    assert bus.register_component(component)
    contexts = []
    received = []
    active = None
    purposes = [IBus.InputPurpose.FREE_FORM, IBus.InputPurpose.PASSWORD, IBus.InputPurpose.PIN]
    for i, purpose in enumerate(purposes):
        ctx = bus.create_input_context(f"fixture-{i}")
        path = ctx.get_object_path()
        ctx.set_capabilities(IBus.Capabilite.FOCUS)
        ctx.connect("commit-text", lambda _, text, p=path: received.append((p, text.get_text())))
        contexts.append(ctx)

    def activate(ctx):
        # Pump the factory on this thread and propagate any SetEngine error.
        replies = []
        Gio.DBusProxy.call(ctx, "SetEngine", GLib.Variant("(s)", (name,)),
                           Gio.DBusCallFlags.NONE, 4000, None,
                           lambda _, result, *unused: replies.append(result), None)
        wait(lambda: bool(replies), "SetEngine reply")
        Gio.DBusProxy.call_finish(ctx, replies[0])
        wait(lambda: bool(enabled), "engine enable during setup")

    def select(i):
        nonlocal active
        if active is not None:
            contexts[active].focus_out()
        active = i
        ctx = contexts[i]
        start = len(observations)
        since = focus_context(ctx, f"fixture-{i}", purposes[i], observations, wait,
                              activate if not engines else None)
        path = ctx.get_object_path()
        if i or start:
            wait(lambda: ("content", path, int(purposes[i]), 0) in observations[since:],
                 "content change on the current native context")
        wait(lambda: any(focus.get(e) == path and e in enabled for e in engines), "enabled engine")
        return next(bridges[e] for e in reversed(engines) if focus.get(e) == path and e in enabled)

    checks = []
    fallback_reads = []

    def bind(bridge, i, session):
        path = contexts[i].get_object_path()

        def current_content(p):
            fallback_reads.append(p)
            if active == i and p == path:
                return IBus.InputPurpose.FREE_FORM, 0
            return None

        def ordinary(p):
            checks.append(p)
            return active == i and p == path

        return bridge.bind(context=path, stream="fixture", session=session,
                           field_is_plain=ordinary, read_field_content=current_content)

    def send(callback, session, seq, prefix="alpha"):
        event = dict(type="trust_decision", action="COMMIT", is_final=True, session=session,
                     seq=seq, utterance=seq, shown=[prefix + " beta"], n_words_committed=1,
                     n_words_top1=2, complete=False)
        callback([("fixture", event)])
        return event

    ordinary = select(0)
    first = bind(ordinary, 0, "first")
    original = send(first, "first", 1)
    send(first, "first", 1)
    expected = [(contexts[0].get_object_path(), "alpha")]
    wait(lambda: received == expected, "first client prefix")
    entry, = first.audit_snapshot()
    assert entry.decision == original and entry.typed == received[0][1]
    assert entry.stream == "fixture" and entry.status == "uncertain"
    for i in (1, 2):
        protected = select(i)
        assert first.audit_snapshot() == ()
        before = len(checks)
        send(first, "first", i + 1)
        assert len(checks) == before
        reads_before = len(fallback_reads)
        try:
            bind(protected, i, f"protected-{i}")
        except ValueError:
            pass
        else:
            raise AssertionError("sensitive context accepted a binding")
        assert len(fallback_reads) == reads_before, "native protected purpose must veto fallback"
    # Back-to-back changes without waiting between the two focus requests.
    contexts[active].focus_out()
    contexts[1].focus_in()
    active = 1
    current = bind(select(0), 0, "fresh")
    send(first, "first", 4)
    latest = send(current, "fresh", 1, "omega")
    expected = [*expected, (contexts[0].get_object_path(), "omega")]
    wait(lambda: received == expected, "second client prefix after focus changes")
    entry, = current.audit_snapshot()
    assert entry.decision == latest and entry.typed == received[1][1] and entry.status == "uncertain"

    disconnected = []

    def shutdown(*_):
        for bridge in bridges.values():
            bridge.close()
        disconnected.append(True)

    bus.connect("disconnected", shutdown)
    (Path.cwd() / "disconnect").touch(exist_ok=False)
    wait(lambda: disconnected, "native bus disconnect")
    assert current.audit_snapshot() == ()
    before = len(checks)
    send(current, "fresh", 2)
    assert len(checks) == before and received == expected


PRIVATE_DIRS = ("XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME",
                "XDG_DATA_DIRS", "XDG_CONFIG_DIRS", "IBUS_COMPONENT_PATH")


def private_environment(root):
    env = {
        "HOME": str(root), "PATH": os.defpath, "LANG": "C.UTF-8",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={root / 'session'}",
        "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={root / 'unused-system'}",
        "IBUS_ADDRESS": f"unix:path={root / 'ibus'}",
        "IBUS_ADDRESS_FILE": str(root / "ibus.address"),
        "GSETTINGS_BACKEND": "memory", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
        "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1",
    }
    for key in PRIVATE_DIRS:
        env[key] = str(root / key.lower())
    schemas = Path("/usr/share/glib-2.0/schemas")
    if sys.platform == "linux" and (schemas / "gschemas.compiled").is_file():
        env["GSETTINGS_SCHEMA_DIR"] = str(schemas)
    return env


def validate_layout(root, env, *, started=False):
    if dict(env) != private_environment(root):
        raise ValueError("private launch environment required")
    dirs = {key.lower() for key in PRIVATE_DIRS}
    allowed = dirs | ({"session", "ibus", "ibus.address", "bus.conf"} if started else set())
    if {entry.name for entry in root.iterdir()} - allowed:
        raise ValueError("unexpected private directory entry")
    for name in dirs:
        path = root / name
        if path.resolve(strict=True) != path or not path.is_dir():
            raise ValueError("private directory required")
        if not started and any(path.iterdir()):
            raise ValueError("empty private directory required")
        if sys.platform == "linux" and (path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077):
            raise ValueError("private directory permissions required")
    if started:
        for name in ("session", "ibus"):
            path = root / name
            if path.is_symlink() or not path.is_socket():
                raise ValueError("private socket required")
        for name in ("ibus.address", "bus.conf"):
            path = root / name
            if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
                raise ValueError("private file required")


def validate_launch(root, env, *, started=False):
    if (sys.platform != "linux" or root.parent != Path("/tmp")
            or not re.fullmatch(r"ft-ibus-[a-zA-Z0-9_-]+", root.name)
            or root.resolve(strict=True) != root or root.stat().st_uid != os.getuid()
            or root.stat().st_mode & 0o077):
        raise RuntimeError("use the opt-in isolated pytest entry point")
    validate_layout(root, env, started=started)


if __name__ == "__main__":
    validate_launch(Path.cwd(), os.environ, started=True)
    exercise()
