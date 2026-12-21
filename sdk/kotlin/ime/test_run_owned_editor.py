"""Generated command transcripts only. Never invoke Gradle or adb."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import run_owned_editor as runner


SERIAL = "emulator-5554"
DEVICE = f"List of devices attached\n{SERIAL} device product:sdk transport_id:7"
BOOT = "abcdef01-1234-4567-8901-0123456789ab"
BUNDLE = """INSTRUMENTATION_STATUS: class=org.fidetype.ime.OwnedEditorTest
INSTRUMENTATION_STATUS: current=1
INSTRUMENTATION_STATUS: numtests=1
INSTRUMENTATION_STATUS: test=privateCommandEditsOnlyTheArmedField
INSTRUMENTATION_STATUS_CODE: """
PASS = BUNDLE + "1\n" + BUNDLE + "0\nINSTRUMENTATION_RESULT: stream=\nOK (1 test)\n\nINSTRUMENTATION_CODE: -1"


@pytest.fixture
def fake(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "os", SimpleNamespace(environ={}))
    for name in ("jni/x86_64/libfidetype_c.so", "build/outputs/apk/debug/app.apk",
                 "build/outputs/apk/androidTest/debug/test.apk"):
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.touch()
    args = ["--disposable-emulator", "--serial", SERIAL, "--avd", "fixture", "--abi", "x86_64",
            "--jni", str(tmp_path / "jni")]
    replies = {"devices": DEVICE, "name": "fixture\nOK", "ro.boot.qemu": "1", "ro.build.version.sdk": "34",
               "ro.product.cpu.abi": "x86_64", "sys.boot_completed": "1", "packages": "", "install": "Success",
               "boot": BOOT, "instrument": PASS}
    calls = []

    def execute(command, **kwargs):
        cmd = tuple(command)
        calls.append(cmd)
        assert kwargs["check"] and kwargs["timeout"] > 0
        if cmd[0] == "gradle":
            assert "--offline" in cmd and cmd[-2:] == ("assembleDebug", "assembleDebugAndroidTest")
            replies["devices"] = replies.get("after_build", replies["devices"])
            return
        if cmd == ("adb", "devices", "-l"):
            key = "devices"
        elif cmd == ("adb", "-s", SERIAL, "emu", "avd", "name"):
            key = "name"
        else:
            assert cmd[:3] == ("adb", "-t", "7")
            if cmd[3:5] == ("shell", "getprop"):
                key = cmd[5]
            elif cmd[3:] == ("shell", "cat", "/proc/sys/kernel/random/boot_id"):
                key = "boot"
            elif cmd[3:] == ("shell", "pm", "list", "packages", "org.fidetype.ime"):
                key = "packages"
            elif cmd[3:5] == ("install", "-t"):
                key = "install"
            else:
                assert cmd[3:] == ("shell", "am", "instrument", "-w", "-r", "-e", "class",
                                   runner.CLASS + "#" + runner.METHOD, runner.RUNNER)
                key = "instrument"
        if key in ("install", "instrument"):
            step = len(mutations(calls))
            replies.update(replies.get(step, {}))
        return SimpleNamespace(stdout=replies[key])

    monkeypatch.setattr(subprocess, "run", execute)
    return args, replies, calls


def mutations(calls):
    return [i for i, cmd in enumerate(calls) if "install" in cmd or "instrument" in cmd]


def test_native_route(fake):
    args, _, calls = fake
    runner.main(args)
    assert [Path(c[-1]).name for c in calls if "install" in c] == ["app.apk", "test.apk"]
    assert calls[mutations(calls)[-1]][-1] == runner.RUNNER
    for i in mutations(calls):
        assert calls[i - 1][-1] == "/proc/sys/kernel/random/boot_id"
        assert calls[i + 1] == ("adb", "devices", "-l")


@pytest.mark.parametrize("step", [1, 2, 3])
@pytest.mark.parametrize("change", [
    {"devices": DEVICE.replace(SERIAL, "emulator-5556"), "name": "replacement\nOK"},
    {"name": "replacement\nOK"},
    {"devices": DEVICE.replace("transport_id:7", "transport_id:8")},
    {"boot": BOOT.replace("abcdef01", "abcdef02")},
    {"boot": ""},
])
def test_stop_on_changed_target(fake, capsys, step, change):
    args, replies, calls = fake
    replies[step] = change
    with pytest.raises(ValueError):
        runner.main(args)
    assert len(mutations(calls)) == step
    assert "passed" not in capsys.readouterr().out


@pytest.mark.parametrize("key, value", [
    ("after_build", DEVICE.replace("transport_id:7", "transport_id:8")), ("sys.boot_completed", "0"),
    ("devices", DEVICE + "\nother device transport_id:8"), ("devices", DEVICE.replace("device product", "offline product")),
    ("devices", DEVICE.replace(SERIAL, "emulator-5556")), ("ro.boot.qemu", "0"), ("ro.build.version.sdk", "33"),
    ("ro.product.cpu.abi", "arm64-v8a"), ("name", "unexpected\nOK"), ("packages", "package:org.fidetype.ime"),
])
def test_refuse_wrong_target_before_install(fake, key, value):
    args, replies, calls = fake
    replies[key] = value
    with pytest.raises(ValueError):
        runner.main(args)
    assert all("install" not in c for c in calls)


def test_explicit_selection(fake):
    args, _, calls = fake
    for bad in (args[1:], args + ["--serial", SERIAL], [*args[:2], "physical", *args[3:]]):
        with pytest.raises(SystemExit):
            runner.main(bad)
    assert not calls


@pytest.mark.parametrize("output", ["", "OK (0 tests)\nINSTRUMENTATION_CODE: -1", PASS.replace("CODE: 0", "CODE: -3"),
                                    PASS.replace("OK (1 test)", "OK (0 tests)"), PASS.replace("CODE: -1", "CODE: 0"),
                                    PASS.replace("CODE: 0", "CODE: -4"), PASS.replace("CODE: 0", "CODE: -2"),
                                    PASS.replace("OwnedEditorTest", "OtherTest"), PASS + "\n" + PASS])
def test_reject_false_success(output):
    with pytest.raises(ValueError):
        runner.check_result(output)


def test_failure_preserves_verdict_without_logging_device_text():
    output = PASS.replace("CODE: 0", "CODE: -2") + """
INSTRUMENTATION_STATUS: stack=java.lang.IllegalStateException: private-message
    at org.fidetype.ime.Helper.accept(OwnedEditor.kt:35)
    at org.fidetype.ime.Helper.privateMethod(PrivateFile.kt:36)
"""
    with pytest.raises(ValueError) as exc:
        runner.check_result(output)
    message = str(exc.value)
    assert "status=['1', '-2']" in message and "ok_summary=True" in message
    assert "final=['-1']" in message
    assert "IllegalStateException" in message and "OwnedEditor:35" in message
    assert "private" not in message.lower() and "Helper" not in message
