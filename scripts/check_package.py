#!/usr/bin/env python3
"""Verify a library archive and optionally prepare independent consumer builds."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts" / "fixtures" / "idf_package_consumer"
MANIFEST = "idf_component.yml"
PACKAGE_METADATA = {"library.json", MANIFEST, "CMakeLists.txt", "LICENSE", "README.md",
                    "CHANGELOG.md"}


class ManifestLoader(yaml.SafeLoader):
    """Reject ambiguous mappings during the Compote manifest comparison."""

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ValueError("Duplicate key in ESP-IDF manifest")
        return mapping


def package_files():
    library = json.loads((ROOT / "library.json").read_text(encoding="utf-8"))
    idf = yaml.load((ROOT / MANIFEST).read_bytes(), Loader=ManifestLoader)
    names = library["export"]["include"]
    if idf["files"] != {"exclude": ["**/*"], "include": names}:
        raise ValueError("The ESP-IDF and PlatformIO export lists differ")
    if idf["version"] != library["version"]:
        raise ValueError("The package versions differ")
    if len(set(names)) != len(names):
        raise ValueError("Duplicate paths in the package export list")
    required = PACKAGE_METADATA.copy()
    required.update(path.relative_to(ROOT).as_posix()
                    for folder, pattern in (("include/SEN059x", "*.h"), ("src", "*.cpp"))
                    for path in (ROOT / folder).rglob(pattern))
    for name in names:
        path = PurePosixPath(name)
        if (path.is_absolute() or ".." in path.parts or path.as_posix() != name
                or any(char in name for char in "\\:*?[]")):
            raise ValueError(f"Expected an exact repository-relative file: {name!r}")
    if missing_headers := {f"include/{header}" for header in library["headers"]} - required:
        raise ValueError(f"Invalid PlatformIO entry headers: {sorted(missing_headers)}")
    if set(names) != required:
        raise ValueError(f"Export inventory mismatch: missing {sorted(required - set(names))}, "
                         f"extra {sorted(set(names) - required)}")

    return {name: (ROOT / name).read_bytes() for name in names}


def compote_manifest_matches(content, source):
    manifest = yaml.load(content, Loader=ManifestLoader)
    if not isinstance(manifest, dict):
        raise ValueError("Expected an ESP-IDF manifest mapping")
    if "repository_info" in manifest:
        # Compote can add repository provenance when packing a component.
        info = manifest.pop("repository_info")
        if (not isinstance(info, dict) or info.keys() - {"commit_sha", "path"}
                or not isinstance(info.get("commit_sha"), str)
                or not re.fullmatch(r"[0-9a-f]{40}", info["commit_sha"])
                or info.get("path", ".") not in ("", ".")):
            raise ValueError("Invalid Compote repository metadata")
    return manifest == yaml.load(source, Loader=ManifestLoader)


def check_archive(archive, sources, *, allow_compote):
    directories = {p.as_posix() for name in sources for p in PurePosixPath(name).parents}
    seen = set()
    files = {}
    with archive.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as packed:
            for member in packed:
                # The native packer includes a root directory and prefixes its members with ./.
                name = member.name.removeprefix("./")
                if name in seen:
                    raise ValueError(f"Duplicate archive entry: {member.name}")
                seen.add(name)
                if member.isdir() and name in directories:
                    continue
                if not member.isfile() or name not in sources:
                    raise ValueError(f"Unexpected archive entry: {member.name}")
                compare_manifest = allow_compote and name == MANIFEST
                if not compare_manifest and member.size != len(sources[name]):
                    raise ValueError(f"Changed archive file: {name}")
                with packed.extractfile(member) as content:
                    data = content.read()
                if data != sources[name] and not (
                        compare_manifest and compote_manifest_matches(data, sources[name])):
                    raise ValueError(f"Changed archive file: {name}")
                files[name] = data
    if missing := sources.keys() - files.keys():
        raise ValueError(f"Missing archive files: {sorted(missing)}")
    print(f"Verified {len(files)} archive entries against the source files and both manifests.")
    print(f"SHA-256 {digest.hexdigest()}  {archive}")
    return files


def pack_and_check(archive):
    sources = package_files()
    pio = str(ROOT / "scripts" / "pio.cmd") if os.name == "nt" else "pio"
    subprocess.run([pio, "pkg", "pack", str(ROOT), "--output", str(archive)], check=True)
    return check_archive(archive, sources, allow_compote=False)


def prepare_idf(destination, files):
    destination = destination.resolve()
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError(f"Expected a new or empty fixture directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        project = Path(temporary) / "project"
        shutil.copytree(FIXTURE, project)
        for name, data in files.items():
            path = project / "components" / "sen059x" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        if destination.exists():
            destination.rmdir()  # Succeeds only if the directory is still empty.
        project.rename(destination)
    print(f"Prepared ESP-IDF consumer at {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, metavar="PATH",
                        help="Verify an existing PlatformIO or Compote gzip tar archive.")
    parser.add_argument("--prepare-idf", type=Path, metavar="DIRECTORY",
                        help="Install into a fixture with ESP-IDF and desktop consumers.")
    args = parser.parse_args()
    if args.archive:
        files = check_archive(args.archive, package_files(), allow_compote=True)
    else:
        with TemporaryDirectory(prefix="sen059x-pack-") as temporary:
            files = pack_and_check(Path(temporary) / "sen059x.tar.gz")
    if args.prepare_idf:
        prepare_idf(args.prepare_idf, files)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError,
            tarfile.TarError, yaml.YAMLError) as error:
        sys.exit(f"Package check failed: {error}")
