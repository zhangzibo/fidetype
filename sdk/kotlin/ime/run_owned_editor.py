"""Explicit local run on one disposable Android emulator. No IME selection."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
APP = "org.fidetype.ime"
CLASS = APP + ".OwnedEditorTest"
METHOD = "privateCommandEditsOnlyTheArmedField"
RUNNER = APP + ".test/androidx.test.runner.AndroidJUnitRunner"


def run(*args):
    return subprocess.run(args, check=True, timeout=120, capture_output=True, text=True).stdout.strip()


def target(serial, avd, abi, previous=None):
    lines = run("adb", "devices", "-l").splitlines()
    if len(lines) != 2 or lines[0] != "List of devices attached":
        raise ValueError("connect only the dedicated emulator")
    fields = lines[1].split()
    ids = [s for s in fields if s.startswith("transport_id:")]
    if (fields[:2] != [serial, "device"] or len(ids) != 1
            or not re.fullmatch(r"transport_id:[1-9][0-9]*", ids[0])):
        raise ValueError("expected one online emulator with a unique transport ID")
    adb = ("adb", "-t", ids[0].split(":")[1])
    if previous is not None and adb != previous[0]:
        raise ValueError("emulator transport changed")
    for key, expected in (("ro.boot.qemu", "1"), ("ro.build.version.sdk", "34"),
                          ("ro.product.cpu.abi", abi), ("sys.boot_completed", "1")):
        if run(*adb, "shell", "getprop", key) != expected:
            raise ValueError(f"unexpected emulator property {key}")
    if run("adb", "-s", serial, "emu", "avd", "name").splitlines() not in ([avd], [avd, "OK"]):
        raise ValueError("unexpected AVD name")
    boot = run(*adb, "shell", "cat", "/proc/sys/kernel/random/boot_id")
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot):
        raise ValueError("cannot verify emulator boot ID")
    if previous is not None and boot != previous[1]:
        raise ValueError("emulator boot changed")
    return adb, boot


def _failure_summary(output):
    # Never log assertion messages, editor contents, file paths or raw device output.
    codes = re.findall(r"^INSTRUMENTATION_STATUS_CODE: (-?[0-9]{1,3})$", output, re.M)
    final = re.findall(r"^INSTRUMENTATION_CODE: (-?[0-9]{1,3})$", output, re.M)
    frames = re.findall(
        r"^\s*at org\.fidetype\.[^\s(]+\((OwnedEditorTest|OwnedEditor|CollectorIme|CommitStream|DecisionTracker)\.kt:([0-9]{1,5})\)$",
        output, re.M)
    classes = re.findall(
        r"\b(AssertionError|ComparisonFailure|NullPointerException|UnsatisfiedLinkError|NoClassDefFoundError|"
        r"SecurityException|IllegalStateException|IllegalArgumentException|ExceptionInInitializerError|"
        r"PatternSyntaxException|ExecutionException|ClassNotFoundException|NoSuchMethodError|"
        r"VerifyError|RuntimeException)\b", output)
    sites = [f"{name}:{line}" for name, line in dict.fromkeys(frames)]
    return (f"status={codes[:6]} final={final[:2]} ok_summary={'OK (1 test)' in output.splitlines()} "
            f"errors={sorted(set(classes))} sites={sites[:8]}")


def check_result(output):
    # AndroidJUnitRunner emits a start and a finish bundle even for ignored tests.
    expected = {"class": CLASS, "test": METHOD, "numtests": "1", "current": "1"}
    bundle = {}
    statuses = []
    for line in output.splitlines():
        if line.startswith("INSTRUMENTATION_STATUS: "):
            key, _, value = line.removeprefix("INSTRUMENTATION_STATUS: ").partition("=")
            if key in expected:
                if key in bundle:
                    raise ValueError("duplicate instrumentation field")
                bundle[key] = value
        elif line.startswith("INSTRUMENTATION_STATUS_CODE:"):
            if bundle != expected:
                raise ValueError("unexpected instrumentation test")
            statuses.append(line.split(":", 1)[1].strip())
            bundle = {}
    lines = output.splitlines()
    if (bundle or statuses != ["1", "0"] or lines.count("OK (1 test)") != 1
            or [s for s in lines if s.startswith("INSTRUMENTATION_CODE:")] != ["INSTRUMENTATION_CODE: -1"]
            or any(s.startswith(("INSTRUMENTATION_FAILED", "INSTRUMENTATION_ABORTED", "FAILURES!!!")) for s in lines)):
        raise ValueError("expected exactly one successful OwnedEditorTest, " + _failure_summary(output))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--disposable-emulator", action="store_true", required=True)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--avd", required=True)
    parser.add_argument("--abi", choices=("x86_64", "arm64-v8a"), required=True)
    parser.add_argument("--jni", type=Path, required=True)
    argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(argv)
    options = [arg.partition("=")[0] for arg in argv if arg.startswith("--")]
    if len(set(options)) != len(options):
        parser.error("supply each option only once")
    if not re.fullmatch(r"emulator-[0-9]+", args.serial) or not re.fullmatch(r"[A-Za-z0-9_.-]+", args.avd):
        parser.error("supply an emulator serial and exact AVD name")
    if (os.environ.get("ANDROID_SERIAL", args.serial) != args.serial
            or any(os.environ.get(k) for k in ("ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS",
                                               "ANDROID_ADB_SERVER_PORT", "ANDROID_TRANSPORT_ID"))):
        parser.error("clear conflicting device or ADB server overrides")
    jni = args.jni.resolve()
    if not (jni / args.abi / "libfidetype_c.so").is_file():
        parser.error("missing native core for the requested ABI")
    selection = (args.serial, args.avd, args.abi)
    original = target(*selection)
    adb, _ = original

    def mutate(*command):
        target(*selection, previous=original)
        try:
            return run(*adb, *command)
        finally:
            target(*selection, previous=original)

    subprocess.run(["gradle", "--offline", "--no-daemon", "-Pandroid.builder.sdkDownload=false",
                    f"-PfidetypeAbi={args.abi}", f"-PfidetypeJniLibs={jni}",
                    "assembleDebug", "assembleDebugAndroidTest"], cwd=ROOT, timeout=600, check=True)
    apks = []
    for variant in ("debug", "androidTest/debug"):
        files = list((ROOT / "build/outputs/apk" / variant).glob("*.apk"))
        if len(files) != 1:
            raise ValueError(f"expected one {variant} APK")
        apks.append(files[0])
    target(*selection, previous=original)
    if run(*adb, "shell", "pm", "list", "packages", APP):
        raise ValueError("use a clean emulator without existing IME packages")
    for apk in apks:
        if mutate("install", "-t", str(apk)).splitlines()[-1:] != ["Success"]:
            raise ValueError("APK installation failed")
    check_result(mutate("shell", "am", "instrument", "-w", "-r", "-e", "class",
                        f"{CLASS}#{METHOD}", RUNNER))
    print("OwnedEditorTest passed (one process-owned field)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc)) from None
