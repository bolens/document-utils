"""Document operations. External tools receive absolute or staged literal paths."""

import codecs
from contextlib import contextmanager
import mmap
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import tempfile
from urllib.parse import unquote
import xml.etree.ElementTree as ElementTree
import zipfile
from core import UsageError, publish, publish_tree, run

OFFICE_SIGNATURES = {
    # ODF and OOXML are ZIP packages; legacy Microsoft formats are OLE2 files.
    ".odt": "odf",
    ".ods": "odf",
    ".odp": "odf",
    ".odg": "odf",
    ".docx": "ooxml",
    ".xlsx": "ooxml",
    ".pptx": "ooxml",
    ".doc": "ole2",
    ".xls": "ole2",
    ".ppt": "ole2",
    ".rtf": "rtf",
}
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
CONTAINER_NS = "{urn:oasis:names:tc:opendocument:xmlns:container}"
OPF_NS = "{http://www.idpf.org/2007/opf}"
# LibreOffice profile settings: refuse macros and untrusted remote references.
LIBREOFFICE_PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="UseLocking" oor:op="fuse"><value>false</value></prop></item>
</oor:items>
"""


@contextmanager
def staged(source, name):
    """Copy a source under a fixed name for tools that reinterpret filenames."""
    with tempfile.TemporaryDirectory(prefix="document-input-") as folder:
        path = Path(folder) / name
        shutil.copyfile(source, path)
        yield path


# PDF


def pdf_header(path):
    with path.open("rb") as stream:
        if b"%PDF-" not in stream.read(1024):
            raise ValueError("not a PDF file: missing %PDF- header")


def pdf_check(path):
    """Structural check; qpdf warnings (exit 3) are failures, not passes."""
    pdf_header(path)
    run(["qpdf", "--check", str(path)])
    return pdf_pages(path)


def pdf_pages(path):
    return int(run(["qpdf", "--show-npages", str(path)]).decode().strip())


def pdf_info(path):
    raw = run(["pdfinfo", "-isodates", "-enc", "UTF-8", str(path)]).decode(
        "utf-8", "replace"
    )
    info, key = {}, None
    for line in raw.splitlines():
        name, separator, value = line.partition(":")
        if separator and re.fullmatch(r"[A-Za-z][A-Za-z ]*", name):
            key = name.strip().lower().replace(" ", "_")
            info[key] = value.strip()
        elif key:
            # Multiline metadata values continue the previous field.
            info[key] += "\n" + line
    return info


def pdf_fonts(path):
    raw = run(["pdffonts", str(path)]).decode("utf-8", "replace").splitlines()
    if len(raw) < 2 or not raw[1].startswith("-"):
        raise RuntimeError("unexpected pdffonts output")
    # Column widths come from the dashed separator, so names may contain spaces.
    spans = [match.span() for match in re.finditer(r"-+", raw[1])]
    fields = ["name", "type", "encoding", "embedded", "subset", "unicode", "object"]
    if len(spans) != len(fields):
        raise RuntimeError("unexpected pdffonts columns")
    fonts = []
    for line in raw[2:]:
        if not line.strip():
            continue
        cells = [
            line[start : (spans[i + 1][0] if i + 1 < len(spans) else None)].strip()
            for i, (start, _) in enumerate(spans)
        ]
        row = dict(zip(fields, cells))
        for flag in ("embedded", "subset", "unicode"):
            row[flag] = row[flag] == "yes"
        fonts.append(row)
    unembedded = [row["name"] for row in fonts if not row["embedded"]]
    return {
        "fonts": fonts,
        "unembedded": unembedded,
        "all_embedded": not unembedded,
    }


def pdfa_identified(path, folder):
    """Search decompressed objects for PDF/A-2 identification and an output intent."""
    expanded = Path(folder) / "expanded.pdf"
    run(["qpdf", "--qdf", "--object-streams=disable", str(path), str(expanded)])
    with expanded.open("rb") as stream, mmap.mmap(
        stream.fileno(), 0, access=mmap.ACCESS_READ
    ) as data:
        part = re.search(rb"pdfaid:part\s*(=\s*['\"]2['\"]|>\s*2\s*<)", data)
        intent = re.search(rb"/OutputIntents\s*\[", data)
    expanded.unlink()
    return bool(part and intent)


def ghostscript_icc():
    """Locate Ghostscript's own sRGB profile without downloading anything."""
    directory = run(
        [
            "gs",
            "-q",
            "-dNODISPLAY",
            "-dSAFER",
            "-dBATCH",
            "-c",
            "currentuserparams /ICCProfilesDir get print quit",
        ]
    ).decode("utf-8", "replace")
    profile = directory + "default_rgb.icc"
    if not profile.startswith("%rom%") and not Path(profile).is_file():
        raise UsageError("Ghostscript sRGB ICC profile not found: " + profile)
    return profile


