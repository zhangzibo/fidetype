# Code signing policy

This page states who may approve a Fidetype release, how release files are built, and what the Windows installer does with your data.

**Status:** The Windows installer is an **unsigned beta preview**. Windows shows an "Unknown publisher" warning before it runs. [Install on Windows](install-windows.md) tells you how to check the file.

## Planned signing

**Planned, not active yet:** free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).

The project plans to apply to the SignPath Foundation programme for open-source projects. This page will say "active" only when the first signed installer is published. Until then, no Fidetype file carries a SignPath signature.

## What the project signs

| File | Signed |
|---|---|
| The Windows installer `fidetype-<version>-windows-x64-setup.exe` | Planned |
| Files that the project does not build: the python.org embeddable Python, numpy and their libraries | No. The installer bundles them unchanged. The build script pins each one by version and SHA-256 |
| Python, npm and Rust packages | No Authenticode signing. The GitHub release workflow publishes them to the registries. npm and PyPI add signed provenance (Sigstore) |

The project signs only files that it builds from its own public source code.

## Roles

| Role | Who | What they do |
|---|---|---|
| Authors | Contributors | Write changes and open pull requests ([CONTRIBUTING.md](../CONTRIBUTING.md)) |
| Reviewers | The maintainers | Review and merge pull requests |
| Approver | The project owner | Approves each signing request and each release |

Today the project owner is the only maintainer, so one person holds all three roles. [GOVERNANCE.md](../GOVERNANCE.md) states how this will change.

## Rules

1. Every maintainer must use multi-factor authentication for GitHub and for the signing service.
2. Signed release files will come only from the GitHub Actions release workflow of this repository. The workflow will build them from a tagged commit of the public source.
3. The approver will approve each signing request by hand. Nothing will be signed without this approval.
4. Nobody will sign a file that was built on a personal computer.
5. The project will sign no file that contains code from another project in a changed form.
6. The release page will state the SHA-256 of each signed file.

Today two workflows build the installer, and both make unsigned previews:

- The workflow [installer](../.github/workflows/installer.yml) builds and tests it on each relevant push to main. Its file is a workflow download, not a release file.
- The workflow [release-installer](../.github/workflows/release-installer.yml) starts when a release tag `py-vX.Y.Z` is pushed. It builds the installer from the tagged commit, checks that the version in the file is the tag version, and attaches the installer and its SHA-256 file to the GitHub release of the tag. It builds only a tag whose commit is on main. It makes only draft releases, and it does not change a release that is already published. The approver publishes each release by hand.

Signing will run in the release-installer workflow. Its signing step is a disabled placeholder today, and the workflow uses no signing secret.

## Privacy

The installer sends no data. It does not collect usage data, crash reports or telemetry.

Fidetype runs offline. It does not transfer any information to other networked systems unless you ask for it. Examples of such a request: you download a public dataset, or you start a network stream to your own device.

The installer changes only these things on your computer, and the uninstaller removes them:

- The install folder (by default `%LOCALAPPDATA%\Programs\Fidetype`). It also holds two small files of the installer: a marker file that identifies the folder as a Fidetype install, and a file that records the state of your user `PATH` before the install.
- Start-menu entries for your user account.
- An entry in Apps and Features (a registry key under your user account).
- An optional entry in your user `PATH`.

## Report a problem

Report a vulnerability as [SECURITY.md](../SECURITY.md) says. If you think a signed Fidetype file is malicious or was signed by mistake, report it the same way. The project will answer, and it will tell the signing service when the service needs to know.
