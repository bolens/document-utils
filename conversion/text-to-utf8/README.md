# text-to-utf8

Re-encode text as UTF-8 without a byte order mark, preserving line endings.

Mode: **write**. Operation: `text-to-utf8`.

Source extensions: `.txt`, `.md`, `.markdown`, `.rst`, `.csv`, `.tsv`.

Run from the repository root:

```bash
bin/document-utils text-to-utf8 --help
```

Writes require `--apply` and `--output` or `--output-dir`. Without `--apply`, this command prints a plan. Existing destinations are refused and source files are retained.

[CLI contract](../../docs/cli.md) · [Formats and limits](../../docs/formats.md) · [Requirements](../../docs/requirements.md)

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
