"""Real document operations on tiny generated fixtures."""

import codecs
import json
from pathlib import Path
import re
import subprocess
import unittest
import zipfile
from test_common import Fixture, pdf_bytes, requires

HOSTILE = "-dash [1] %d $(x)\n雪"

CONTAINER = b"""<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
OPF = b"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="id">urn:uuid:00000000-0000-0000-0000-000000000000</dc:identifier>
    <dc:title>Fixture</dc:title><dc:language>en</dc:language>
  </metadata>
  <manifest>
    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
    <item id="c1" href="text/chapter%201.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
  <spine><itemref idref="c1"/></spine>
</package>"""
XHTML = b'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title></head><body><p>x</p></body></html>'


def epub(path, members=None, mimetype_method=zipfile.ZIP_STORED, mimetype_first=True):
    members = dict(
        {
            "META-INF/container.xml": CONTAINER,
            "OEBPS/content.opf": OPF,
            "OEBPS/nav.xhtml": XHTML,
            "OEBPS/text/chapter 1.xhtml": XHTML,
        },
        **(members or {}),
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        if mimetype_first:
            package.writestr("mimetype", b"application/epub+zip", compress_type=mimetype_method)
        for name, data in members.items():
            if data is not None:
                package.writestr(name, data)
        if not mimetype_first:
            package.writestr("mimetype", b"application/epub+zip", compress_type=mimetype_method)
    return path


class Text(Fixture):
    def audit(self, data, name="file.txt"):
        source = self.file(name, data)
        rows = json.loads(self.cli("text-encoding-audit", source).stdout)["results"]
        return rows[0]["result"]

    def test_clean_utf8_has_no_issues(self):
        result = self.audit("Grüße, 雪\nline two\n".encode())
        self.assertEqual(result["issues"], [])
        self.assertTrue(result["utf8"])
        self.assertEqual(result["line_endings"], {"lf": 2, "crlf": 0, "cr": 0})

    def test_bom_mixed_endings_and_nul(self):
        result = self.audit(codecs.BOM_UTF8 + b"a\r\nb\nc\rd\x00")
        self.assertEqual(result["bom"], "utf-8")
        self.assertEqual(result["line_endings"], {"lf": 1, "crlf": 1, "cr": 1})
        self.assertEqual(result["nul_bytes"], 1)
        self.assertEqual(
            result["issues"],
            ["byte order mark", "NUL bytes", "mixed line endings", "no final newline"],
        )

    def test_invalid_utf8_offset(self):
        result = self.audit(b"plain caf\xe9\n")
        self.assertFalse(result["utf8"])
        self.assertEqual(result["first_invalid_offset"], 9)
        self.assertIn("not UTF-8", result["issues"])
        truncated = self.audit(b"ok \xe2\x82", name="truncated.txt")
        self.assertEqual(truncated["first_invalid_offset"], 3)

    def test_chunk_boundaries_do_not_split_crlf_or_characters(self):
        size = 1024 * 1024
        crlf = b"a" * (size - 1) + b"\r\n"
        self.assertEqual(self.audit(crlf)["line_endings"], {"lf": 0, "crlf": 1, "cr": 0})
        character = b"a" * (size - 1) + "é\n".encode()
        result = self.audit(character, name="split.txt")
        self.assertTrue(result["utf8"])
        bad = b"a" * (size + 5) + b"\xff\n"
        self.assertEqual(self.audit(bad, name="late.txt")["first_invalid_offset"], size + 5)

    def test_utf16_detected_as_not_utf8(self):
        result = self.audit("hi\n".encode("utf-16"))
        self.assertTrue(result["bom"].startswith("utf-16"))
        self.assertIn("not UTF-8", result["issues"])

    def test_text_to_utf8_cp1252_preserves_line_endings(self):
        source = self.file("legacy.csv", "naïve,€\r\nrow,2\n".encode("cp1252"))
        before = source.read_bytes()
        output = self.work / "out.csv"
        self.cli("text-to-utf8", "--encoding", "cp1252", "--output", output, source)
        self.assertFalse(output.exists())
        self.cli("text-to-utf8", "--encoding", "cp1252", "--apply", "--output", output, source)
        self.assertEqual(output.read_bytes(), "naïve,€\r\nrow,2\n".encode())
        self.assertEqual(source.read_bytes(), before)
        self.cli("text-to-utf8", "--encoding", "cp1252", "--apply", "--output", output,
                 source, code=1)
        self.assertEqual(output.read_bytes(), "naïve,€\r\nrow,2\n".encode())

    def test_text_to_utf8_strips_bom_and_decodes_utf16(self):
        self.file("bom.txt", codecs.BOM_UTF8 + "雪\n".encode())
        self.file("nested/wide.md", "wide\r\n".encode("utf-16"))
        out = self.work / "normalized"
        self.cli("text-to-utf8", "--apply", "--output-dir", out, self.inputs / "bom.txt")
        self.assertEqual((out / "bom.txt").read_bytes(), "雪\n".encode())
        self.cli("text-to-utf8", "--encoding", "utf-16", "--apply", "--output-dir",
                 self.work / "wide", self.inputs / "nested")
        self.assertEqual((self.work / "wide/wide.md").read_bytes(), b"wide\r\n")

    def test_text_to_utf8_refuses_undecodable_and_binary(self):
        self.file("latin.txt", b"caf\xe9\n")
        self.file("binary.txt", b"a\x00b\n")
        out = self.work / "out"
        response = json.loads(self.cli("text-to-utf8", "--apply", "--output-dir", out,
                                       self.inputs, code=1).stdout)
        errors = {Path(r["path"]).name: r["error"] for r in response["failures"]}
        self.assertIn("pass the source --encoding", errors["latin.txt"])
        self.assertIn("NUL", errors["binary.txt"])
        self.assertEqual([p for p in out.rglob("*") if p.is_file()] if out.exists() else [], [])

    def test_text_hostile_name(self):
        source = self.file(HOSTILE + ".txt", b"x\n")
        out = self.work / "out"
        self.cli("text-to-utf8", "--apply", "--output-dir", out, "--", source)
        self.assertEqual((out / source.name).read_bytes(), b"x\n")


class Epub(Fixture):
    def verify(self, path, code=0):
        return json.loads(self.cli("epub-verify", path, code=code).stdout)

    def test_valid_epub(self):
        result = self.verify(epub(self.inputs / "book.epub"))["results"][0]["result"]
        self.assertTrue(result["verified"])
        self.assertEqual(result["packages"][0]["version"], "3.0")
        self.assertEqual(result["packages"][0]["manifest_items"], 2)

    def test_container_violations(self):
        cases = {
            "compressed.epub": dict(mimetype_method=zipfile.ZIP_DEFLATED),
            "late.epub": dict(mimetype_first=False),
            "nocontainer.epub": dict(members={"META-INF/container.xml": None}),
            "missing-item.epub": dict(members={"OEBPS/nav.xhtml": None}),
            "unsafe.epub": dict(members={"../evil.xhtml": b"x"}),
            "entity.epub": dict(members={"OEBPS/content.opf": b'<!DOCTYPE p [<!ENTITY a "b">]>' + OPF}),
            "malformed.epub": dict(members={"OEBPS/content.opf": b"<package"}),
        }
        expected = {
            "compressed.epub": "stored",
            "late.epub": "first",
            "nocontainer.epub": "container.xml",
            "missing-item.epub": "nav.xhtml",
            "unsafe.epub": "unsafe",
            "entity.epub": "entities",
            "malformed.epub": "well-formed",
        }
        for name, options in cases.items():
            with self.subTest(name=name):
                path = epub(self.work / name, **options)
                failure = self.verify(path, code=1)["failures"][0]
                self.assertIn(expected[name], failure["error"])

    def test_crc_corruption_and_not_zip(self):
        path = epub(self.work / "crc.epub", members={"OEBPS/stored.bin": b"payload-bytes" * 4})
        data = bytearray(path.read_bytes())
        offset = data.find(b"payload-bytes")
        if offset < 0:
            # Deflated payloads are opaque; rewrite with a stored member instead.
            with zipfile.ZipFile(path, "a") as package:
                package.writestr("OEBPS/raw.bin", b"payload-bytes", compress_type=zipfile.ZIP_STORED)
            data = bytearray(path.read_bytes())
            offset = data.find(b"payload-bytes")
        data[offset] ^= 0xFF
        path.write_bytes(bytes(data))
        self.verify(path, code=1)
        self.verify(self.file("plain.epub", b"not a zip"), code=1)

    def test_mixed_batch_reports_each_item(self):
        good = epub(self.inputs / "good.epub")
        bad = self.file("bad.epub", b"broken")
        for jobs in (1, 2):
            with self.subTest(jobs=jobs):
                response = json.loads(self.cli("epub-verify", "-j", jobs, self.inputs, code=1).stdout)
                self.assertEqual([r["path"] for r in response["results"]], [str(good)])
                self.assertEqual([r["path"] for r in response["failures"]], [str(bad)])


def qdf_text(path):
    """Content-stream text in page order, from qpdf's uncompressed rendition."""
    data = subprocess.run(["qpdf", "--qdf", "--object-streams=disable", str(path), "-"],
                          capture_output=True, check=True).stdout
    return re.findall(rb"\((\w+ page \d+)\) Tj", data)


class Pdf(Fixture):
    @requires("qpdf")
    def test_verify_good_corrupt_and_non_pdf(self):
        good = self.pdf("good.pdf", pages=3)
        truncated = self.file("truncated.pdf", pdf_bytes(2)[:200])
        self.file("fake.pdf", b"%!PS-Adobe-3.0\nshowpage\n")
        response = json.loads(self.cli("pdf-verify", self.inputs, code=1).stdout)
        self.assertEqual(response["results"][0]["path"], str(good))
        self.assertEqual(response["results"][0]["result"], {"verified": True, "pages": 3})
        failed = {Path(r["path"]).name: r["error"] for r in response["failures"]}
        self.assertEqual(set(failed), {"truncated.pdf", "fake.pdf"})
        self.assertIn("%PDF-", failed["fake.pdf"])
        self.assertTrue(all(not r["dependency"] for r in response["failures"]))
        self.assertTrue(truncated.exists())

    @requires("pdfinfo")
    def test_info(self):
        source = self.pdf(HOSTILE + ".pdf", pages=2)
        result = json.loads(self.cli("pdf-info", "--", source).stdout)["results"][0]["result"]
        self.assertEqual(result["pages"], "2")
        self.assertEqual(result["encrypted"], "no")

    @requires("pdffonts")
    def test_fonts_reports_unembedded(self):
        result = json.loads(self.cli("pdf-fonts", self.pdf()).stdout)["results"][0]["result"]
        self.assertEqual(result["unembedded"], ["Helvetica"])
        self.assertFalse(result["all_embedded"])
        self.assertEqual(result["fonts"][0]["type"], "Type 1")

    @requires("qpdf")
    def test_split_publishes_new_directory(self):
        source = self.pdf(HOSTILE + ".pdf", pages=3)
        before = source.read_bytes()
        out = self.work / "split"
        plan = json.loads(self.cli("pdf-split", "--output-dir", out, "--", source).stdout)
        self.assertEqual(plan["results"][0]["status"], "planned")
        self.assertFalse(out.exists())
        self.cli("pdf-split", "--apply", "--output-dir", out, "--", source)
        pages = out / (source.name + ".pages")
        self.assertEqual(sorted(p.name for p in pages.iterdir()),
                         ["page-1.pdf", "page-2.pdf", "page-3.pdf"])
        self.assertEqual(qdf_text(pages / "page-2.pdf"), [b"Fixture page 2"])
        self.assertEqual(source.read_bytes(), before)
        self.cli("pdf-split", "--apply", "--output-dir", out, "--", source, code=1)
        self.cli("pdf-split", "--apply", "--max-members", "2", "-o", self.work / "limited",
                 "--", source, code=1)
        self.assertFalse((self.work / "limited").exists())
        self.assertEqual(list(self.work.glob("**/.utility-*")), [])

    @requires("qpdf")
    def test_merge_keeps_argument_order(self):
        alpha = self.pdf("a.pdf", pages=1, text="Alpha")
        bravo = self.pdf("nested/b.pdf", pages=2, text="Bravo")
        out = self.work / "merged.pdf"
        self.cli("pdf-merge", "-o", out, bravo, alpha)
        self.assertFalse(out.exists())
        self.cli("pdf-merge", "--apply", "-o", out, bravo, alpha)
        self.assertEqual(qdf_text(out), [b"Bravo page 1", b"Bravo page 2", b"Alpha page 1"])
        self.cli("pdf-merge", "--apply", "-o", out, bravo, alpha, code=1)
        self.cli("pdf-merge", "--apply", "-o", self.work / "one.pdf", alpha, code=2)
        self.cli("pdf-merge", "--apply", "--output-dir", self.work / "dir", alpha, bravo, code=2)
        broken = self.file("broken.pdf", b"%PDF-1.4\nbroken")
        response = json.loads(self.cli("pdf-merge", "--apply", "-o", self.work / "bad.pdf",
                                       alpha, broken, code=1).stdout)
        self.assertEqual(response["failures"][0]["status"], "failed")
        self.assertFalse((self.work / "bad.pdf").exists())

    @requires("qpdf", "gs")
    def test_pdf_to_pdfa(self):
        source = self.pdf(HOSTILE + ".pdf", pages=2)
        before = source.read_bytes()
        out = self.work / "pdfa"
        self.cli("pdf-to-pdfa", "--apply", "--output-dir", out, "--", source)
        output = out / (source.name + ".pdfa.pdf")
        self.assertEqual(source.read_bytes(), before)
        expanded = subprocess.run(["qpdf", "--qdf", "--object-streams=disable", str(output), "-"],
                                  capture_output=True, check=True).stdout
        self.assertRegex(expanded, rb"pdfaid:part=['\"]2")
        self.assertIn(b"/OutputIntents", expanded)
        self.assertEqual(subprocess.run(["qpdf", "--show-npages", str(output)],
                                        capture_output=True, check=True).stdout.strip(), b"2")

    @requires("qpdf", "gs", "pdffonts")
    def test_pdf_to_pdfa_embeds_fonts(self):
        out = self.work / "fonts.pdf"
        self.cli("pdf-to-pdfa", "--apply", "-o", out, self.pdf())
        result = json.loads(self.cli("pdf-fonts", out).stdout)["results"][0]["result"]
        self.assertTrue(result["all_embedded"], result)

    @requires("qpdf", "gs")
    def test_pdf_to_pdfa_refuses_non_pdf_without_output(self):
        # Ghostscript would otherwise interpret arbitrary bytes as PostScript.
        self.file("program.pdf", b"%!PS\n(SHOULD-NOT-RUN) print\n")
        self.file("broken.pdf", b"%PDF-1.4\ngarbage")
        out = self.work / "pdfa"
        response = json.loads(self.cli("pdf-to-pdfa", "--apply", "--output-dir", out,
                                       self.inputs, code=1).stdout)
        self.assertEqual(len(response["failures"]), 2)
        self.assertEqual([p for p in out.rglob("*") if p.is_file()] if out.exists() else [], [])


class Office(Fixture):
    @requires("soffice", "qpdf")
    def test_rtf_to_pdf(self):
        source = self.file(HOSTILE + ".rtf", rb"{\rtf1\ansi\deff0{\fonttbl{\f0 Helvetica;}}\f0 Fixture paragraph.\par}")
        before = source.read_bytes()
        out = self.work / "pdf"
        self.cli("office-to-pdf", "--apply", "--output-dir", out, "--", source)
        output = out / (source.name + ".pdf")
        pages = subprocess.run(["qpdf", "--show-npages", str(output)],
                               capture_output=True, check=True).stdout.strip()
        self.assertEqual(pages, b"1")
        self.assertEqual(source.read_bytes(), before)
        self.assertFalse((self.home / ".config/libreoffice").exists())

    def test_signature_mismatch_is_refused_before_conversion(self):
        # LibreOffice imports unrecognized bytes as plain text; refuse them first.
        for name in ("fake.docx", "fake.odt", "fake.doc", "fake.rtf"):
            self.file(name, b"not an office document")
        out = self.work / "pdf"
        response = json.loads(self.cli("office-to-pdf", "--apply", "--output-dir", out,
                                       self.inputs, code=1).stdout)
        self.assertEqual(len(response["failures"]), 4)
        for failure in response["failures"]:
            self.assertIn("does not match", failure["error"])
        self.assertFalse(out.exists() and any(out.rglob("*.pdf")))


if __name__ == "__main__":
    unittest.main()
