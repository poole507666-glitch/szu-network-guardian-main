import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

import run


class LauncherTests(unittest.TestCase):
    def test_help_from_another_directory_needs_no_environment(self):
        with tempfile.TemporaryDirectory(prefix="guardian ") as temp:
            result = subprocess.run(
                [sys.executable, "-S", run.ROOT / "run.py", "--help"],
                cwd=temp, capture_output=True, timeout=15,
                env=dict(os.environ, HOME=temp, USERPROFILE=temp, PYTHONIOENCODING="utf-8"),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"--cli", result.stdout)
            self.assertFalse((Path(temp) / ".szu-network-guardian").exists())

    def test_environment_follows_user_and_requirements_not_project_location(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "用户 A"
            folder = Path(temp) / "项目 A"
            folder.mkdir()
            manifest = folder / "requirements-cli.txt"
            manifest.write_bytes(run.CLI_REQUIREMENTS.read_bytes())
            with patch.object(Path, "home", return_value=home):
                initial = run.environment_directory()
                self.assertTrue(initial.is_relative_to(home))
                with patch.object(run, "CLI_REQUIREMENTS", manifest):
                    self.assertEqual(run.environment_directory(), initial)
                    manifest.write_bytes(b"requests>=3\n")
                    self.assertNotEqual(run.environment_directory(), initial)

    def test_upgrade_once_then_reuse_offline(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(Path, "home", return_value=Path(temp)),
            patch("run.subprocess.run") as install,
            redirect_stderr(io.StringIO()),
        ):
            directory = run.environment_directory()
            directory.mkdir(parents=True)
            python = run.prepare_environment(cli=True)
            self.assertEqual(install.call_count, 2)
            self.assertEqual(install.call_args.args[0][-1], run.CLI_REQUIREMENTS)
            self.assertEqual(install.call_args.kwargs["stdin"], subprocess.DEVNULL)
            python.parent.mkdir()
            python.touch()
            run.prepare_environment(cli=True)
            self.assertEqual(install.call_count, 2)
            run.prepare_environment(cli=False)
            self.assertEqual(install.call_args.args[0][-1], run.FULL_REQUIREMENTS)
            run.prepare_environment(cli=True)
            run.prepare_environment(cli=False)
            self.assertEqual(install.call_count, 3)

