# Versioning and deprecation

What a Fidetype version number promises, and how a public name is deprecated and removed in the 0.x releases.

**Status:** Alpha ([status levels](glossary.md#status-levels)). This policy applies to the Python package `fidetype`, the TypeScript SDK `@fidetype/sdk` and the Rust crate `fidetype`.

All three packages are at 0.x today. [Semantic Versioning](https://semver.org/) calls 0.x "initial development": anything can change. This page makes a smaller, written promise for 0.x. A public name does not disappear without a warning first.

The NTS format has its own versioning rules. They are in [spec section 11](../spec/nts-1.0-rc4.md#11-versioning-and-extension-rules), and this page does not change them.

## 1. What is public

| Public | Not public |
|---|---|
| Names in `fidetype.__all__`, and names in the `__all__` of a documented sub-package (for example `fidetype.trust`, `fidetype.collector`, `fidetype.benchmark`) | Names that start with `_`, and modules that a page calls internal |
| The exports of `@fidetype/sdk` (its `dist/*.d.ts` type declarations) | Files under `scripts/`, tests and test helpers |
| The `pub` items of the `fidetype` crate | Items marked `#[doc(hidden)]` |
| The command-line tools (`fidetype`, `fidetype-collector`, `nts-conform`, `fidetype-ts`, `fidetype-rs`), their commands and options | The research code in `experiments/` and the scripts in `tools/` |
| The documented configuration keys (for example of the [Collector](collector.md)) and HTTP endpoints (for example of the [typing page](typing-ui.md)) | The text of log lines and error messages |

File formats with a schema id (for example a saved guard file, a benchmark submission) change only with a new schema id. The page of each format states the rule.

## 2. Version numbers

Each SDK has its own version. The full table is in [RELEASING.md section 1.1](RELEASING.md#11-semantic-versioning-per-sdk). In short:

| Phase | Breaking change | New feature | Bug fix |
|---|---|---|---|
| **0.x** (now) | minor release (0.2.0 → 0.3.0), after the deprecation period of section 3 | minor release | patch release |
| **1.0 and later** | major release only, after the Stable window of section 6 | minor release | patch release |

In 0.x, pin the minor version: `fidetype~=0.2.0` (pip), `"@fidetype/sdk": "~0.2.0"` (npm), `fidetype = "0.2"` (Cargo).

## 3. The deprecation rule for 0.x

**Rule D1. A deprecated public name keeps working, with a warning, for at least one minor release before it is removed.**

- Let 0.N.0 be the first minor release that ships the warning. The name can go away in 0.(N+1).0 at the earliest.
- A deprecation that first ships in a patch release 0.N.p (p > 0) counts from the next minor release. So the name can go away in 0.(N+2).0 at the earliest.
- A pre-release (for example `0.3.0rc1`) does not count as a release here.

| Warning first in | Removal at the earliest |
|---|---|
| 0.2.0 | 0.3.0 |
| 0.2.3 | 0.4.0 |
| 0.3.0rc1, then 0.3.0 | 0.4.0 |

**Rule D2. The old name and the new name work side by side.** During the deprecation period the old name gives the same result as before. When a behaviour changes (not only a name), the old behaviour stays available where this is practical, for example as an option with the old default.

**Rule D3. The warning names the replacement and the earliest removal.** For example: `decode(path) is deprecated since 0.1.0 and will be removed in 0.2.0 at the earliest; use decode_file(path) instead.`

## 4. How to mark a deprecation

| Surface | Mark |
|---|---|
| Python | `warnings.warn(message, DeprecationWarning, stacklevel=2)` at each call. Or use the helper `fidetype.utils.deprecation` (section 7). Python hides `DeprecationWarning` by default outside `__main__` and test runners ([PEP 565](https://peps.python.org/pep-0565/)): run `python -W default::DeprecationWarning` or your tests to see the warnings |
| Rust | `#[deprecated(since = "0.2.0", note = "use new_name; removal in 0.3.0 at the earliest")]`. The compiler warns at each use |
| TypeScript | A JSDoc tag in the declaration: `/** @deprecated Since 0.2.0. Use newName. Removal in 0.3.0 at the earliest. */`. Editors and `tsc` tooling show it at each use |
| Command-line option or command | It still works, and it writes one warning line to standard error |
| Configuration key, HTTP endpoint | It still works, and the tool writes one warning line to its log at start or at the first use |
| Documentation | The page of the name says "Deprecated", names the replacement and links to the changelog entry |

A test must check that a deprecated name still works and that it gives the warning.

## 5. Changelog entries

Each package has its own changelog ([Python](../CHANGELOG.md), [TypeScript](../sdk/typescript/CHANGELOG.md), [Rust](../sdk/rust/CHANGELOG.md)). The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

**When a name is deprecated**, add an entry in the section `### Deprecated`. The entry gives:

1. the old name and the new name;
2. the version that first gives the warning (the release of the entry), and the earliest removal version (rule D1);
3. a migration note: what to change in your code, best as a short before / after example.

**When a name is removed or a public behaviour breaks**, start the entry with **Breaking (0.x):**. Put it in the section that fits (`### Removed`, `### Changed` or `### Fixed`). The entry says:

1. what breaks, and who is affected;
2. how to migrate (the replacement, or the option that keeps the old behaviour);
3. for a removal: the release that deprecated the name.

**Exceptions.** Some changes cannot wait for a deprecation period. Examples: a security problem, a bug that lets the trust layer commit text that its stated bound does not allow, or a verdict that breaks a rule of the spec. Such a change can ship in the next minor release without a warning first. It is still a **Breaking (0.x):** entry. The entry also says why a deprecation period was not possible. A change in a verdict on a golden vector follows [RELEASING.md section 1.1](RELEASING.md#11-semantic-versioning-per-sdk).

## 6. Later: the Stable rule

The rule of section 3 is the 0.x minimum. A component that reaches **Stable** (version 1.0 or later) has a longer window (check `stable.deprecation-window` in [maturity levels](maturity-levels.md#5-stable-ready-for-research-and-products)):

- A deprecated name keeps working for at least **12 months** and at least **two minor releases**, whichever is later.
- It is removed only in a new major version ([SemVer](https://semver.org/) rule 8).
- Deprecated Stable parts of the spec and of the public API stay at least 12 months ([governance](../GOVERNANCE.md#5-stability-levels), [spec section 11.1](../spec/nts-1.0-rc4.md#111-semantic-versioning)).

## 7. Python helper

`fidetype.utils.deprecation` gives the warning of section 4 in one line:

```python
from fidetype.utils.deprecation import deprecated, warn_deprecated

@deprecated(since="0.2.0", replacement="new_function()")
def old_function(x):
    return new_function(x)

def decode(self, data):
    if isinstance(data, str):
        warn_deprecated("decode(path)", since="0.1.0", replacement="decode_file(path)")
        return self.decode_file(data)
    ...
```

Both give a `DeprecationWarning` with the text of rule D3. `earliest_removal("0.2.3")` gives `"0.4.0"` (rule D1).

## 8. Where these rules come from

| Source | What we take from it |
|---|---|
| [Python deprecation policy (PEP 387)](https://peps.python.org/pep-0387/) | A warning before a removal, a changelog entry, and an exception path for urgent changes. PEP 387 asks for two minor releases. Our 0.x rule asks for one, because SemVer 0.x is initial development. Our Stable rule asks for two |
| [OpenTelemetry versioning and stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/) | A stable API keeps working in every later minor version of the same major version. A deprecated name stays until the next major version |
| [OpenTelemetry maturity levels](https://opentelemetry.io/docs/specs/otel/maturity-levels/) | Deprecated parts stay for at least two minor releases or six months, whichever is later (our Stable rule uses 12 months) |
| [Semantic Versioning 2.0.0](https://semver.org/) | 0.y.z is initial development. From 1.0.0, a breaking change needs a new major version |
| [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) | The `Deprecated` and `Removed` sections |

## See also

- [Releasing the SDKs](RELEASING.md): version numbers and the release checklist (maintainers).
- [Maturity levels](maturity-levels.md): the checks `beta.deprecation` and `stable.deprecation-window`.
- [Governance](../GOVERNANCE.md#5-stability-levels): stability levels of the spec and the public API.
