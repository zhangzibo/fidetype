"""Build a thin Kotlin/JVM library and its Maven descriptor in a fresh TEMP repository."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile


SDK = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kotlinc", required=True, type=Path)
    parser.add_argument("--stdlib", required=True, type=Path)
    parser.add_argument("--jna", required=True, type=Path)
    args = parser.parse_args()
    pom = SDK / "package.pom"
    project = ET.parse(pom).getroot()
    dependencies = [args.stdlib.resolve(), args.jna.resolve()]
    for jar, dep in zip(dependencies, project.findall("{*}dependencies/{*}dependency"), strict=True):
        filename = f"{dep.findtext('{*}artifactId')}-{dep.findtext('{*}version')}.jar"
        if jar.name != filename or not jar.is_file():
            parser.error(f"expected a local {filename}")
    group = project.findtext("{*}groupId").split(".")
    artifact = project.findtext("{*}artifactId")
    version = project.findtext("{*}version")
    with tempfile.TemporaryDirectory(prefix="fidetype-kotlin-build-") as temp:
        jar = Path(temp) / f"{artifact}-{version}.jar"
        subprocess.run([args.kotlinc.resolve(), "-no-reflect", "-no-stdlib", "-jvm-target", "1.8",
                        "-classpath", os.pathsep.join(map(str, dependencies)), "-d", jar,
                        *sorted((SDK / "src").glob("*.kt"))], check=True)
        with ZipFile(jar, "a") as archive:
            archive.write(SDK.parents[1] / "LICENSE", "META-INF/LICENSE")
        repo = Path(tempfile.mkdtemp(prefix="fidetype-kotlin-maven-"))
        dest = repo.joinpath(*group, artifact, version)
        dest.mkdir(parents=True)
        shutil.copyfile(pom, dest / jar.with_suffix(".pom").name)
        shutil.move(jar, dest / jar.name)
    print(repo)


if __name__ == "__main__":
    main()
