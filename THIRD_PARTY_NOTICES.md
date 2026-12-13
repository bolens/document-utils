# Third-party notices

The [MIT license](LICENSE) covers the source code in this repository. No
third-party source code, fonts, ICC profiles, or binary fixtures are vendored.
Test documents are generated during test runs.

The commands invoke separately installed programs at runtime. Those programs
are not distributed with this project and keep their own licenses:

| Program | Used by | Upstream license |
|---|---|---|
| qpdf | PDF checks, merge, split, verification | Apache-2.0 |
| Ghostscript | `pdf-to-pdfa` | AGPL-3.0-or-later (or commercial) |
| Poppler `pdfinfo` and `pdffonts` | `pdf-info`, `pdf-fonts` | GPL-2.0-or-later |
| LibreOffice | `office-to-pdf` | MPL-2.0 |

`pdf-to-pdfa` embeds Ghostscript's bundled sRGB ICC profile in its output
intent. Check your Ghostscript distribution's notices for that profile's terms.
