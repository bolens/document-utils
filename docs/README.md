# Documentation

Document preservation contracts and generated command documentation.

## Start here

| Need | Owning document |
| --- | --- |
| Use the project | [README.md](../README.md) |
| Change the repository | [AGENTS.md](../AGENTS.md) |
| Contribute | [CONTRIBUTING.md](../CONTRIBUTING.md) |
| Select tests | [tests/README.md](../tests/README.md) |

## Architecture

[Architecture](architecture.md) owns the shared engine and domain boundaries. The
[catalog](../lib/catalog.json) feeds generated wrappers and reference pages. Documents
are untrusted input: signature checks, container member validation, symlink refusal,
and no-clobber publication must survive changes to any backend.

## Deployment and state

[Requirements](requirements.md) owns backend availability. The product operates on
local files and reports, without an application database. Source retention and
verified publication are the persistence contract. [CLI behavior](cli.md) owns
explicit writes and output handling. [Continuous integration](ci.md) owns the
Woodpecker pipeline and what it deliberately leaves out.

## Documentation maintenance

Keep decisions, invariants, failure modes, and recovery requirements in the owning
document. Link to commands, defaults, and generated catalogs instead of copying them.
Update this index when adding or moving a guide. A topic without an implementation
stays explicitly unimplemented.

## Topic guides

- [Architecture](architecture.md)
- [Tool catalog](catalog.md)
- [CLI contract](cli.md)
- [Continuous integration](ci.md)
- [Formats and limits](formats.md)
- [Requirements](requirements.md)
