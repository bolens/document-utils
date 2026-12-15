# Continuous integration

[Documentation](README.md)

CI runs on Woodpecker only, from the [.woodpecker](../.woodpecker/) directory. The
only GitHub Actions workflow, [pr-labeler.yml](../.github/workflows/pr-labeler.yml),
labels same-repository pull requests by changed area from `.github/labeler.yml`;
it runs no checks. The layout matches the sibling suites:

- [woodpecker.yml](../.woodpecker/woodpecker.yml) is the Linux gate. Its file name
  keeps the protected status `ci/woodpecker/pr/woodpecker`. It uses the same labels
  (`linux/amd64`, Docker backend), digest-pinned clone plugin, and trigger rules as
  the sibling suites: pushes to `main`, pull requests, manual runs, and cron runs.
- [windows.yml](../.woodpecker/windows.yml) checks that a Windows/NTFS clone
  reproduces the committed tree byte-for-byte with LF working files. It runs on a
  local-backend `windows/amd64` agent for pushes to `main`, pull requests, and
  manual runs.
- [macos.yml](../.woodpecker/macos.yml) runs the same checkout check on a
  local-backend `darwin/amd64` agent, only from the `os-checks` cron or a manual run
  with `UTILS_OS_CHECKS=1` (or `macos`).

Neither checkout check runs the tools or tests; the product targets GNU/Linux only.
Both files are kept identical to the sibling suites' copies.

The Linux gate runs these steps:

| Step | Image | Purpose |
|---|---|---|
| `test-python-3-11` | `python:3.11-slim-trixie` (digest-pinned) | `make check test-all` with every backend installed |
| `test-python-3-15` | `python:3.15-slim-trixie` (digest-pinned) | same, on the newest supported Python |

Each step installs qpdf, Ghostscript with URW base fonts, Poppler utilities,
LibreOffice Writer (no GUI), DejaVu fonts, ShellCheck, Git, and Make, then runs
[scripts/ci/check-python.sh](../scripts/ci/check-python.sh). The script verifies the
interpreter version and fails with exit code 2 if any backend is missing, before
tests start. It also sets `DOCUMENT_UTILS_REQUIRE_BACKENDS=1`, which turns any
remaining backend skip into a test failure. Local runs without that variable skip
backend tests visibly instead.

`make check` requires `.woodpecker/woodpecker.yml`, rejects a root
`.woodpecker.yml`, rejects Docker-backend CI images that are not pinned by `sha256`
digest, and rejects any GitHub Actions workflow other than `pr-labeler.yml`.
Local-backend pipelines name the agent shell in `image:`, so they have no container
image to pin.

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
