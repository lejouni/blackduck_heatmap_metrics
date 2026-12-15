import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = shutil.which("powershell.exe")


@unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell is required")
class ReleaseChangelogTests(unittest.TestCase):
    def run_release(self, directory, changelog, *args, fail_upload=False):
        root = Path(directory)
        (root / "blackduck_metrics").mkdir(exist_ok=True)
        (root / "pyproject.toml").write_text('[project]\nversion = "0.1.25"\n', encoding="utf-8")
        (root / "blackduck_metrics" / "__init__.py").write_text(
            '__version__ = "0.1.25"\n', encoding="utf-8"
        )
        if changelog is not None:
            (root / "CHANGELOG.md").write_bytes(changelog)
        (root / "python.cmd").write_text(
            '@echo off\r\n'
            'if /I "%1"=="-m" if /I "%2"=="twine" if "%FAKE_UPLOAD_FAIL%"=="1" exit /b 1\r\n'
            'exit /b 0\r\n',
            encoding="ascii",
        )
        env = os.environ.copy()
        env["PATH"] = str(root) + os.pathsep + env["PATH"]
        env["FAKE_UPLOAD_FAIL"] = "1" if fail_upload else "0"
        result = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-File", str(ROOT / "release.ps1"),
             "-NewVersion", "0.1.25", "-SkipBuild", "-NoInstallTest", "-SkipToolsUpgrade",
             *args],
            cwd=root, env=env, text=True, capture_output=True, timeout=30
        )
        changelog_path = root / "CHANGELOG.md"
        return result, changelog_path.read_bytes() if changelog_path.exists() else None

    def test_pypi_dates_only_target_heading_and_preserves_format(self):
        original = ("\ufeff# Changelog\r\n\r\n## [0.1.25] - Unreleased\r\n"
                    "Notes: café\r\n\r\n## [0.1.24] - Unreleased\r\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            result, actual = self.run_release(directory, original)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(actual, original.replace(b"0.1.25] - Unreleased",
                                                 f"0.1.25] - {date.today():%Y-%m-%d}".encode()))

    def test_dry_run_testpypi_no_upload_and_failed_upload_do_not_date(self):
        original = b"# Changelog\n\n## [0.1.25] - Unreleased\n"
        cases = [
            (["-DryRun"], False, 0),
            (["-Repository", "testpypi"], False, 0),
            (["-NoUpload"], False, 0),
            ([], True, 1),
        ]
        for args, fail_upload, expected_code in cases:
            with self.subTest(args=args, fail_upload=fail_upload):
                with tempfile.TemporaryDirectory() as directory:
                    result, actual = self.run_release(directory, original, *args, fail_upload=fail_upload)
                self.assertEqual(result.returncode, expected_code, result.stderr)
                self.assertEqual(actual, original)

    def test_missing_heading_warns_without_altering_other_versions(self):
        original = b"# Changelog\n\n## [0.1.24] - Unreleased\n"
        with tempfile.TemporaryDirectory() as directory:
            result, actual = self.run_release(directory, original)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(actual, original)
        self.assertIn("WARNING", result.stdout.upper())
        self.assertIn("0.1.25", result.stdout)

    def test_missing_file_or_duplicate_headings_warn_without_changes(self):
        cases = [
            None,
            b"## [0.1.25] - Unreleased\n\n## [0.1.25] - Unreleased\n",
        ]
        for original in cases:
            with self.subTest(changelog=original):
                with tempfile.TemporaryDirectory() as directory:
                    result, actual = self.run_release(directory, original)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(actual, original)
                self.assertIn("WARNING", result.stdout.upper())


if __name__ == "__main__":
    unittest.main()
