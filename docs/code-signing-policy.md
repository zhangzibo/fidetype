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
| Python, npm and Rust packages | No code signing. The package registries publish them from the GitHub release workflow |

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
2. Signed release files come only from the GitHub Actions release workflow of this repository. The workflow builds them from a tagged commit of the public source.
3. The approver approves each signing request by hand. Nothing is signed without this approval.
4. Nobody signs a file that was built on a personal computer.
5. The project signs no file that contains code from another project in a changed form.
6. The release page states the SHA-256 of each signed file.

## Privacy

The installer sends no data. It does not collect usage data, crash reports or telemetry.

Fidetype runs offline. It does not transfer any information to other networked systems unless you ask for it. Examples of such a request: you download a public dataset, or you start a network stream to your own device.

The installer changes only these things on your computer, and the uninstaller removes them:

- The install folder in your user profile (`%LOCALAPPDATA%\Programs\Fidetype`).
- Start-menu entries for your user account.
- An optional entry in your user `PATH`.

## Report a problem

Report a vulnerability as [SECURITY.md](../SECURITY.md) says. If you think a signed Fidetype file is malicious or was signed by mistake, report it the same way. The project will answer, and it will tell the signing service when the service needs to know.
