"""Tests of scripts/check_index.py (offline; run: python -m unittest)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_index.py"
spec = importlib.util.spec_from_file_location("check_index", SCRIPT)
assert spec and spec.loader
check_index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_index)

COMMIT = "0123456789abcdef0123456789abcdef01234567"


def release(**changes: str) -> dict[str, str]:
    return {
        "version": "1.0.0",
        "repository": "someone/example-plugin",
        "commit": COMMIT,
        "sha256": "a" * 64,
        **changes,
    }


def index(*releases: dict[str, str], identifier: str = "example") -> dict[str, object]:
    return {
        "format": 1,
        "plugins": [
            {
                "identifier": identifier,
                "name": "Example",
                "description": "An example.",
                "author": "Someone",
                "releases": list(releases),
            }
        ],
    }


class StructureTests(unittest.TestCase):
    def test_the_published_index_is_valid(self) -> None:
        data = json.loads((SCRIPT.parent.parent / "index.json").read_text("utf-8"))
        check_index.check_structure(data)

    def test_a_valid_release(self) -> None:
        self.assertEqual(len(check_index.check_structure(index(release()))), 1)

    def test_invalid_releases(self) -> None:
        for change in (
            {"commit": "main"},
            {"repository": "not a repo"},
            {"sha256": "short"},
            {"version": "1.0"},
        ):
            with self.subTest(change=change), self.assertRaises(check_index.Problem):
                check_index.check_structure(index(release(**change)))

    def test_unsafe_paths_and_duplicates(self) -> None:
        with self.assertRaises(check_index.Problem):
            check_index.check_structure(index(release(path="../x")))
        with self.assertRaises(check_index.Problem):
            check_index.check_structure(index(release(), release()))
        with self.assertRaises(check_index.Problem):
            check_index.check_structure({"format": 2, "plugins": []})


class FolderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.folder = Path(self.directory.name)
        (self.folder / "js").mkdir()
        (self.folder / "js" / "example.js").write_text("// hi\n")
        (self.folder / "plugin.json").write_text(
            json.dumps({"identifier": "example", "version": "1.0.0", "js": ["example.js"]})
        )

    def tearDown(self) -> None:
        self.directory.cleanup()

    def test_digest_formula(self) -> None:
        expected = hashlib.sha256()
        for path in ("js/example.js", "plugin.json"):
            expected.update(path.encode() + b"\x00")
            expected.update(hashlib.sha256((self.folder / path).read_bytes()).digest())
        (self.folder / ".DS_Store").write_text("ignored")

        self.assertEqual(check_index.digest(self.folder), expected.hexdigest())

    def test_undeclared_files_are_refused(self) -> None:
        (self.folder / "server.py").write_text("import os")
        with self.assertRaises(check_index.Problem):
            check_index.check_folder(self.folder)

    def test_documentation_files_are_allowed(self) -> None:
        (self.folder / "README.md").write_text("Read me")
        check_index.check_folder(self.folder)


class DownloadTests(unittest.TestCase):
    def test_a_missing_commit_is_explained(self) -> None:
        import io
        import urllib.error
        from unittest import mock

        missing = urllib.error.HTTPError(
            "https://codeload.github.com/x/y/zip/0", 404, "Not Found", {}, io.BytesIO()
        )
        with mock.patch.object(check_index.urllib.request, "urlopen", side_effect=missing):
            with self.assertRaisesRegex(check_index.Problem, "public"):
                check_index.download("https://codeload.github.com/x/y/zip/0")


if __name__ == "__main__":
    unittest.main()
