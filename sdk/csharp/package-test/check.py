"""Pack the managed SDK and run a fresh .NET 8 consumer against a local feed."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile


SDK = Path(__file__).resolve().parents[1]
ASSEMBLY = "lib/netstandard2.0/Fidetype.dll"
NATIVE_NAME = {"win32": "fidetype_c.dll", "linux": "libfidetype_c.so",
               "darwin": "libfidetype_c.dylib"}.get(sys.platform)


def check_package(package):
    with ZipFile(package) as archive:
        # NuGet adds an OPC relationship, content types and a core-properties file.
        payload = [p for p in archive.namelist() if p not in ("_rels/.rels", "[Content_Types].xml")
                   and not (Path(p).parent.as_posix() == "package/services/metadata/core-properties"
                            and p.endswith(".psmdcp"))]
        if sorted(payload) != sorted([ASSEMBLY, "Fidetype.nuspec", "README.md"]):
            raise ValueError("Unexpected package contents")
        return archive.read(ASSEMBLY)


def check_native(dotnet, output, work, native, env):
    if native.name != NATIVE_NAME:
        raise ValueError(f"Expected {NATIVE_NAME} for this host")
    staged = output / native.name
    shutil.copy2(native, staged)
    app = output / "Consumer.dll"
    subprocess.run([dotnet, app, staged], cwd=work, env=env, check=True)

    # Leave the working library beside the app during the invalid-file probe.
    bad = work / "invalid-native" / native.name
    bad.parent.mkdir()
    bad.write_bytes(b"invalid native library")
    probe = subprocess.run([dotnet, app, bad], cwd=work, env=env)
    if probe.returncode != 3:
        raise ValueError("Expected the consumer to reject the invalid native library at load time")


def check(dotnet, work, native, dependencies):
    producer = work / "producer"
    project = producer / "src/Fidetype.csproj"
    project.parent.mkdir(parents=True)
    for source in [SDK / "src/Fidetype.csproj", *(SDK / "src").glob("*.cs")]:
        shutil.copy2(source, project.parent)
    shutil.copy2(SDK / "PACKAGE.md", producer)
    version = ET.parse(project).findtext(".//Version")
    feed = work / "feed"
    feed.mkdir()
    config = work / "NuGet.Config"
    config.write_text("<configuration><packageSources><clear/></packageSources>"
                      "<fallbackPackageFolders><clear/></fallbackPackageFolders></configuration>")
    env = dict(os.environ, DOTNET_CLI_HOME=str(work / "home"), DOTNET_NOLOGO="1",
               DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
               NUGET_HTTP_CACHE_PATH=str(work / "http"), NUGET_PACKAGES=str(work / "build-cache"))

    def run(*args):
        subprocess.run([dotnet, *args], cwd=work, env=env, check=True)

    def restore(proj, local_source):
        run("restore", proj, "--configfile", config, "--source", local_source, "-p:NuGetAudit=false")

    restore(project, dependencies or feed)
    run("pack", project, "-c", "Release", "--no-restore", "--output", feed, "-p:UseSharedCompilation=false")
    package = feed / f"Fidetype.{version}.nupkg"
    dll = check_package(package)

    consumer = work / "consumer"
    consumer.mkdir()
    app = consumer / "Consumer.csproj"
    app.write_text(f'''<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
      <TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType><UseAppHost>false</UseAppHost>
      </PropertyGroup><ItemGroup><PackageReference Include="Fidetype" Version="[{version}]" />
      </ItemGroup></Project>''', encoding="utf-8")
    shutil.copy2(SDK / "package-test/Program.cs", consumer)
    env["NUGET_PACKAGES"] = str(work / "consume-cache")
    restore(app, feed)
    run("build", app, "-c", "Release", "--no-restore", "-p:UseSharedCompilation=false")
    output = consumer / "bin/Release/net8.0"
    if (output / "Fidetype.dll").read_bytes() != dll:
        raise ValueError("Consumer assembly differs from the packed assembly")
    check_native(dotnet, output, work, native, env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True, help="Matching shared library for this process")
    parser.add_argument("--dependency-feed", type=Path, help="Local feed with the build-time targeting packages")
    args = parser.parse_args()
    if not args.native.is_file() or args.native.name != NATIVE_NAME:
        parser.error(f"supply the host's matching fidetype_c shared library ({NATIVE_NAME})")
    if args.dependency_feed and not args.dependency_feed.is_dir():
        parser.error("supply a local directory for the build-time feed")
    dotnet = shutil.which("dotnet")
    if not dotnet or not subprocess.check_output([dotnet, "--list-sdks"]).strip():
        parser.exit(2, "A .NET SDK with the .NET 8 targeting pack and runtime is required.\n")
    with TemporaryDirectory(prefix="fidetype-pack-") as tmp:
        check(dotnet, Path(tmp), args.native.resolve(), args.dependency_feed and args.dependency_feed.resolve())
