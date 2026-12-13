# document-summary

Summarize document counts, byte sizes, empty files, and types without reading contents.

Mode: **read**. Operation: `summary`.

Source extensions: `.pdf`, `.epub`, `.odt`, `.ods`, `.odp`, `.odg`, `.doc`, `.docx`, `.xls`, `.xlsx`, `.ppt`, `.pptx`, `.rtf`, `.txt`, `.md`, `.markdown`, `.rst`, `.csv`, `.tsv`, `.html`, `.htm`, `.xml`, `.djvu`, `.ps`, `.tex`.

Run from the repository root:

```bash
bin/document-utils document-summary --help
```

Prints JSON to stdout. Does not modify inputs.

[CLI contract](../../../docs/cli.md) · [Formats and limits](../../../docs/formats.md) · [Requirements](../../../docs/requirements.md)

## Options

| Argument | Purpose |
|---|---|
| `-h / --help` | show this help message and exit |
| `paths` | files or recursively scanned directories; use -- before leading dashes |
| `--exclude EXCLUDE` | exclude relative file paths matching a case-sensitive glob; repeatable |
| `--config CONFIG` | JSON config, defaults to XDG_CONFIG_HOME/document-utils/config.json |
| `--apply` | execute output-producing operations |
| `-n / --dry-run` | plan without writes |
| `-j / --jobs JOBS` | parallel workers, 1 to 32 |
| `-q / --quiet` | suppress progress on stderr |
| `-o / --output OUTPUT` | explicit output for one input |
| `--output-dir OUTPUT_DIR` | batch output tree preserving relative paths |
| `--manifest MANIFEST` | JSON SHA-256 manifest for hash-verify |
| `-S / --success-log SUCCESS_LOG` | new JSON success report |
| `-L / --failure-log FAILURE_LOG` | new JSON failure report |
| `--encoding ENCODING` | source text encoding for text-to-utf8, for example cp1252 or utf-16 |
| `--max-bytes MAX_BYTES` | container uncompressed-byte and text-read limit |
| `--max-members MAX_MEMBERS` | container member-count limit |
