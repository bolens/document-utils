#!/usr/bin/env python3
"""Generate thin commands, per-tool references, catalog tables, and the static site."""

import argparse
import html
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import core

DETAILS = {
    "document-utils": dict(
        label="DOCUMENT / RECORDS ROOM",
        title="Keep the record.\nCheck every page.",
        intro="Inspect PDFs, EPUBs, and text files, then prepare preservation copies. Each conversion is verified before it is published, and the originals stay where they are.",
        feature="pdf-to-pdfa",
        example="bin/document-utils pdf-to-pdfa --output-dir ./pdfa --apply ./scans",
        formats="PDF · PDF/A-2B · EPUB · ODF · OOXML · DOC · RTF · UTF-8 TEXT",
        section="The records drawer",
        art="document",
    ),
}


def folder_of(tool):
    if tool["category"] == "conversion":
        return Path("conversion") / tool["name"]
    return Path("util") / tool["category"] / tool["name"]


def cli_reference(tool):
    """Render parser-owned flags without version-specific argparse layout."""
    rows = []
    for action in core.parser(tool)._actions:
        flags = (
            " / ".join(action.option_strings) if action.option_strings else action.dest
        )
        if action.option_strings and action.nargs != 0:
            flags += " " + action.dest.upper()
        rows.append(f"| `{flags}` | {action.help} |")
    return "## Options\n\n| Argument | Purpose |\n|---|---|\n" + "\n".join(rows) + "\n"


def output_note(tool):
    if tool["mode"] != "write":
        return "Prints JSON to stdout. Does not modify inputs.\n\n"
    if tool["operation"] == "merge":
        target = "`--output` for the single merged file"
    else:
        target = "`--output` or `--output-dir`"
    return (
        f"Writes require `--apply` and {target}. Without `--apply`, this command prints a plan. "
        "Existing destinations are refused and source files are retained.\n\n"
    )


def generate():
    suite = core.SUITE
    d = DETAILS[suite]
    files = {}
    tools = core.catalog()
    for tool in tools:
        name = tool["name"]
        folder = folder_of(tool)
        up = "../.." if tool["category"] == "conversion" else "../../.."
        files[folder / (name + ".sh")] = (
            f'#!/usr/bin/env bash\nset -euo pipefail\nroot=$(cd -- "$(dirname -- "${{BASH_SOURCE[0]}}")/{up}" && pwd)\nexec "$root/bin/{suite}" {name} "$@"\n'
        )
        files[folder / "Makefile"] = (
            f"ROOT := {up}\nTOOL := {name}\ninclude $(ROOT)/lib/tool.mk\n"
        )
        files[folder / "README.md"] = (
            f"# {name}\n\n{tool['description']}\n\nMode: **{tool['mode']}**. Operation: `{tool['operation']}`.\n\n"
            + (
                "Source extensions: "
                + ", ".join("`" + e + "`" for e in tool["extensions"])
                + ".\n\n"
                if tool.get("extensions")
                else ""
            )
            + f"Run from the repository root:\n\n```bash\nbin/{suite} {name} --help\n```\n\n"
            + output_note(tool)
            + f"[CLI contract]({up}/docs/cli.md) · [Formats and limits]({up}/docs/formats.md) · [Requirements]({up}/docs/requirements.md)\n\n{cli_reference(tool)}"
        )
    rows = "\n".join(
        f"| [`{t['name']}`](../{folder_of(t).as_posix()}/) | {t['category']} | {t['mode']} | {t['description']} |"
        for t in tools
    )
    files[Path("docs/catalog.md")] = (
        f"# Tool catalog\n\n[Documentation](README.md) · [Architecture](architecture.md)\n\n{len(tools)} commands. Generated from `lib/catalog.json`.\n\n| Command | Category | Mode | Purpose |\n|---|---|---|---|\n{rows}\n"
    )
    feature = next(t for t in tools if t["name"] == d["feature"])
    files[Path("README.md")] = f"""# {suite}

{d["intro"]}

[Documentation](docs/README.md) · [Command catalog](docs/catalog.md) · [Architecture](docs/architecture.md)

## Start here

GNU/Linux, Bash 4.3+, and Python 3.11+. See [requirements](docs/requirements.md) for operation-specific dependencies such as qpdf, Ghostscript, Poppler, and LibreOffice.

```bash
cd {suite}
bin/{suite} list
{d["example"].replace(" --apply", "")}
# Review the plan, then add --apply to create outputs.
```

{len(tools)} commands cover conversion, inspection, and library maintenance. Tool directories are thin Bash entry points over a shared Python engine, following the layout and preservation intent of the sibling [archiving-utils](https://github.com/bolens/archiving-utils), image-utils, and video-utils suites.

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
make -C {folder_of(feature).as_posix()} help
```

[CLI and configuration](docs/cli.md) · [Formats and limits](docs/formats.md) · [Architecture](docs/architecture.md) · [Continuous integration](docs/ci.md) · [Tests](tests/README.md) · [Contributing](CONTRIBUTING.md)

## Status

Initial 0.1.0 implementation. This is a sibling suite, not a claim of identical feature maturity to archiving-utils. PDF/A output is identified and structurally checked, not validated by a conformance checker such as veraPDF.

[MIT license](LICENSE). External tools keep their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
"""
    category_options = "".join(
        f'<option value="{c}">{c.capitalize()}</option>'
        for c in sorted({t["category"] for t in tools})
    )
    cards = "".join(
        f'''<article class="tool" data-category="{t["category"]}" data-search="{html.escape(t["name"] + " " + t["description"], quote=True)}"><div class="tool-meta"><span>{t["category"]}</span><span>{"Creates a copy" if t["mode"] == "write" else "Read only"}</span></div><h3>{t["name"]}</h3><p>{html.escape(t["description"])}</p><code>{"--apply to write" if t["mode"] == "write" else "JSON to stdout"}</code></article>'''
        for t in tools
    )
    art = {
        "document": '<div class="paper-stack"><div class="sheet"><span>01 / INSPECT</span><b>pdf-verify</b><small>QPDF STRUCTURE CHECK</small></div><div class="sheet"><span>02 / PRESERVE</span><b>pdf-to-pdfa</b><small>PDF/A-2B · OUTPUT INTENT</small></div><div class="sheet"><span>03 / RECORD</span><b>hash-manifest</b><small>SHA-256 / JSON</small></div></div>',
    }[d["art"]]
    files[Path("site/index.html")] = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="{html.escape(d["intro"])}"><meta name="color-scheme" content="light dark"><title>{suite} — local library tools</title><link rel="icon" href="favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="style.css"><script src="app.js" defer></script></head>
