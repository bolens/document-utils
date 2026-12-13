"""Regression coverage for repository validation rules in scripts/check.py."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("repository_check", ROOT / "scripts/check.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class CatalogChecks(unittest.TestCase):
    def test_repository_catalog_is_valid(self):
        tools = json.loads((ROOT / "lib/catalog.json").read_text())
        self.assertEqual(CHECK.catalog_errors(tools), [])

    def test_invalid_catalog_entries_are_reported(self):
        base = {"name": "pdf-x", "mode": "read", "category": "audit", "description": "Ok."}
        cases = [
            [base, base],
            [dict(base, name="Bad Name")],
            [dict(base, mode="delete")],
            [dict(base, category="network")],
            [dict(base, description="no period")],
            [dict(base, extensions=[".PDF"])],
        ]
        for tools in cases:
            with self.subTest(tools=tools):
                self.assertNotEqual(CHECK.catalog_errors(tools), [])

    def test_write_tools_never_target_network_or_deletion(self):
        for tool in json.loads((ROOT / "lib/catalog.json").read_text()):
            with self.subTest(tool=tool["name"]):
                self.assertNotIn("delete", tool["operation"])
                self.assertNotIn("fetch", tool["operation"])


class CiPins(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "woodpecker.yml"

    def test_repository_ci_images_are_pinned(self):
        self.assertEqual(CHECK.woodpecker_errors(ROOT), [])

    def test_tag_only_image_is_rejected(self):
        self.path.write_text("steps:\n  - name: x\n    image: docker.io/library/python:3.11\n")
        self.assertEqual(len(CHECK.ci_pin_errors(self.path)), 1)

    def test_digest_image_is_accepted(self):
        self.path.write_text("    image: python:3.11@sha256:" + "a" * 64 + "\n")
        self.assertEqual(CHECK.ci_pin_errors(self.path), [])

    def test_local_backend_shell_image_is_not_a_container_pin(self):
        self.path.write_text("labels:\n  backend: local\nsteps:\n  - name: x\n    image: bash\n")
        self.assertEqual(CHECK.ci_pin_errors(self.path), [])

    def test_missing_pipeline_is_reported(self):
        self.assertEqual(CHECK.ci_pin_errors(self.path), ["missing woodpecker.yml"])

    def test_pipelines_live_in_woodpecker_directory(self):
        self.assertEqual(
            CHECK.woodpecker_errors(self.root), ["missing .woodpecker/woodpecker.yml"]
        )
        (self.root / ".woodpecker").mkdir()
        (self.root / ".woodpecker.yml").write_text("steps: []\n")
        (self.root / ".woodpecker/woodpecker.yml").write_text("steps: []\n")
        (self.root / ".woodpecker/extra.yml").write_text("    image: python:3.11\n")
        self.assertEqual(
            CHECK.woodpecker_errors(self.root),
            ["move .woodpecker.yml to .woodpecker/woodpecker.yml", "unpinned CI image: python:3.11"],
        )


if __name__ == "__main__":
    unittest.main()
