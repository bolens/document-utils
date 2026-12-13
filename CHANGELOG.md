# Changelog

## Unreleased

- CI: the newest-Python lane moves from 3.14 to 3.15; the 3.11 lane, 3.15 lane,
  and Git clone plugin (2.11.0 to 2.12.1) use current image digests. Pipelines
  now live in `.woodpecker/`, with Windows and macOS checkout-integrity checks and
  cron triggers matching the sibling suites.

## 0.1.0

Initial document-preservation suite: 13 catalog commands for document summaries,
SHA-256 manifests, PDF structure checks, metadata and font audits, text-encoding
audits, EPUB container verification, office-to-PDF and PDF/A-2b conversion, PDF
merge and split, and UTF-8 text normalization. Includes source retention,
verified no-clobber publication, batch processing, JSON reports, fixture tests,
a generated static command index, and Woodpecker CI for Python 3.11 and 3.14.
