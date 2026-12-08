"""Build the standalone Android conformance APK in a fresh directory."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import zipfile
from pathlib import Path

from fixtures import stage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
JNA_SHA256 = "4dbeffffa665d97ad5aa7eee297531d3c841a86716ab7f774fd6956422b3cf38"
TARGETS = {"x86_64": "x86_64-linux-android", "arm64-v8a": "aarch64-linux-android"}


def run(*args, env=None):
    subprocess.run([str(arg) for arg in args], env=env, check=True)


def build(args):
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    sdk = Path(os.environ["ANDROID_HOME"])
    tools = sdk / "build-tools/36.0.0"
    android = sdk / "platforms/android-34/android.jar"
    host = {"Linux": "linux-x86_64", "Windows": "windows-x86_64", "Darwin": "darwin-x86_64"}[platform.system()]
    ndk = sdk / "ndk/27.1.12297006/toolchains/llvm/prebuilt" / host / "bin"
    windows = os.name == "nt"
    batch = ".bat" if windows else ""
    target = TARGETS[args.abi]
    linker = ndk / (target + "24-clang" + (".cmd" if windows else ""))
    if not linker.is_file():
        raise FileNotFoundError(linker)
    if hashlib.sha256(args.jna.read_bytes()).hexdigest() != JNA_SHA256:
        raise ValueError("Expected the unmodified JNA 5.17.0 Android AAR")
    cargo_env = {**os.environ, "CARGO_TARGET_" + target.upper().replace("-", "_") + "_LINKER": str(linker)}
    run("cargo", "build", "--locked", "--manifest-path", ROOT / "sdk/c/Cargo.toml",
        "--target", target, "--target-dir", work / "cargo", env=cargo_env)
    native = work / "cargo" / target / "debug/libfidetype_c.so"

    with zipfile.ZipFile(args.jna) as aar:
        classes = Path(aar.extract("classes.jar", work))
        dispatch = Path(aar.extract(f"jni/{args.abi}/libjnidispatch.so", work))
    stage(work / "assets")
    compiled = work / "consumer.jar"
    run(args.kotlinc, "-no-stdlib", "-no-reflect", "-jvm-target", "1.8", "-classpath",
        os.pathsep.join(map(str, [android, classes, args.stdlib])), "-d", compiled,
        HERE.parent / "src/StreamValidator.kt", HERE / "MobileVectors.kt", HERE / "VectorInstrumentation.kt")
    dex = work / "dex"
    dex.mkdir()
    run(tools / ("d8" + batch), "--min-api", "24", "--lib", android, "--output", dex,
        compiled, classes, args.stdlib)

    apk = work / "unsigned.apk"
    run(tools / "aapt2", "link", "-I", android, "--manifest", HERE / "AndroidManifest.xml",
        "-A", work / "assets", "-o", apk)
    with zipfile.ZipFile(apk, "a", compression=zipfile.ZIP_DEFLATED) as bundle:
        for item in sorted(dex.glob("*.dex")):
            bundle.write(item, item.name)
        for library in [native, dispatch]:
            bundle.write(library, f"lib/{args.abi}/{library.name}")
    aligned = work / "aligned.apk"
    run(tools / "zipalign", "4", apk, aligned)
    # Disposable debug signature for installation on this test emulator only.
    key = work / "test.p12"
    run("keytool", "-genkeypair", "-alias", "test", "-keyalg", "RSA", "-keysize", "2048",
        "-validity", "2", "-dname", "CN=Disposable Test", "-keystore", key,
        "-storetype", "PKCS12", "-storepass", "android", "-keypass", "android")
    signed = work / "mobile-check.apk"
    signer = tools / ("apksigner" + batch)
    run(signer, "sign", "--ks", key, "--ks-pass", "pass:android", "--out", signed, aligned)
    run(signer, "verify", signed)
    print(signed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abi", choices=TARGETS, default="x86_64")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--jna", type=Path, required=True, help="JNA 5.17.0 .aar")
    parser.add_argument("--stdlib", type=Path, required=True, help="Kotlin compiler's kotlin-stdlib.jar")
    parser.add_argument("--kotlinc", default=shutil.which("kotlinc"))
    options = parser.parse_args()
    if not options.kotlinc:
        parser.error("kotlinc must be on PATH or provided with --kotlinc")
    build(options)
