# Tests

`make test` runs shared CLI, discovery, configuration, manifest, and publication tests.
`make test-functional` runs real document operations on generated fixtures.
`make test-all` runs both tiers plus CI-helper, repository-check, and renamed-checkout
tests. Tests use disposable fixtures. CLI subprocesses receive isolated HOME, XDG
config/state/cache/data/runtime paths, and TMPDIR values.

## Fixtures

No binary documents are committed. `tests/test_common.py` builds minimal PDFs from
handwritten bytes with an unembedded Helvetica font. EPUBs are assembled with
`zipfile`, and RTF and text fixtures are literal bytes. Hostile names cover leading
dashes, brackets, `%d`, `$(...)`, newlines, and non-ASCII characters.

## Backend skips

Tests that need qpdf, Ghostscript, Poppler, or LibreOffice use `requires()`. When a
program is missing, the unittest report shows `skipped 'missing dependency: NAME'`.
With `DOCUMENT_UTILS_REQUIRE_BACKENDS=1`, as CI sets it, those tests fail instead.
Pure-Python text and EPUB tests and all shared tests always run.

## Coverage map

- Shared: help for every tool, wrappers, hostile names, extension summaries, excludes,
  manifest round trips and malformed manifests, config validation, symlink refusal
  for inputs, configs, manifests, reports, and output parents, bounded batch
  submission, report logs, dry runs, outputs inside input roots, and exit code 2 for
  missing backends.
- Publication: existing destinations, writer failure, missing output, rejected
  verification, link failure, races, concurrent publishers, and directory
  no-clobber rename.
- Text: clean files, BOM/NUL/mixed endings, invalid UTF-8 offsets including chunk
  boundaries, UTF-16, cp1252 and UTF-16 conversion, binary and undecodable refusal.
- EPUB: valid package, compressed or misplaced `mimetype`, missing container or
  manifest items, unsafe member names, XML entities, malformed XML, CRC corruption,
  and mixed batches with one and two workers.
- PDF: structure checks, PostScript and truncated inputs, metadata, unembedded fonts,
  split and merge order, PDF/A identification, font embedding, page counts, and
  refusal of non-PDF input before Ghostscript runs.
- Office: RTF conversion and signature refusal for fake DOCX/ODT/DOC/RTF files.
