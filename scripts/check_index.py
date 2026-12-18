#!/usr/bin/env python3
"""
Check the store index, and that every release is what it claims to be.

Usage::

    python scripts/check_index.py              # check index.json, download releases
    python scripts/check_index.py --offline    # only the structure (no downloads)
    python scripts/check_index.py --digest DIR # print the digest of a plugin folder

For each release the pinned commit is downloaded from codeload.github.com, the
plugin's folder is found, and these must hold (the same rules MCMS applies
when it installs a plugin from the store):

* ``plugin.json`` has the release's identifier and version;
* the folder holds only ``plugin.json``, the files it declares and README,
  LICENSE or CHANGELOG files;
* the digest of the files equals the release's ``sha256``.

The digest must stay identical to ``mcms.plugins.package.check_package``:
SHA-256 over the files sorted by path, each as its UTF-8 path, a zero byte,
and the SHA-256 of its bytes (``.DS_Store`` and ``Thumbs.db`` left out).

Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")
VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
REPOSITORY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")

RESOURCE_DIRECTORIES = {
    "templates": "templates",
    "js": "js",
    "css": "css",
    "editor_js": "editor/js",
    "editor_css": "editor/css",
}
EXTRA_FILES = {"README.md", "README.txt", "LICENSE", "LICENSE.md", "LICENSE.txt", "CHANGELOG.md"}
IGNORED_FILES = {".DS_Store", "Thumbs.db"}
MAX_ARCHIVE = 50 * 1024 * 1024


class Problem(Exception):
    """Something in the index or a release is wrong."""


# --- The digest (keep identical to mcms.plugins.package) ------------------------------------


def package_files(folder: Path) -> list[tuple[str, Path]]:
    """Return the package's files as (relative path, path), links refused."""
    files = []
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise Problem(f"links are not allowed: {path.relative_to(folder)}")
        if path.is_file() and path.name not in IGNORED_FILES:
            files.append((path.relative_to(folder).as_posix(), path))
    return files


def digest(folder: Path) -> str:
    """Return the digest of a plugin folder (as MCMS computes it)."""
    total = hashlib.sha256()
    for relative, path in sorted(package_files(folder)):
        total.update(relative.encode("utf-8") + b"\x00")
        total.update(hashlib.sha256(path.read_bytes()).digest())
    return total.hexdigest()


def check_folder(folder: Path) -> dict[str, Any]:
    """Check a plugin folder's files against its plugin.json; return the manifest."""
    manifest_path = folder / "plugin.json"
    if not manifest_path.is_file():
        raise Problem("no plugin.json in the plugin folder")
    manifest = json.loads(manifest_path.read_text("utf-8"))
    declared = {"plugin.json"}
    for kind, directory in RESOURCE_DIRECTORIES.items():
        for name in manifest.get(kind, []):
            declared.add(f"{directory}/{name}")
    for relative, _path in package_files(folder):
        if relative not in declared and relative not in EXTRA_FILES:
            raise Problem(f"'{relative}' is not declared in plugin.json")
    for relative in declared:
        if not (folder / relative).is_file():
            raise Problem(f"declared file missing: {relative}")
    return manifest


# --- The index -------------------------------------------------------------------------------


