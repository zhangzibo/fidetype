# Verify the pull request build

Use the installer workflow run for the exact pull request head. Check that its event is `pull_request`. A manual dispatch does not test this path.

1. Require successful build, silent install, smoke test, uninstall and user PATH checks.
2. Require the installer upload and digest steps to show `skipped`.
3. Confirm the run has no installer artifact. A missing artifact after a failed or cancelled job does not count.

Record the run URL and head SHA. Do not use the test installer for distribution.
