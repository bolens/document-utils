"""Shared behavior tests using only isolated disposable trees."""

import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import core


def requires(*names):
    """Skip visibly when a backend is absent; CI turns absence into a failure."""
    missing = [name for name in names if not shutil.which(name)]
    if missing and os.environ.get("DOCUMENT_UTILS_REQUIRE_BACKENDS") == "1":
        def fail(function):
            def wrapper(self):
                self.fail("required backend missing: " + ", ".join(missing))
            return wrapper
        return fail
    return unittest.skipIf(bool(missing), "missing dependency: " + ", ".join(missing))


def pdf_bytes(pages=1, text="Fixture"):
    """Build a minimal valid PDF using an unembedded standard font."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids ["
        + b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(pages))
        + b"] /Count %d >>" % pages,
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index in range(pages):
        stream = b"BT /F1 24 Tf 72 720 Td (%s page %d) Tj ET" % (
            text.encode("ascii"),
            index + 1,
        )
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (5 + 2 * index)
        )
        objects.append(
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        )
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    data += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    data += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    return bytes(data)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="utility-test-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.home = self.work / "home"
        self.home.mkdir()
        self.inputs = self.work / "inputs"
        self.inputs.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.home / "config"),
            XDG_STATE_HOME=str(self.home / "state"),
            XDG_CACHE_HOME=str(self.home / "cache"),
            XDG_DATA_HOME=str(self.home / "data"),
            XDG_RUNTIME_DIR=str(self.home / "runtime"),
            TMPDIR=str(self.work),
        )
        for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME",
                    "XDG_DATA_HOME", "XDG_RUNTIME_DIR"):
            Path(self.env[key]).mkdir(mode=0o700)

    def cli(self, *args, code=0, env=None):
        result = subprocess.run(
            [sys.executable, str(ROOT / "lib/core.py"), *map(str, args)],
            env=env or self.env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        self.assertEqual(result.returncode, code, result.stderr + "\n" + result.stdout)
        return result

    def file(self, name="sample.txt", data=b"fixture data\n"):
        path = self.inputs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def pdf(self, name="sample.pdf", pages=1, text="Fixture"):
        return self.file(name, pdf_bytes(pages, text))


class Common(Fixture):
    def test_digest_matches_sha256_and_preserves_source(self):
        for size in (0, 1, 1024 * 1024 + 37):
            with self.subTest(size=size):
                data = (bytes(range(256)) * (size // 256 + 1))[:size]
                source = self.file("digest.bin", data)
                before = source.stat()
                self.assertEqual(core.digest(source), hashlib.sha256(data).hexdigest())
                after = source.stat()
                self.assertEqual(source.read_bytes(), data)
                self.assertEqual((before.st_ino, before.st_size, before.st_mtime_ns),
                                 (after.st_ino, after.st_size, after.st_mtime_ns))

    def test_digest_handles_short_reads_without_unbounded_reads(self):
        data = b"short reads" * 1000

        class ShortReads(io.BytesIO):
            def read(self, size=-1):
                if not 0 < size <= 1024 * 1024:
                    raise AssertionError("unbounded digest read")
                return super().read(min(size, 7))

        stream = ShortReads(data)
        source = mock.Mock()
        source.open.return_value = stream
        self.assertEqual(core.digest(source), hashlib.sha256(data).hexdigest())
        self.assertTrue(stream.closed)

    def test_fixture_replaces_inherited_xdg_paths(self):
        caller = self.work / "caller-state"
        caller.mkdir()
        keys = ("HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME",
                "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "TMPDIR")
        with mock.patch.dict(os.environ, {key: str(caller) for key in keys}):
            fixture = Fixture()
            fixture.setUp()
            self.addCleanup(fixture.doCleanups)
        for key in keys:
            with self.subTest(key=key):
                path = Path(fixture.env[key])
                self.assertTrue(path.is_relative_to(fixture.work))
                self.assertTrue(path.is_dir())
        self.assertEqual(list(caller.iterdir()), [])

    def test_help_every_tool(self):
        for tool in core.catalog():
            with self.subTest(tool=tool["name"]):
                self.cli(tool["name"], "--help")

    def test_list_and_version(self):
        listing = self.cli("list").stdout
        for tool in core.catalog():
            self.assertIn(tool["name"], listing)
        self.assertEqual(self.cli("--version").stdout.strip(),
                         (ROOT / "VERSION").read_text().strip())

    def test_wrappers(self):
        for path in sorted(ROOT.glob("**/*.sh")):
            if "conversion" in path.parts or "util" in path.parts:
                r = subprocess.run(
                    ["bash", str(path), "--help"], capture_output=True, env=self.env
                )
                self.assertEqual(r.returncode, 0, str(path))

    def test_manifest_hostile_names(self):
        names = [
            "a space.txt",
            "-dash.txt",
            "[brackets]*?.txt",
            "unicodé.txt",
            "line\nbreak.txt",
            "$(touch SHOULD_NOT_EXIST).txt",
        ]
        for name in names:
            self.file(name)
        result = json.loads(self.cli("hash-manifest", self.inputs).stdout)
        self.assertEqual({row["path"] for row in result["results"]}, set(names))
        self.assertFalse((self.work / "SHOULD_NOT_EXIST").exists())
        self.assertFalse((self.inputs / "SHOULD_NOT_EXIST").exists())

    def test_summary_counts_document_types_only(self):
        self.file("report.PDF", b"abc")
        self.file("nested/notes.txt", b"12345")
        self.file("book.epub", b"12")
        self.file("empty.md", b"")
        self.file("photo.jpg", b"not a document")
        self.file("README", b"x")
        (self.inputs / "ignored-link.pdf").symlink_to(self.inputs / "report.PDF")
        response = json.loads(
            self.cli("document-summary", self.inputs, self.inputs / "nested").stdout
        )
        self.assertEqual(response["failures"], [])
        self.assertEqual(
            response["results"],
            [
                {
                    "file_count": 4,
                    "total_bytes": 10,
                    "empty_files": 1,
                    "min_bytes": 0,
                    "max_bytes": 5,
                    "extensions": [
                        {"extension": ".epub", "file_count": 1, "total_bytes": 2},
                        {"extension": ".md", "file_count": 1, "total_bytes": 0},
                        {"extension": ".pdf", "file_count": 1, "total_bytes": 3},
                        {"extension": ".txt", "file_count": 1, "total_bytes": 5},
                    ],
                }
            ],
        )

    def test_summary_does_not_read_contents_or_run_tools(self):
        self.file("not-really.pdf", b"arbitrary data")
        tool = next(t for t in core.catalog() if t["name"] == "document-summary")
        args = core.parser(tool).parse_args([str(self.inputs)])
        with (
            mock.patch.object(Path, "open", side_effect=AssertionError("content read")),
            mock.patch.object(core, "run", side_effect=AssertionError("tool invoked")),
        ):
            good, bad = core.execute(tool, args)
        self.assertEqual(good[0]["total_bytes"], 14)
        self.assertEqual(bad, [])

    def test_summary_empty_and_write_guards(self):
        self.cli("document-summary", self.inputs, code=1)
        source = self.file("empty.txt", b"")
        response = json.loads(self.cli("document-summary", source).stdout)
        self.assertEqual(response["results"][0]["empty_files"], 1)
        self.cli("document-summary", "--apply", source, code=2)
        self.cli("document-summary", "--output", self.work / "output", source, code=2)

    def test_exclude_relative_paths_and_repeated_patterns(self):
        self.file("keep.txt")
        self.file("cache/nested/skip.txt")
        self.file("line\nbreak.tmp")
        self.file("UPPER.TMP")
        result = json.loads(
            self.cli(
                "hash-manifest", "--exclude", "cache/*", "--exclude=*.tmp", self.inputs
            ).stdout
        )
        self.assertEqual(
            {r["path"] for r in result["results"]}, {"keep.txt", "UPPER.TMP"}
        )
        self.cli("hash-manifest", "--exclude", "*", self.inputs, code=1)
        self.cli("hash-manifest", "--exclude=", self.inputs, code=2)

    def test_exclude_write_plan(self):
        self.file("keep.txt")
        self.file("skip.txt")
        output = self.work / "outputs"
        response = json.loads(
            self.cli(
                "text-to-utf8", "--exclude", "skip*", "--output-dir", output, self.inputs
            ).stdout
        )
        self.assertEqual(len(response["results"]), 1)
        self.assertEqual(response["results"][0]["status"], "planned")
        self.assertFalse(output.exists())

    def test_manifest_response_roundtrip_and_exclusions(self):
        self.file("nested/unicodé\nfile.txt")
        ignored = self.file("ignored.tmp")
        manifest = self.work / "manifest.json"
        manifest.write_text(self.cli("hash-manifest", self.inputs).stdout)
        self.cli("hash-verify", "--manifest", manifest, self.inputs)
        ignored.write_bytes(b"changed")
        self.cli("hash-verify", "--manifest", manifest, self.inputs, code=1)
        self.cli("hash-verify", "--manifest", manifest, "--exclude", "*.tmp", self.inputs)
        self.file("nested/unicodé\nfile.txt", b"modified")
        self.cli("hash-verify", "--manifest", manifest, "--exclude", "*.tmp",
                 self.inputs, code=1)

    def test_manifest_missing_and_extra(self):
        self.file()
        manifest = self.work / "manifest.json"
        manifest.write_text("[]")
        self.cli("hash-verify", "--manifest", manifest, self.inputs, code=1)
        self.cli("hash-verify", self.inputs, code=2)

    def test_manifest_rejects_symlink_paths(self):
        self.file()
        manifest = self.home / "manifest.json"
        manifest.write_text(self.cli("hash-manifest", self.inputs).stdout)
        link = self.work / "manifest-link.json"
        link.symlink_to(manifest)
        result = self.cli("hash-verify", "--manifest", link, self.inputs, code=1)
        self.assertIn("symlink input is not supported", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_manifest_rejects_ambiguous_generation(self):
        self.file()
        other = self.work / "other"
        other.mkdir()
        (other / "sample.txt").write_bytes(b"another root")
        result = self.cli("hash-manifest", self.inputs, other, code=1)
        self.assertIn("ambiguous duplicate relative paths", result.stderr)

    def test_manifest_rejects_bad_schema(self):
        self.file()
        valid = {"path": "sample.txt", "sha256": "a" * 64, "bytes": 12}
        cases = [
            None,
            3,
            [3],
            [{}],
            [dict(valid, path="../escape")],
            [dict(valid, path="/absolute")],
            [dict(valid, path="a//b")],
            [dict(valid, sha256="broken")],
            [dict(valid, bytes=True)],
            [valid, valid],
            {"tool": "document-summary", "results": [], "failures": []},
            {"tool": "hash-manifest", "results": [], "failures": ["failed"]},
        ]
        manifest = self.work / "manifest.json"
        for data in cases:
            with self.subTest(data=data):
                manifest.write_text(json.dumps(data))
                result = self.cli(
                    "hash-verify", "--manifest", manifest, self.inputs, code=1
                )
                self.assertNotIn("Traceback", result.stderr)

    def test_config_rejects_symlinks_and_bad_json(self):
        self.file()
        config = self.home / "settings.json"
        config.write_text(json.dumps({"roots": [str(self.inputs)], "jobs": 2}))
        self.cli("hash-manifest", "--config", config)
        link = self.work / "config-link.json"
        link.symlink_to(config)
        result = self.cli("hash-manifest", "--config", link, code=2)
        self.assertIn("symlink input is not supported", result.stderr)
        config.write_text("{ broken")
        self.cli("hash-manifest", "--config", config, code=2)
        config.write_text(json.dumps({"roots": [], "unexpected": 1}))
        self.cli("hash-manifest", "--config", config, code=2)

    def test_default_config_namespace(self):
        self.file()
        config = Path(self.env["XDG_CONFIG_HOME"]) / core.SUITE / "config.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"roots": [str(self.inputs)]}))
        rows = json.loads(self.cli("hash-manifest").stdout)["results"]
        self.assertEqual([row["path"] for row in rows], ["sample.txt"])

    def test_ordered_work_bounds_input_consumption(self):
        consumed = 0
        received = 0

        def items():
            nonlocal consumed
            for value in range(100):
                consumed += 1
                self.assertLessEqual(consumed - received, 4)
                yield value

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for value in core.ordered_work(pool, lambda x: x * 2, items(), 4):
                self.assertEqual(value, received * 2)
                received += 1
        self.assertEqual(received, 100)

    def test_no_inputs_and_bad_flags(self):
        self.cli("hash-manifest", code=2)
        self.cli("hash-manifest", "--not-a-flag", code=2)
        self.cli("unknown", code=2)
        self.file()
        for value in ("0", "33", "bad"):
            self.cli("hash-manifest", "-j", value, self.inputs, code=2)
        self.cli("hash-manifest", "--max-bytes", "0", self.inputs, code=2)
        self.cli("text-to-utf8", "--encoding", "no-such-codec", "-o",
                 self.work / "out.txt", self.inputs, code=2)
        self.cli("text-to-utf8", self.inputs, code=2)
        self.cli("text-to-utf8", "-o", self.work / "a", "--output-dir", self.work / "b",
                 self.inputs, code=2)

    def test_symlinks(self):
        source = self.file()
        link = self.work / "link.txt"
        link.symlink_to(source)
        self.cli("hash-manifest", link, code=1)
        nested = self.inputs / "nested"
        nested.symlink_to(self.home, target_is_directory=True)
        rows = json.loads(self.cli("hash-manifest", self.inputs).stdout)["results"]
        self.assertEqual(len(rows), 1)

    def test_symlink_before_parent_component_is_rejected(self):
        source = self.file()
        target = self.home / "nested"
        target.mkdir()
        link = self.inputs / "link"
        link.symlink_to(target, target_is_directory=True)
        supplied = link / ".." / source.name
        result = self.cli("hash-manifest", supplied, code=1)
        self.assertIn("symlink input is not supported", result.stderr)
        report = link / ".." / "report.json"
        result = self.cli("hash-manifest", "-S", report, source, code=1)
        self.assertIn("symlink input is not supported", result.stderr)
        self.assertFalse((self.inputs / "report.json").exists())

    def test_symlinked_output_parent_is_rejected(self):
        self.file()
        real = self.work / "real-output"
        real.mkdir()
        (self.work / "output-link").symlink_to(real, target_is_directory=True)
        self.cli("text-to-utf8", "--apply", "--output-dir", self.work / "output-link",
                 self.inputs, code=1)
        self.assertEqual(list(real.iterdir()), [])

    def test_missing_and_empty(self):
        self.cli("hash-manifest", self.work / "missing", code=1)
        self.cli("hash-manifest", self.inputs, code=1)

    def test_logs_and_dry_run(self):
        self.file()
        log = self.work / "success.json"
        self.cli("hash-manifest", "--dry-run", "-S", log, self.inputs)
        self.assertFalse(log.exists())
        self.cli("hash-manifest", "-S", log, self.inputs)
        self.assertEqual(len(json.loads(log.read_text())), 1)
        self.cli("hash-manifest", "-S", log, self.inputs, code=2)

    def test_output_inside_inputs_is_refused(self):
        self.file()
        result = self.cli("text-to-utf8", "--apply", "--output-dir", self.inputs / "out",
                          self.inputs, code=2)
        self.assertIn("outside source inputs", result.stderr)
        self.assertFalse((self.inputs / "out").exists())

    def test_missing_dependency_is_exit_two(self):
        self.pdf()
        empty = self.work / "empty-path"
        empty.mkdir()
        env = dict(self.env, PATH=str(empty))
        for tool in ("pdf-verify", "pdf-info", "pdf-fonts"):
            with self.subTest(tool=tool):
                response = json.loads(self.cli(tool, self.inputs, code=2, env=env).stdout)
                self.assertTrue(response["failures"][0]["dependency"])
                self.assertIn("missing dependency", response["failures"][0]["error"])
        output = self.work / "outputs"
        self.cli("pdf-to-pdfa", "--apply", "--output-dir", output, self.inputs,
                 code=2, env=env)
        self.assertEqual(list(output.rglob("*.pdf")) if output.exists() else [], [])


class Publication(Fixture):
    def assert_no_staging(self):
        self.assertEqual(list(self.work.glob(".utility-*")), [])

    def test_existing_destination_prevents_callbacks(self):
        target = self.work / "existing"
        target.write_bytes(b"original")
        writer, verifier = mock.Mock(), mock.Mock()
        with self.assertRaises(FileExistsError):
            core.publish(target, writer, verifier)
        writer.assert_not_called()
        verifier.assert_not_called()
        self.assertEqual(target.read_bytes(), b"original")
        self.assert_no_staging()

    def test_writer_failure_cleans_partial_output(self):
        target = self.work / "output"
        verifier = mock.Mock()

        def writer(path):
            path.write_bytes(b"partial")
            raise OSError("injected write failure")

        with self.assertRaisesRegex(OSError, "injected write failure"):
            core.publish(target, writer, verifier)
        verifier.assert_not_called()
        self.assertFalse(target.exists())
        self.assert_no_staging()

    def test_missing_output_prevents_verification(self):
        target = self.work / "output"
        verifier = mock.Mock()
        with self.assertRaisesRegex(RuntimeError, "produced no output"):
            core.publish(target, lambda _: None, verifier)
        verifier.assert_not_called()
        self.assertFalse(target.exists())
        self.assert_no_staging()

    def test_rejected_verification_does_not_publish(self):
        target = self.work / "output"

        def reject(_):
            raise ValueError("verification failed")

        with self.assertRaises(ValueError):
            core.publish(target, lambda p: p.write_bytes(b"data"), reject)
        self.assertFalse(target.exists())
        self.assert_no_staging()

    def test_link_failure_cleans_verified_output(self):
        target = self.work / "output"
        with mock.patch.object(core.os, "link", side_effect=OSError("injected link failure")):
            with self.assertRaisesRegex(OSError, "injected link failure"):
                core.publish(target, lambda p: p.write_bytes(b"complete"), lambda _: None)
        self.assertFalse(target.exists())
        self.assert_no_staging()

    def test_atomic_race(self):
        target = self.work / "output"

        def writer(p):
            p.write_bytes(b"new")
            target.write_bytes(b"other writer")

        with self.assertRaises(FileExistsError):
            core.publish(target, writer, lambda _: None)
        self.assertEqual(target.read_bytes(), b"other writer")
        self.assert_no_staging()

    def test_concurrent_publishers_have_one_winner(self):
        import threading

        target = self.work / "output"
        ready = threading.Barrier(2, timeout=10)

        def attempt(payload):
            def writer(path):
                path.write_bytes(payload)
                ready.wait()

            try:
                core.publish(target, writer, lambda p: self.assertEqual(p.read_bytes(), payload))
                return payload
            except FileExistsError:
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, [b"first", b"second"]))
        winners = [value for value in outcomes if value is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(target.read_bytes(), winners[0])
        self.assert_no_staging()

    def test_tree_publication_is_no_clobber_and_verified(self):
        target = self.work / "tree"

        def writer(stage):
            (stage / "one").write_bytes(b"1")

        def reject(_):
            raise ValueError("tree rejected")

        with self.assertRaises(ValueError):
            core.publish_tree(target, writer, reject)
        self.assertFalse(target.exists())
        core.publish_tree(target, writer, lambda _: None)
        self.assertEqual((target / "one").read_bytes(), b"1")
        with self.assertRaises(FileExistsError):
            core.publish_tree(target, writer, lambda _: None)
        self.assert_no_staging()

    def test_tree_rename_race_keeps_existing_directory(self):
        target = self.work / "tree"

        def writer(stage):
            (stage / "new").write_bytes(b"new")
            target.mkdir()
            (target / "other").write_bytes(b"other writer")

        with self.assertRaises(OSError):
            core.publish_tree(target, writer, lambda _: None)
        self.assertEqual([p.name for p in target.iterdir()], ["other"])
        self.assert_no_staging()


if __name__ == "__main__":
    unittest.main()
