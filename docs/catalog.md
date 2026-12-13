# Tool catalog

[Documentation](README.md) · [Architecture](architecture.md)

13 commands. Generated from `lib/catalog.json`.

| Command | Category | Mode | Purpose |
|---|---|---|---|
| [`document-summary`](../util/library/document-summary/) | library | read | Summarize document counts, byte sizes, empty files, and types without reading contents. |
| [`hash-manifest`](../util/library/hash-manifest/) | library | read | Print a JSON SHA-256 manifest for the input tree. |
| [`hash-verify`](../util/library/hash-verify/) | library | read | Verify file presence and hashes against a JSON manifest. |
| [`pdf-verify`](../util/audit/pdf-verify/) | audit | read | Check PDF structure and stream encoding with qpdf. |
| [`pdf-info`](../util/audit/pdf-info/) | audit | read | Print PDF document metadata reported by pdfinfo. |
| [`pdf-fonts`](../util/audit/pdf-fonts/) | audit | read | List PDF fonts and report fonts that are not embedded. |
| [`text-encoding-audit`](../util/audit/text-encoding-audit/) | audit | read | Report invalid UTF-8, byte order marks, NUL bytes, and mixed line endings. |
| [`epub-verify`](../util/audit/epub-verify/) | audit | read | Verify EPUB container layout, member checksums, and package manifest references. |
| [`office-to-pdf`](../conversion/office-to-pdf/) | conversion | write | Convert office documents to PDF with headless LibreOffice and verify the result. |
| [`pdf-to-pdfa`](../conversion/pdf-to-pdfa/) | conversion | write | Convert PDF to PDF/A-2b with Ghostscript and verify identification and page count. |
| [`text-to-utf8`](../conversion/text-to-utf8/) | conversion | write | Re-encode text as UTF-8 without a byte order mark, preserving line endings. |
| [`pdf-merge`](../util/pdf/pdf-merge/) | pdf | write | Merge PDFs in argument order into one verified PDF. |
| [`pdf-split`](../util/pdf/pdf-split/) | pdf | write | Split a PDF into a new directory of verified single-page PDFs. |
