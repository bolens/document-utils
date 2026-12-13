# document-utils

Inspect PDFs, EPUBs, and text files, then prepare preservation copies. Each conversion is verified before it is published, and the originals stay where they are.

[Documentation](docs/README.md) · [Command catalog](docs/catalog.md) · [Architecture](docs/architecture.md)

## Start here

GNU/Linux, Bash 4.3+, and Python 3.11+. See [requirements](docs/requirements.md) for operation-specific dependencies such as qpdf, Ghostscript, Poppler, and LibreOffice.

```bash
cd document-utils
bin/document-utils list
bin/document-utils pdf-to-pdfa --output-dir ./pdfa ./scans
# Review the plan, then add --apply to create outputs.
```

13 commands cover conversion, inspection, and library maintenance. Tool directories are thin Bash entry points over a shared Python engine, following the layout and preservation intent of the sibling [archiving-utils](https://github.com/bolens/archiving-utils), image-utils, and video-utils suites.

## Working contract

- Writes require `--apply`. `--dry-run` suppresses writes, including report files.
- Sources are retained. Outputs are verified in a temporary directory and published without overwriting existing destinations.
- Inputs can be files or recursive directory trees. Input symlinks are not followed. Filenames travel as arguments, never shell code.
- JSON results go to stdout. Progress and failures go to stderr. Exit codes are 0 success, 1 operation failure, 2 usage or dependency failure.
- `-j 1..32` controls batch concurrency. `--output-dir` preserves relative paths and appends the output suffix to the complete source name.
- No command downloads, uploads, or enriches metadata over the network.

## Development

```bash
make check
make test
make test-functional
make test-all
make generate
make install-hooks
make -C conversion/pdf-to-pdfa help
```

[CLI and configuration](docs/cli.md) · [Formats and limits](docs/formats.md) · [Architecture](docs/architecture.md) · [Continuous integration](docs/ci.md) · [Tests](tests/README.md) · [Contributing](CONTRIBUTING.md)

## Status

Initial 0.1.0 implementation. This is a sibling suite, not a claim of identical feature maturity to archiving-utils. PDF/A output is identified and structurally checked, not validated by a conformance checker such as veraPDF.

[MIT license](LICENSE). External tools keep their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