def postscript_string(value):
    return "(" + re.sub(r"([\\()])", r"\\\1", value) + ")"


def to_pdfa(source, target):
    pages = pdf_check(source)
    profile = ghostscript_icc()
    with staged(source, "input.pdf") as path:
        intent = path.parent / "pdfa-intent.ps"
        intent.write_text(
            "%!\n"
            f"/ICCProfile {postscript_string(profile)} def\n"
            "[/_objdef {icc_PDFA} /type /stream /OBJ pdfmark\n"
            "[{icc_PDFA} << /N 3 >> /PUT pdfmark\n"
            "[{icc_PDFA} ICCProfile (r) file /PUT pdfmark\n"
            "[/_objdef {OutputIntent_PDFA} /type /dict /OBJ pdfmark\n"
            "[{OutputIntent_PDFA} << /Type /OutputIntent /S /GTS_PDFA1"
            " /DestOutputProfile {icc_PDFA} /OutputConditionIdentifier (sRGB) >> /PUT pdfmark\n"
            "[{Catalog} << /OutputIntents [ {OutputIntent_PDFA} ] >> /PUT pdfmark\n"
        )
        permit = [] if profile.startswith("%rom%") else ["--permit-file-read=" + profile]

        def writer(temp):
            # Policy 2 aborts instead of silently dropping non-conforming content.
            run(
                [
                    "gs",
                    "-q",
                    "-dSAFER",
                    "-dBATCH",
                    "-dNOPAUSE",
                    "-dPDFA=2",
                    "-dPDFACompatibilityPolicy=2",
                    "-sColorConversionStrategy=RGB",
                    "-sDEVICE=pdfwrite",
                    *permit,
                    "-sOutputFile=" + str(temp).replace("%", "%%"),
                    str(intent),
                    str(path),
                ]
            )

        def verify(temp):
            if pdf_check(temp) != pages:
                raise ValueError("PDF/A output page count differs from source")
            if not pdfa_identified(temp, path.parent):
                raise ValueError("output lacks PDF/A-2 identification or output intent")

        publish(target, writer, verify)


def merge(sources, target, args):
    pages = sum(pdf_check(source) for source in sources)

    def writer(temp):
        selection = []
        for source in sources:
            # Absolute paths cannot be mistaken for qpdf options or page ranges.
            selection += [str(source), "1-z"]
        run(["qpdf", "--empty", "--pages", *selection, "--", str(temp)])

    def verify(temp):
        if pdf_check(temp) != pages:
            raise ValueError("merged page count differs from inputs")

    publish(target, writer, verify)


def split(source, target, args):
    pages = pdf_check(source)
    if pages > args.max_members:
        raise ValueError("page count exceeds --max-members")

    def writer(stage):
        run(["qpdf", "--split-pages=1", str(source), str(stage / "page-%d.pdf")])

    def verify(stage):
        outputs = sorted(stage.iterdir())
        if len(outputs) != pages:
            raise ValueError("split produced an unexpected number of pages")
        for output in outputs:
            if pdf_check(output) != 1:
                raise ValueError("split page is not a single-page PDF")

    publish_tree(target, writer, verify)


# Office documents


def office_signature(source):
    kind = OFFICE_SIGNATURES.get(source.suffix.lower())
    with source.open("rb") as stream:
        head = stream.read(8)
    if kind == "ole2" and head == OLE2_MAGIC:
        return
    if kind == "rtf" and head.startswith(b"{\\rtf"):
        return
    if kind in ("odf", "ooxml") and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as package:
            names = set(package.namelist())
            if kind == "ooxml" and "[Content_Types].xml" in names:
                return
            if kind == "odf" and "mimetype" in names and package.read(
                "mimetype"
            ).startswith(b"application/vnd.oasis.opendocument."):
                return
    # LibreOffice would otherwise import unrecognized bytes as plain text.
    raise ValueError("content does not match the " + source.suffix + " container format")


