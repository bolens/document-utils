# Architecture

[Documentation](README.md)

`bin/document-utils` dispatches to `lib/core.py`. Per-tool Bash scripts and Makefiles
under `conversion/` and `util/<category>/` are generated from `lib/catalog.json` and only
`exec` the dispatcher. The catalog owns names, descriptions, categories, extensions,
output suffixes, and operation types.

The shared core parses flags and JSON config, discovers regular files, plans
destinations, rejects collisions, and submits work to a bounded thread pool with at
most two outstanding operations per worker. Library operations (`document-summary`,
`hash-manifest`, `hash-verify`) run in the core and aggregate the whole input set.
Per-file operations live in `lib/domain.py`: read-only operations return structured
records, and writers create temporary output, verify it, and call no-clobber
publication.

## Publication

- `publish()` writes a single file in a temporary directory beside the destination,
  runs the verifier, fsyncs, and links it into place. `link()` fails if another
  writer created the destination first.
- `publish_tree()` stages a directory (used by `pdf-split`), verifies it, and
  renames it with Linux `renameat2(RENAME_NOREPLACE)`.
- `pdf-merge` is the only many-to-one operation. The core handles it separately so
  inputs keep argument order and the single result is reported once.

## Backend boundaries

External programs receive argument arrays and never a shell. Discovered paths are
absolute, so they cannot be mistaken for options. Ghostscript and LibreOffice also
reinterpret file names, so those inputs are copied to fixed staged names first.

| Operation | Pre-check | Backend | Output verification |
|---|---|---|---|
| `pdf-verify`, `pdf-merge`, `pdf-split` | `%PDF-` header | qpdf | `qpdf --check` and page counts |
| `pdf-info`, `pdf-fonts` | `%PDF-` header | Poppler | parsed output |
| `pdf-to-pdfa` | header and `qpdf --check` | Ghostscript | `qpdf --check`, page count, PDF/A-2 identification, output intent |
| `office-to-pdf` | container signature | LibreOffice | `qpdf --check`, at least one page |
| `text-encoding-audit`, `text-to-utf8` | none | Python | UTF-8 round trip |
| `epub-verify` | ZIP and local header | Python | not applicable |

Ghostscript treats non-PDF input as PostScript, a programming language, so
`pdf-to-pdfa` refuses any source that qpdf cannot check. LibreOffice imports
unrecognized bytes as plain text, so `office-to-pdf` refuses files whose content
does not match their extension's container. LibreOffice runs with a private
profile per operation that disables macros and blocks untrusted remote references.

## Site

`make generate` builds command wrappers, per-tool READMEs, the catalog page, the root
README, and `site/index.html`. Search and theme controls in `site/app.js` run locally.
The site never accesses documents. No Pages deployment is configured.
