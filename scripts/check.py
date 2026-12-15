#!/usr/bin/env python3
"""Check Python syntax, Bash wrappers, generated docs, local links, catalog, and CI image pins."""

import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import core

CATEGORIES = {"library", "audit", "conversion", "pdf"}


def project_sources(pattern):
    """Skip ignored local tool directories."""
    for path in ROOT.rglob(pattern):
        directories = path.relative_to(ROOT).parts[:-1]
        if directories and directories[0] in {".git", ".venv", ".test-artifacts"}:
            continue
        yield path


def catalog_errors(tools):
    errors, names = [], set()
    for tool in tools:
        name = tool.get("name", "")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or name in names:
            errors.append("invalid or duplicate tool name: " + repr(name))
        names.add(name)
        if tool.get("mode") not in ("read", "write"):
            errors.append(name + ": mode must be read or write")
        if tool.get("category") not in CATEGORIES:
            errors.append(name + ": unknown category")
        if not tool.get("description", "").endswith("."):
            errors.append(name + ": description must be a sentence")
        for extension in tool.get("extensions", []):
            if not re.fullmatch(r"\.[a-z0-9.]+", extension):
                errors.append(name + ": extension must be lowercase: " + extension)
    return errors


def ci_pin_errors(path):
    """Docker-backend Woodpecker images run with repository code, so require digests.

    Local-backend pipelines (Windows and macOS checkout checks) name the agent shell
    in `image:` instead of a container image, so they have nothing to pin.
    """
    errors = []
    if not path.exists():
        return ["missing " + path.name]
    text = path.read_text()
    if re.search(r"^\s*backend:\s*local\s*$", text, re.MULTILINE):
        return errors
    for image in re.findall(r"^\s*image:\s*(\S+)", text, re.MULTILINE):
        if not re.fullmatch(r"[\w./:-]+@sha256:[0-9a-f]{64}", image):
            errors.append("unpinned CI image: " + image)
    return errors


def woodpecker_errors(root):
    """Pipelines live in .woodpecker/ like the sibling suites; the main gate is required."""
    errors = []
    if (root / ".woodpecker.yml").exists():
        errors.append("move .woodpecker.yml to .woodpecker/woodpecker.yml")
    if not (root / ".woodpecker/woodpecker.yml").exists():
        errors.append("missing .woodpecker/woodpecker.yml")
    for path in sorted((root / ".woodpecker").glob("*.yml")):
        errors += ci_pin_errors(path)
    return errors


def main():
    for path in project_sources("*.py"):
        ast.parse(path.read_text(), filename=str(path))
    scripts = sorted(project_sources("*.sh")) + [
        ROOT / "bin" / core.SUITE,
        ROOT / ".githooks/pre-commit",
    ]
    if not shutil.which("shellcheck"):
        sys.exit("missing dependency: shellcheck")
    subprocess.run(["shellcheck", "-x", *map(str, scripts)], check=True)
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/generate.py"), "--check"], check=True
    )
    errors = catalog_errors(json.loads((ROOT / "lib/catalog.json").read_text()))
    for path in project_sources("*.md"):
        for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            if "://" in link or link.startswith(("#", "mailto:")):
                continue
            target = link.split("#")[0]
            if target and not (path.parent / target).exists():
                errors.append(f"{path.relative_to(ROOT)}: broken link {target}")
    errors += woodpecker_errors(ROOT)
    # CI runs on Woodpecker only. The pull request labeler is the one GitHub
    # Actions workflow allowed: it applies labels and runs no checks.
    workflows = ROOT / ".github/workflows"
    if workflows.exists():
        extra = sorted(p.name for p in workflows.iterdir() if p.name != "pr-labeler.yml")
        if extra:
            errors.append(
                "CI runs on Woodpecker only; remove .github/workflows/"
                + ", .github/workflows/".join(extra)
            )
    for required in ("site/index.html", "site/style.css", "site/app.js", "site/favicon.svg"):
        if not (ROOT / required).exists():
            errors.append("missing " + required)
    if errors:
        sys.exit("\n".join(errors))
    print(
        "Python syntax, ShellCheck, generated files, catalog, local links, and CI image pins passed."
    )


if __name__ == "__main__":
    main()