def office_to_pdf(source, target):
    office_signature(source)
    with staged(source, "input" + source.suffix.lower()) as path:
        profile = path.parent / "profile"
        (profile / "user").mkdir(parents=True)
        (profile / "user/registrymodifications.xcu").write_text(LIBREOFFICE_PROFILE)
        outdir = path.parent / "out"

        def writer(temp):
            run(
                [
                    "soffice",
                    "-env:UserInstallation=" + profile.as_uri(),
                    "--headless",
                    "--invisible",
                    "--norestore",
                    "--nologo",
                    "--nodefault",
                    "--nolockcheck",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(outdir),
                    str(path),
                ],
                timeout=900,
            )
            produced = outdir / "input.pdf"
            if not produced.is_file():
                raise RuntimeError("LibreOffice produced no PDF")
            shutil.move(produced, temp)

        def verify(temp):
            if pdf_check(temp) < 1:
                raise ValueError("converted PDF has no pages")

        publish(target, writer, verify)


# Text


def text_audit(source, args):
    size = source.stat().st_size
    if size > args.max_bytes:
        raise ValueError("text file exceeds --max-bytes")
    with source.open("rb") as stream:
        head = stream.read(4)
    bom = next(
        (
            name
            for name, mark in (
                ("utf-32-le", codecs.BOM_UTF32_LE),
                ("utf-32-be", codecs.BOM_UTF32_BE),
                ("utf-8", codecs.BOM_UTF8),
                ("utf-16-le", codecs.BOM_UTF16_LE),
                ("utf-16-be", codecs.BOM_UTF16_BE),
            )
            if head.startswith(mark)
        ),
        None,
    )
    decoder = codecs.getincrementaldecoder("utf-8")()
    invalid_at = None
    consumed = lf = crlf = cr = nul = 0
    last = b""
    pending_cr = False
    with source.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            if invalid_at is None:
                buffered = len(decoder.getstate()[0])
                try:
                    decoder.decode(chunk)
                except UnicodeDecodeError as error:
                    # Error offsets include bytes buffered from the previous read.
                    invalid_at = consumed - buffered + error.start
            nul += chunk.count(b"\x00")
            # Carry a trailing CR so CRLF split across reads counts once.
            data = (b"\r" if pending_cr else b"") + chunk
            pending_cr = data.endswith(b"\r")
            if pending_cr:
                data = data[:-1]
            crlf += data.count(b"\r\n")
            lf += data.count(b"\n") - data.count(b"\r\n")
            cr += data.count(b"\r") - data.count(b"\r\n")
            consumed += len(chunk)
            last = chunk[-1:]
        if pending_cr:
            cr += 1
    if invalid_at is None:
        try:
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            invalid_at = max(consumed - len(decoder.getstate()[0]), 0)
    styles = [name for name, count in (("lf", lf), ("crlf", crlf), ("cr", cr)) if count]
    issues = []
    if invalid_at is not None:
        issues.append("not UTF-8")
    if bom:
        issues.append("byte order mark")
    if nul:
        issues.append("NUL bytes")
    if len(styles) > 1:
        issues.append("mixed line endings")
    if size and last not in (b"\n", b"\r"):
        issues.append("no final newline")
    return {
        "bytes": size,
        "utf8": invalid_at is None,
        "first_invalid_offset": invalid_at,
        "bom": bom,
        "nul_bytes": nul,
        "line_endings": {"lf": lf, "crlf": crlf, "cr": cr},
        "mixed_line_endings": len(styles) > 1,
        "issues": issues,
    }


def text_to_utf8(source, target, args):
    if source.stat().st_size > args.max_bytes:
        raise ValueError("text file exceeds --max-bytes")
    encoding = codecs.lookup(args.encoding).name
    raw = source.read_bytes()
    try:
        text = raw.decode("utf-8-sig" if encoding == "utf-8" else encoding)
    except UnicodeDecodeError as error:
        raise ValueError(
            f"cannot decode as {args.encoding} at byte {error.start}; pass the source --encoding"
        ) from error
    text = text.removeprefix("﻿")
    if "\x00" in text:
        raise ValueError("decoded text contains NUL characters; refusing binary data")
    data = text.encode("utf-8")

    def verify(temp):
        written = temp.read_bytes()
        if written.startswith(codecs.BOM_UTF8) or written.decode("utf-8") != text:
            raise ValueError("UTF-8 round trip mismatch")

    publish(target, lambda temp: temp.write_bytes(data), verify)


# EPUB


def member_name(name):
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or "\x00" in name
        or ":" in name
    ):
        raise ValueError("unsafe container member: " + repr(name))
    return path


def parse_xml(data, label):
    # Entity declarations enable expansion attacks; EPUB metadata never needs them.
    if b"<!ENTITY" in data:
        raise ValueError(label + " declares XML entities")
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError as error:
        raise ValueError(label + " is not well-formed XML: " + str(error)) from error