def check_structure(index: Any) -> list[tuple[str, dict[str, Any]]]:
    """Check the index's structure; return (identifier, release) pairs."""
    if not isinstance(index, dict) or index.get("format") != 1:
        raise Problem('index.json must be an object with "format": 1')
    plugins = index.get("plugins")
    if not isinstance(plugins, list):
        raise Problem('index.json must have a "plugins" list')
    releases = []
    identifiers: set[str] = set()
    for position, plugin in enumerate(plugins):
        where = f"plugins[{position}]"
        if not isinstance(plugin, dict):
            raise Problem(f"{where} must be an object")
        for key in ("identifier", "name", "description", "author"):
            if not isinstance(plugin.get(key), str) or not plugin[key].strip():
                raise Problem(f"{where}.{key} must be a non-empty string")
        identifier = plugin["identifier"]
        if not IDENTIFIER.fullmatch(identifier):
            raise Problem(f"{where}.identifier is not valid")
        if identifier in identifiers:
            raise Problem(f"'{identifier}' is listed twice")
        identifiers.add(identifier)
        if plugin.get("homepage") and not str(plugin["homepage"]).startswith("https://"):
            raise Problem(f"{where}.homepage must be https")
        versions: set[str] = set()
        if not isinstance(plugin.get("releases"), list) or not plugin["releases"]:
            raise Problem(f"{where}.releases must be a non-empty list")
        for number, release in enumerate(plugin["releases"]):
            spot = f"{where}.releases[{number}]"
            if not isinstance(release, dict):
                raise Problem(f"{spot} must be an object")
            checks = {
                "version": VERSION,
                "repository": REPOSITORY,
                "commit": COMMIT,
                "sha256": DIGEST,
            }
            for key, pattern in checks.items():
                if not isinstance(release.get(key), str) or not pattern.fullmatch(release[key]):
                    raise Problem(f"{spot}.{key} is missing or not valid")
            if release["version"] in versions:
                raise Problem(f"{spot}: version {release['version']} is listed twice")
            versions.add(release["version"])
            path = str(release.get("path", "")).strip("/")
            if path and any(part in ("", ".", "..") for part in path.split("/")):
                raise Problem(f"{spot}.path must be a folder inside the repository")
            releases.append((identifier, release))
    return releases


def download(url: str) -> bytes:
    """Download an HTTPS URL (no redirects followed, size-limited)."""
    request = urllib.request.Request(url, headers={"User-Agent": "mcms-plugin-store check"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body: bytes = response.read(MAX_ARCHIVE + 1)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise Problem(
                f"could not download {url}: GitHub has no such commit in a public "
                "repository. Check that the repository is public (store plugins "
                "are downloaded without signing in), that its name is right, and "
                "that the commit is pushed (git branch -r --contains <commit>) and "
                "belongs to the plugin's repository, not the store's."
            ) from error
        raise Problem(f"could not download {url}: {error}") from error
    except urllib.error.URLError as error:
        raise Problem(f"could not download {url}: {error}") from error
    if len(body) > MAX_ARCHIVE:
        raise Problem(f"{url} is larger than 50 MiB")
    return body


def check_release(identifier: str, release: dict[str, Any]) -> None:
    """Download a release's commit and check it."""
    url = f"https://codeload.github.com/{release['repository']}/zip/{release['commit']}"
    archive = zipfile.ZipFile(io.BytesIO(download(url)))
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        for entry in archive.infolist():
            name = entry.filename
            if PurePosixPath(name).is_absolute() or ".." in name.split("/"):
                raise Problem(f"unsafe path in the archive: {name}")
        archive.extractall(target)
        tops = [path for path in target.iterdir()]
        base = tops[0] if len(tops) == 1 and tops[0].is_dir() else target
        folder = base.joinpath(*[p for p in str(release.get("path", "")).strip("/").split("/") if p])
        manifest = check_folder(folder)
        if manifest.get("identifier") != identifier or manifest.get("version") != release["version"]:
            raise Problem(
                f"plugin.json says {manifest.get('identifier')} {manifest.get('version')}, "
                f"the index says {identifier} {release['version']}"
            )
        found = digest(folder)
        if found != release["sha256"]:
            raise Problem(f"digest is {found}, the index says {release['sha256']}")


def main(argv: list[str] | None = None) -> int:
    """Run the checks; return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--offline", action="store_true", help="Do not download releases.")
    parser.add_argument("--digest", metavar="DIR", help="Print the digest of a plugin folder.")
    parser.add_argument("--index", default=str(ROOT / "index.json"))
    options = parser.parse_args(argv)

    if options.digest:
        folder = Path(options.digest)
        try:
            check_folder(folder)
        except Problem as problem:
            print(f"error: {problem}", file=sys.stderr)
            return 1
        print(digest(folder))
        return 0

    try:
        index = json.loads(Path(options.index).read_text("utf-8"))
        releases = check_structure(index)
    except (Problem, json.JSONDecodeError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(f"index.json: {len(releases)} release(s), structure OK")
    if options.offline:
        return 0

    failures = 0
    for identifier, release in releases:
        try:
            check_release(identifier, release)
        except Problem as problem:
            failures += 1
            print(f"error: {identifier} {release['version']}: {problem}", file=sys.stderr)
        else:
            print(f"{identifier} {release['version']}: OK")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
