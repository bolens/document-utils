# Formats and limits

[Documentation](README.md)

## PDF

`pdf-verify` runs `qpdf --check`. qpdf warnings (exit status 3) count as failure,
because qpdf only reports them after repairing damage in memory. A passing check
means the cross-reference table, objects, and stream encodings parse; it does not
prove that pages render correctly. Encrypted PDFs that need a password fail.

`pdf-to-pdfa` uses Ghostscript `pdfwrite` with `-dPDFA=2`, RGB colour conversion,
an sRGB output intent, and `PDFACompatibilityPolicy=2`, which aborts instead of
silently dropping non-conforming content. The output is accepted only when qpdf
checks it, the page count matches the source, and the XMP metadata identifies
PDF/A part 2 with an output intent. **This is not a conformance validation.** Use
veraPDF or a similar validator before relying on archival PDF/A claims. Ghostscript
re-renders the document, so the output is a new rendition, not the original bytes.

`pdf-merge` and `pdf-split` use qpdf page copying. Output page counts are checked.
Document-level features such as outlines, forms, and attachments may not carry over.

## Office documents

`office-to-pdf` accepts ODF (`.odt`, `.ods`, `.odp`, `.odg`), OOXML (`.docx`,
`.xlsx`, `.pptx`), legacy OLE2 (`.doc`, `.xls`, `.ppt`), and RTF. Each source must
match its container signature first. Conversion fidelity depends on LibreOffice and
installed fonts; the output is checked for PDF structure and at least one page, not
visual fidelity. Convert to PDF, then use `pdf-to-pdfa` if you need PDF/A.

## EPUB

`epub-verify` checks the OCF container: `mimetype` first, stored, without an extra
field, containing `application/epub+zip`; safe and unique member names; no links,
special files, or ZIP encryption; member and byte limits; and every member's CRC.
It then parses `META-INF/container.xml` and each OPF package, and requires every
local manifest item to exist. XML that declares entities is refused. This is not a
full EPUBCheck validation: content documents, navigation, and metadata semantics are
not checked.

## Text

`text-encoding-audit` scans `.txt`, `.md`, `.markdown`, `.rst`, `.csv`, and `.tsv`
files in 1 MiB chunks. It reports UTF-8 validity with the first invalid byte offset,
byte order marks, NUL bytes, LF/CRLF/CR counts, mixed line endings, and a missing
final newline.

`text-to-utf8` decodes with `--encoding` (default UTF-8), removes a leading byte
order mark, refuses NUL characters, and writes UTF-8 without a BOM. Line endings and
all other characters are preserved. The output must decode back to the same text.
Encoding detection is deliberately not attempted; guessing can silently corrupt
text. The whole file is read into memory, bounded by `--max-bytes`.

## Not implemented

Markdown/HTML-to-PDF rendering, OCR, digital-signature validation, PDF/A
conformance validation, password handling, EPUB repair, and metadata editing.
