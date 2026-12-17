# Offline SDK package audit

Use [audit_local.py](audit_local.py) on trusted local build outputs from
the same checkout. It reads files in place, prints a JSON inventory with
SHA-256 digests and lists omitted inputs under `unchecked`. It does not
build, extract, install, execute or publish a package. It needs Python
3.12 or later and the standard library.

## Inputs

Pass any combination of the four options. For a complete inventory, pass
all four and check that `unchecked` is empty. A missing or invalid requested
artifact fails the command. An empty argument list also fails.

| Option | Path to supply | Checks |
|---|---|---|
| `--vcpkg` | Installed [Linux x64 triplet prefix](../../sdk/c/packaging/check_local_package.py), ending in `installed/x64-linux` | Both headers, copyright, static archive and shared object signatures, pkg-config name/version, CMake targets and version under `share/fidetype` |
| `--conan` | Installed Linux x64 package folder for the [Conan recipe](../../sdk/c/packaging/conanfile.py) | Same checks with `licenses/LICENSE` and `lib/cmake/fidetype` |
| `--maven` | Local repository root printed by [package_jvm.py](../../sdk/kotlin/package_jvm.py) | Maven coordinates, descriptor including dependency pins against the checkout, JVM 8 class headers, required entry points, license and thin JAR layout |
| `--nuget` | [Managed package](../../sdk/csharp/src/Fidetype.csproj) file `Fidetype.0.1.0-local.nupkg` | Package identity, version, license, readme, assembly prefix and target directory, package metadata files, no extra payload or declared dependencies |

For example, given this local folder layout, run from the checkout root.
The Windows command can inspect copied Linux artifacts without loading them.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
.venv\Scripts\python.exe -I -B tools/packaging/audit_local.py --vcpkg "build outputs/installed/x64-linux" --conan "build outputs/conan-prefix" --maven "build outputs/maven" --nuget "build outputs/Fidetype.0.1.0-local.nupkg"
```

The existing C and .NET consumer checks use temporary build directories.
Use retained copies if available. The audit does not search caches or
recover deleted outputs. C checks target the two current Linux CI layouts.
They inspect required files only. The managed packages use the C version
with the local preview suffix. Both archives must fit within 16 MiB each
uncompressed for this check of small, thin packages. ZIP directory
entries must be empty. CMake checks look for the generated one-line
target declarations outside comments and string arguments. They do
not execute CMake or evaluate conditional branches.

Digests identify the files inspected. They do not authenticate a build.
The checks do not resolve CMake targets, parse full binaries, establish ABI
compatibility or test runtime behavior. Keep the [installed consumer
checks](../../docs/RELEASING.md) for those tasks. Both managed SDKs still
need the matching native shared library.

## Acceptance boundary

The [original tracker](https://github.com/zhangzibo/fidetype/blob/3601e73f/wiki/progress/tracker.json)
assigns packaging and release CI code to P2-06. It assigns accounts and
publish tokens to the owner under P2-07. The first release covered Python,
TypeScript and Rust. That account decision grants no authority for the
additional registries.

The [roadmap](../../wiki/questions/roadmap-standard.md) records hosted
local consumer passes for C (49686313744), NuGet (49680905653) and Maven
(49706552207). The [manual release workflow](../../.github/workflows/release.yml)
still targets only the first three SDKs. The separate [candidate workflow](../../.github/workflows/sdk-candidates.yml)
prepares the four other packages for review. Registry publication and
compatibility-matrix entries remain broader SDK phase exit requirements.

## Four-manager candidate

[candidate.py](candidate.py) uses only the standard library for preflight
and offline verification. See [release instructions](../../docs/RELEASING.md#review-a-four-manager-candidate)
for the approval boundary and digest check. Use the same full checkout
with Git available and a writable system temporary directory outside it.
Verification regenerates the two recipe archives from local Git objects
and checks the managed package layouts without running packaged code.

The build mode is for the trusted Linux x64 job. It requires the workflow's
fresh external scratch directory, prepared toolchains, dependency feeds
and matching native library. It runs the installed C consumer once per
manager and compares the tested source and recipe bytes with a fresh
stage. The vcpkg ZIP contains the overlay port and the Conan ZIP contains
the local recipe. Both include the staged sibling crates and Cargo lock.
The job keeps the .NET consumer's tested feed package and the exact JAR
and POM used by the offline Gradle consumer. It copies only these five
payloads. It checks the final inventory again before upload. The two C
deliverables are source recipes. The installed build trees stay temporary.
The package audit above remains available for inspecting those trees.

Tool preparation uses the network on hosted CI. The managed SDKs retain
their preview versions. This job does not sign packages, submit ports,
create accounts or authorize publication.

## Generated checks

With the CPU masks above, run
`.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider tools/packaging`.
The workflow test uses PyYAML. The candidate tests stage committed C
sources under TEMP and use test doubles for the build tools.
The fixtures use inert binary prefixes, generated archives and checked-in
text. A passing test run makes no claim about an actual release build.
