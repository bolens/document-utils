# CLI contract

[Documentation](README.md)

```bash
bin/document-utils list
bin/document-utils TOOL --help
bin/document-utils document-summary -- ./records
bin/document-utils hash-manifest -- ./records > manifest-response.json
bin/document-utils hash-verify --manifest manifest-response.json -- ./records
```

Positional paths override configured roots. File inputs are explicit. Directory
inputs recurse in deterministic byte order and skip symlinks. Each operation filters
its catalog extensions case-insensitively. Library tools other than
`document-summary` include all regular files. No matches is a failure, not an empty
success.

## Writes

Writes require `--apply` plus `--output PATH` for a single input or
`--output-dir DIR` for a batch. Without `--apply`, a write operation prints planned
destinations. `--dry-run` takes precedence over `--apply` and suppresses report-file
creation. Plans validate paths and collisions but do not run backends.

Batch output names preserve relative paths and append the catalog suffix to the full
filename: `scans/a.pdf` becomes `scans/a.pdf.pdfa.pdf`, and `pdf-split` creates
`scans/a.pdf.pages/page-N.pdf`. `text-to-utf8` keeps the original relative name in
the output tree, so `notes/a.csv` becomes `DIR/notes/a.csv`.

Outputs must lie outside every input root and never replace existing files or
directories. Outputs are verified before publication; see
[architecture](architecture.md#publication). Successful outputs remain if another
batch item fails. Parent directories may remain after a failed write.

`pdf-merge` takes at least two PDFs and writes one `--output`. Inputs keep argument
order; a directory argument contributes its PDFs in sorted order. `--output-dir` is
rejected.

## Options

`-j N` runs 1 to 32 workers. Results retain discovery order. `-q` hides progress on
stderr. `-S PATH` and `-L PATH` write new JSON success and failure reports and refuse
existing paths. `--exclude GLOB` (repeatable, case-sensitive, matched against
relative paths) filters sources before planning. `--encoding NAME` selects the
source encoding for `text-to-utf8` and must be a Python codec name. `--max-bytes` and
`--max-members` bound EPUB expansion, text reads, and split page counts.

## Configuration

`$XDG_CONFIG_HOME/document-utils/config.json` (or `--config PATH`) may contain only
`roots` (array of paths) and `jobs` (integer). Configuration and manifest paths must
not be symlinks. See [config.example.json](../config.example.json).

## Exit codes

**0** success, **1** operation or verification failure, **2** usage error or missing
dependency. JSON on stdout escapes control characters in filenames.

## Audits report data

`pdf-fonts` and `text-encoding-audit` describe problems as data and exit 0 when the
inspection itself completed. Check `unembedded` or `issues` in the result. `pdf-verify`,
`epub-verify`, and `hash-verify` treat a failed check as an operation failure.