<body class="{d["art"]}"><a class="skip" href="#main">Skip to content</a><header><a class="wordmark" href="./">{suite}</a><nav aria-label="Main"><a href="#catalog">Tools</a><a href="#start">Start</a><button id="theme" type="button" aria-label="Toggle color theme">Theme</button></nav></header>
<main id="main"><section class="hero"><div class="hero-copy"><p class="eyebrow">{d["label"]}</p><h1>{html.escape(d["title"]).replace(chr(10), "<br>")}</h1><p class="intro">{d["intro"]}</p><div class="hero-actions"><a class="primary" href="#start">Start with a plan <span>↓</span></a><a href="#catalog">Explore {len(tools)} commands ↓</a></div></div><div class="hero-art" aria-hidden="true">{art}</div></section>
<div class="format-band"><span>FORMAT DESK</span><p>{d["formats"]}</p></div>
<section id="start" class="start"><div><p class="eyebrow">WORK LOCALLY</p><h2>Inspect first.<br>Write deliberately.</h2><p>Install the required tools listed in <code>docs/requirements.md</code>. Run this command to preview the work. Add <code>--apply</code> when the plan is right.</p></div><div class="terminal"><div class="terminal-title"><span>TERMINAL / PREVIEW</span><button id="copy" type="button">Copy command</button></div><pre><code id="command">{html.escape(d["example"].replace(" --apply", ""))}</code></pre><p id="copy-status" role="status">Sources retained · Existing outputs refused</p></div></section>
<section id="catalog" class="catalog"><div class="section-heading"><div><p class="eyebrow">THE TOOL INDEX</p><h2>{d["section"]}</h2></div><p id="count" role="status">{len(tools)} commands</p></div><div class="filters"><label>Search commands<input type="search" id="search" placeholder="Try verify, pdf, text…"></label><label>Category<select id="category"><option value="all">All categories</option>{category_options}</select></label></div><div class="tools">{cards}</div><p id="empty" hidden>No commands match. Try another search or select all categories.</p></section>
</main><footer><a class="wordmark" href="./">{suite}</a><p>GNU/Linux · Offline CLI · MIT</p><div>{"".join(f'<a href="https://bolens.github.io/{s}-utils/">{s}</a>' for s in ("archiving", "image", "video"))}<a href="https://github.com/bolens/audio-utils">audio</a></div></footer></body></html>\n'''
    files[Path("site/.nojekyll")] = ""
    return files


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    mismatches = []
    for relative, content in generate().items():
        target = ROOT / relative
        if args.check:
            if not target.exists() or target.read_text() != content:
                mismatches.append(str(relative))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            if target.suffix == ".sh":
                target.chmod(0o755)
    if mismatches:
        sys.exit("Generated files are stale: " + ", ".join(mismatches))