def epub_verify(source, args):
    if not zipfile.is_zipfile(source):
        raise ValueError("EPUB is not a ZIP container")
    with source.open("rb") as stream:
        header = stream.read(30 + len("mimetype"))
    if len(header) < 38 or header[:4] != b"PK\x03\x04":
        raise ValueError("EPUB does not start with a local file header")
    method, name_length, extra_length = (
        struct.unpack("<H", header[8:10])[0],
        *struct.unpack("<HH", header[26:30]),
    )
    if header[30:38] != b"mimetype" or name_length != 8:
        raise ValueError("mimetype must be the first EPUB member")
    if method != 0 or extra_length:
        raise ValueError("mimetype must be stored without compression or extra field")
    with zipfile.ZipFile(source) as package:
        members = package.infolist()
        if len(members) > args.max_members:
            raise ValueError("EPUB exceeds --max-members")
        seen, total = set(), 0
        for member in members:
            key = str(member_name(member.filename))
            if key in seen:
                raise ValueError("duplicate EPUB member: " + repr(member.filename))
            seen.add(key)
            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode) or stat.S_IFMT(mode) not in (
                0,
                stat.S_IFREG,
                stat.S_IFDIR,
            ):
                raise ValueError("EPUB contains a link or special file")
            if member.flag_bits & 1:
                raise ValueError("encrypted ZIP members are not supported")
            total += member.file_size
            if total > args.max_bytes:
                raise ValueError("EPUB exceeds --max-bytes")
        # Reading every member enforces ZIP CRC checks before parsing metadata.
        for member in members:
            if not member.is_dir():
                with package.open(member) as stream:
                    while stream.read(1024 * 1024):
                        pass
        if package.read("mimetype") != b"application/epub+zip":
            raise ValueError("mimetype content must be application/epub+zip")
        if "META-INF/container.xml" not in seen:
            raise ValueError("missing META-INF/container.xml")
        container = parse_xml(package.read("META-INF/container.xml"), "container.xml")
        rootfiles = [
            element.get("full-path", "")
            for element in container.iter(CONTAINER_NS + "rootfile")
            if element.get("media-type") == "application/oebps-package+xml"
        ]
        if not rootfiles:
            raise ValueError("container.xml declares no OPF package")
        packages = []
        for rootfile in rootfiles:
            if rootfile not in seen:
                raise ValueError("missing package document: " + rootfile)
            opf = parse_xml(package.read(rootfile), rootfile)
            if opf.tag != OPF_NS + "package":
                raise ValueError(rootfile + " is not an OPF package document")
            base = PurePosixPath(rootfile).parent
            items = list(opf.iter(OPF_NS + "item"))
            missing = []
            for item in items:
                href = item.get("href", "")
                if "://" in href:
                    continue  # Remote resources are recorded, never fetched.
                local = (base / unquote(href.split("#")[0])).as_posix()
                parts = []
                for part in local.split("/"):
                    if part == "..":
                        if not parts:
                            raise ValueError("manifest item escapes the container")
                        parts.pop()
                    elif part not in ("", "."):
                        parts.append(part)
                if "/".join(parts) not in seen:
                    missing.append(href)
            if missing:
                raise ValueError("manifest items missing from EPUB: " + ", ".join(missing))
            packages.append(
                {
                    "path": rootfile,
                    "version": opf.get("version"),
                    "manifest_items": len(items),
                    "remote_items": sum("://" in i.get("href", "") for i in items),
                }
            )
    return {
        "verified": True,
        "members": len(members),
        "bytes": total,
        "packages": packages,
    }


def inspect(tool, source, args):
    op = tool["operation"]
    if op == "pdf-verify":
        pdf_header(source)
        run(["qpdf", "--check", str(source)])
        return {"verified": True, "pages": pdf_pages(source)}
    if op == "pdf-info":
        pdf_header(source)
        return pdf_info(source)
    if op == "pdf-fonts":
        pdf_header(source)
        return pdf_fonts(source)
    if op == "text-audit":
        return text_audit(source, args)
    if op == "epub-verify":
        return epub_verify(source, args)
    raise ValueError("unsupported operation: " + op)


def write(tool, source, target, args):
    op = tool["operation"]
    if op == "office-to-pdf":
        return office_to_pdf(source, target)
    if op == "pdf-to-pdfa":
        return to_pdfa(source, target)
    if op == "split":
        return split(source, target, args)
    if op == "text-to-utf8":
        return text_to_utf8(source, target, args)
    raise ValueError("unsupported operation: " + op)
