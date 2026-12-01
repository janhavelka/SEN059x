#!/usr/bin/env python3
"""Execute the real version CLI against isolated copies of its input files."""

import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "library.json",
    "Doxyfile",
    "idf_component.yml",
    "include/SEN059x/Version.h",
    "scripts/generate_version.py",
)


class VersionGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="sen059x-version-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for relative in FILES:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        self.version = json.loads(self.read("library.json"))["version"]

    def read(self, relative):
        return (self.root / relative).read_text(encoding="utf-8")

    def write(self, relative, text):
        with (self.root / relative).open("w", encoding="utf-8", newline="\n") as output:
            output.write(text)

    def snapshot(self):
        return {
            relative: ((self.root / relative).read_bytes(),
                       (self.root / relative).stat().st_mtime_ns)
            for relative in FILES
        }

    def run_cli(self, *arguments, expected=0):
        result = subprocess.run(
            [sys.executable, str(self.root / "scripts/generate_version.py"), *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        return result

    def stale_manifest(self):
        text = self.read("idf_component.yml")
        stale = re.sub(r'^version:.*$', 'version: "0.0.0" # keep this comment',
                       text, count=1, flags=re.MULTILINE)
        self.assertNotEqual(text, stale)
        self.write("idf_component.yml", stale)
        return stale

    def test_check_rejects_stale_manifest_without_writing_any_file(self):
        self.stale_manifest()
        before = self.snapshot()
        result = self.run_cli("check", expected=1)
        self.assertIn("Out of date:", result.stdout)
        self.assertIn("idf_component.yml", result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_sync_updates_only_manifest_version_and_is_idempotent(self):
        stale = self.stale_manifest()
        # An unrelated nested dependency version must remain untouched, as must
        # metadata/export filters and the inline comment on the root version.
        stale += '\ncustom_metadata:\n  version: "8.7.6"\n'
        self.write("idf_component.yml", stale)
        before = self.snapshot()
        self.run_cli("sync")
        expected = stale.replace('version: "0.0.0"', f'version: "{self.version}"', 1)
        self.assertEqual(expected, self.read("idf_component.yml"))
        after = self.snapshot()
        for relative in FILES:
            if relative != "idf_component.yml":
                self.assertEqual(before[relative], after[relative])
        self.run_cli("sync")
        self.run_cli("check")
        self.assertEqual(after, self.snapshot())

    def test_source_version_change_synchronizes_all_three_outputs(self):
        data = json.loads(self.read("library.json"))
        data["version"] = "4.5.6"
        self.write("library.json", json.dumps(data, indent=2) + "\n")
        before = self.snapshot()
        result = self.run_cli("check", expected=1)
        for name in ("Version.h", "Doxyfile", "idf_component.yml"):
            self.assertIn(name, result.stdout)
        self.assertEqual(before, self.snapshot())
        self.run_cli("sync")
        self.assertIn('#define SEN059X_VERSION_STRING "4.5.6"',
                      self.read("include/SEN059x/Version.h"))
        self.assertRegex(self.read("Doxyfile"), r'PROJECT_NUMBER\s*=\s*"4\.5\.6"')
        self.assertIn('version: "4.5.6"', self.read("idf_component.yml"))
        self.run_cli("check")

    def test_set_and_bump_preserve_build_metadata_policy(self):
        self.run_cli("set", "2.3.4")
        self.run_cli("bump", "patch")
        self.assertEqual("2.3.5", json.loads(self.read("library.json"))["version"])
        self.assertIn('version: "2.3.5"', self.read("idf_component.yml"))
        header = self.read("include/SEN059x/Version.h")
        self.assertIn("#define SEN059X_BUILD_DATE __DATE__", header)
        self.assertIn("#define SEN059X_BUILD_TIME __TIME__", header)
        self.assertIn('#define SEN059X_GIT_COMMIT "unknown"', header)
        self.assertIn('#define SEN059X_GIT_STATUS "unknown"', header)
        self.run_cli("check")

    def test_prerelease_labels_survive_sync(self):
        self.run_cli("set", "1.2.3-dev.4")
        header = self.read("include/SEN059x/Version.h")
        self.assertIn('#define SEN059X_VERSION_STRING "1.2.3-dev.4"', header)
        self.assertIn("VERSION_CODE = 10203;", header)
        self.assertIn("VERSION_INT = 10203;", header)
        before = self.snapshot()
        self.run_cli("check")
        self.run_cli("check")
        self.assertEqual(before, self.snapshot())
        for malformed in ("1.2.3-dev.04", "1.2.3-dev.", "1.2.3-"):
            self.run_cli("set", malformed, expected=1)
        self.assertEqual(before, self.snapshot())

    def test_missing_or_duplicate_root_version_is_rejected_without_writes(self):
        original = self.read("idf_component.yml")
        for malformed in (
            re.sub(r'^version:.*\n', "", original, count=1, flags=re.MULTILINE),
            original + '\nversion: "9.9.9"\n',
        ):
            with self.subTest(manifest=malformed):
                self.write("idf_component.yml", malformed)
                before = self.snapshot()
                result = self.run_cli("sync", expected=1)
                self.assertIn("exactly one root version assignment", result.stderr)
                self.assertEqual(before, self.snapshot())

    def test_set_and_bump_reject_malformed_templates_without_writes(self):
        cases = (
            ("idf_component.yml", r'^version:.*\n', '\nversion: "9.9.9"\n',
             "exactly one root version assignment"),
            ("Doxyfile", r'^PROJECT_NUMBER[^\n]*\n', '\nPROJECT_NUMBER = "9.9.9"\n',
             "exactly one PROJECT_NUMBER assignment"),
        )
        for relative, pattern, duplicate, message in cases:
            original = self.read(relative)
            malformed_templates = (
                ("missing", re.sub(pattern, "", original, count=1, flags=re.MULTILINE)),
                ("duplicate", original + duplicate),
            )
            for label, malformed in malformed_templates:
                self.write(relative, malformed)
                for arguments in (("set", "4.5.6"), ("bump", "patch")):
                    with self.subTest(file=relative, error=label, command=arguments[0]):
                        before = self.snapshot()
                        result = self.run_cli(*arguments, expected=1)
                        self.assertIn(message, result.stderr)
                        self.assertEqual(before, self.snapshot())
            self.write(relative, original)

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "commit.gpgsign=false", *args],
            cwd=self.root, text=True, timeout=15,
        ).strip()

    def test_build_identity_uses_owning_checkout(self):
        output = self.root / "build" / "Identity.h"
        component = self.root / "components" / "sen059x"
        component.mkdir(parents=True)
        shutil.copyfile(self.root / "library.json", component / "library.json")

        def verify(library, app, library_commit, library_state, app_commit, app_state):
            self.run_cli("build-identity", str(library), str(app), str(output))
            macros = dict(re.findall(r'^#define (\w+) "([^"]+)"$', output.read_text(), re.M))
            self.assertEqual(macros, {
                "SEN059X_GIT_COMMIT": library_commit, "SEN059X_GIT_STATUS": library_state,
                "SEN059X_APP_GIT_COMMIT": app_commit, "SEN059X_APP_GIT_STATUS": app_state,
            })

        verify(component, self.root, "unknown", "unknown", "unknown", "unknown")
        self.git("init", "--quiet")
        self.git("add", "library.json")
        self.git("commit", "--quiet", "-m", "Fixture")
        sha = self.git("rev-parse", "--short", "HEAD")
        verify(self.root, self.root, sha, "clean", sha, "clean")
        first = output.read_bytes(), output.stat().st_mtime_ns
        verify(self.root, self.root, sha, "clean", sha, "clean")
        self.assertEqual(first, (output.read_bytes(), output.stat().st_mtime_ns))
        verify(component, self.root, "unknown", "unknown", sha, "clean")
        self.write("library.json", self.read("library.json") + "\n")
        verify(component, self.root, "unknown", "unknown", sha, "dirty")
        verify(self.root, self.root, sha, "dirty", sha, "dirty")

        # A build run from a Git hook can inherit the enclosing application's repository.
        with patch.dict(os.environ, GIT_DIR=str(self.root / ".git")):
            verify(component, self.root, "unknown", "unknown", sha, "dirty")

        self.git("-C", str(component), "init", "--quiet")
        self.git("-C", str(component), "add", "library.json")
        self.git("-C", str(component), "commit", "--quiet", "-m", "Library")
        library_full_sha = self.git("-C", str(component), "rev-parse", "HEAD")
        app_full_sha = self.git("rev-parse", "HEAD")
        self.assertNotEqual(library_full_sha, app_full_sha)
        # Preserve ordinary Git settings while ignoring a foreign repository selector.
        with patch.dict(os.environ, GIT_DIR=str(component / ".git"), GIT_CONFIG_COUNT="1",
                        GIT_CONFIG_KEY_0="core.abbrev", GIT_CONFIG_VALUE_0=str(len(app_full_sha))):
            verify(component, self.root, library_full_sha, "clean", app_full_sha, "dirty")

    def test_failed_status_preserves_verified_revision(self):
        self.git("init", "--quiet")
        spec = importlib.util.spec_from_file_location("generate_version", ROOT / FILES[-1])
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        results = (
            subprocess.CompletedProcess([], 0, "GIT_DIR\nGIT_INDEX_FILE\n", ""),
            subprocess.CompletedProcess([], 0, str(self.root) + "\n", ""),
            subprocess.CompletedProcess([], 0, "0ab1234\n", ""),
            subprocess.CompletedProcess([], 128, " M library.json\n", "status failed"),
        )
        output = self.root / "Identity.h"
        with patch.object(generator.subprocess, "run", side_effect=results) as git:
            generator._write_build_identity(self.root, self.root, output)
        self.assertEqual(git.call_args.args[0][-3:], ["status", "--porcelain", "--untracked-files=no"])
        header = output.read_text()
        for prefix in ("SEN059X", "SEN059X_APP"):
            self.assertIn(f'#define {prefix}_GIT_COMMIT "0ab1234"', header)
            self.assertIn(f'#define {prefix}_GIT_STATUS "unknown"', header)


if __name__ == "__main__":
    unittest.main()
