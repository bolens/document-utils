# Requirements

[Documentation](README.md)

GNU/Linux, Bash 4.3+, Python 3.11+, and GNU Make for development shortcuts. No
third-party Python packages are used. Python 3.11 and 3.15 run in CI. ShellCheck is
required for `make check`. Directory publication requires glibc with `renameat2`.

## Backends per command

| Command | Required programs | Debian/Ubuntu packages |
|---|---|---|
| `document-summary`, `hash-manifest`, `hash-verify` | none | none |
| `text-encoding-audit`, `text-to-utf8`, `epub-verify` | none | none |
| `pdf-verify`, `pdf-merge`, `pdf-split` | `qpdf` | `qpdf` |
| `pdf-info`, `pdf-fonts` | `pdfinfo`, `pdffonts` | `poppler-utils` |
| `pdf-to-pdfa` | `gs`, `qpdf` | `ghostscript`, `fonts-urw-base35`, `qpdf` |
| `office-to-pdf` | `soffice`, `qpdf` | `libreoffice-writer-nogui` (add Calc/Impress for spreadsheets and slides), `qpdf` |

Arch provides `qpdf`, `ghostscript`, `poppler`, and `libreoffice-fresh` or
`libreoffice-still`.

A missing program fails only the operations that need it, with exit code 2 and
`"dependency": true` in the failure record. Other commands remain available.

`pdf-to-pdfa` reads Ghostscript's bundled `default_rgb.icc` from its configured
ICC profile directory. Distributions that remove that profile cause exit code 2.

## Network and side effects

No automatic downloads, network enrichment, telemetry, package installation, or
source deletion happens when running commands. EPUB manifest items with remote URLs
are counted, never fetched. LibreOffice conversion blocks untrusted remote
references through its private profile, but LibreOffice remains a large parser;
convert untrusted office files on an isolated host if that matters to you.

## Development checkouts

The checkout folder may be renamed or contain spaces and Unicode. CLI identity and
the default configuration directory remain `document-utils`. Git is required for
the disposable-checkout regression tests. Tests copy only tracked source and isolate
HOME/XDG/TMPDIR state.
