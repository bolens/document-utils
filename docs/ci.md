# Continuous integration

[Documentation](README.md)

CI runs on Woodpecker only, from [.woodpecker.yml](../.woodpecker.yml). There are no
GitHub Actions workflows. The pipeline uses the same labels (`linux/amd64`, Docker
backend), digest-pinned clone plugin, and trigger rules as the sibling suites: pushes
to `main`, pull requests, and manual runs.

| Step | Image | Purpose |
|---|---|---|
| `test-python-3-11` | `python:3.11-slim-trixie` (digest-pinned) | `make check test-all` with every backend installed |
| `test-python-3-14` | `python:3.14-slim-trixie` (digest-pinned) | same, on the newest supported Python |

Each step installs qpdf, Ghostscript with URW base fonts, Poppler utilities,
LibreOffice Writer (no GUI), DejaVu fonts, ShellCheck, Git, and Make, then runs
[scripts/ci/check-python.sh](../scripts/ci/check-python.sh). The script verifies the
interpreter version and fails with exit code 2 if any backend is missing, before
tests start. It also sets `DOCUMENT_UTILS_REQUIRE_BACKENDS=1`, which turns any
remaining backend skip into a test failure. Local runs without that variable skip
backend tests visibly instead.

`make check` rejects CI images that are not pinned by `sha256` digest and rejects a
`.github/workflows` directory.

## Deliberately omitted

The sibling repositories run two more Woodpecker steps that are not adapted here:

- **development-environment** runs `devenv test` through Nix. This repository has no
  `devenv.nix`, so there is nothing to test.
- **source-and-workflow-policy** fetches shared lint tooling, actionlint, and zizmor
  for GitHub workflow policy. Without GitHub workflows, the workflow linters have
  nothing to check, and the shared source linter needs network access to a pinned
  external repository.

Docker image publishing, Pages deployment, Dependabot, and other GitHub automation are
also not configured.
