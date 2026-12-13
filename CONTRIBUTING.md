# Contributing

[Documentation](docs/README.md)

Keep commands focused and tool directories thin. Add catalog entries in `lib/catalog.json` and domain behavior in `lib/domain.py`. Shared CLI and file handling live in `lib/core.py`. Run `make generate` after catalog or help changes.

Add fixture-based coverage for observable behavior and failure cases. Generate fixtures inside tests; do not commit binary documents. Run `make check test-all` before opening a pull request. Report dependency skips. Never use a personal document collection as test data.

Explain what changed, why, and which tests ran in pull requests. Keep output verification, source retention, offline defaults, and filename handling intact.

Enable the repository hook with `make install-hooks`; it runs `make check` before each commit.

## Secrets

The tools need no credentials, and CI is credential-free. If a change ever needs
a secret, store it in the `document-utils` Infisical project linked by
[`.infisical.yaml`](.infisical.yaml) and read it from the environment with
`infisical run --env=dev -- COMMAND`. Never commit secret values or put them in
`config.json`.
