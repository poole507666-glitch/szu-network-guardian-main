import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from main import main, parse_args
from szu_guardian.cli import read_config
from szu_guardian.models import AppConfig
from szu_guardian.network import ConnectionResult
from szu_guardian.storage import ConfigStore


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        env = patch.dict(os.environ, SZU_GUARDIAN_DATA_DIR=directory.name)
        env.start()
        self.addCleanup(env.stop)

    def test_cli_works_when_no_desktop_packages_are_available(self):
        result = subprocess.run(
            [sys.executable, "-c", """
import sys
sys.modules.update(dict.fromkeys(('tkinter', 'pystray', 'PIL', 'keyring')))
from main import main
raise SystemExit(main(['--cli']))
"""],
            cwd=Path(__file__).resolve().parents[1],
            input="", capture_output=True, text=True, encoding="utf-8",
            env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=15,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--username", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_explicit_account_does_not_inherit_a_saved_password(self):
        store = Mock()
        store.load.return_value = AppConfig(username="old", password="old-password")
        with patch("sys.stdin", io.StringIO("")), self.assertRaisesRegex(ValueError, "密码"):
            read_config(parse_args(["--cli", "--username", "new"]), store)

    def test_gui_without_tk_suggests_cli(self):
        with patch.dict(sys.modules, {"tkinter": None}), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(["--gui"]), 2)
        self.assertIn("--cli", err.getvalue())

    @patch("szu_guardian.cli.LocalLog", side_effect=PermissionError)
    @patch("szu_guardian.network.NetworkClient.ensure_connected")
    def test_unwritable_log_does_not_prevent_terminal_check(self, ensure, _log):
        ensure.return_value = ConnectionResult(False, "offline")
        with (
            patch("sys.stdin", io.StringIO("secret\n")),
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            code = main(["--cli", "--once", "--username", "student", "--password-stdin"])
        self.assertEqual(code, 1)
        self.assertIn("日志", err.getvalue())
        self.assertIn("offline", out.getvalue())

    @patch("szu_guardian.network.NetworkClient.ensure_connected")
    @patch("szu_guardian.cli.ConfigStore.save", return_value=False)
    def test_explicit_save_warns_when_only_settings_were_saved(self, save, ensure):
        ensure.return_value = ConnectionResult(True, "online")
        with (
            patch("sys.stdin", io.StringIO("secret\n")),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()) as err,
        ):
            code = main(["--once", "--username", "student", "--password-stdin", "--save"])
        self.assertEqual(code, 0)
        save.assert_called_once()
        self.assertIn("下次仍需提供密码", err.getvalue())

    @patch("szu_guardian.cli.getpass.getpass", return_value="hidden")
    def test_interactive_cli_stops_monitor_on_interrupt(self, prompt):
        with (
            patch("sys.stdin", Mock(isatty=lambda: True)),
            patch("builtins.input", return_value="student"),
            patch("szu_guardian.cli.MonitorController") as monitor,
            patch("szu_guardian.cli.time.sleep", side_effect=KeyboardInterrupt),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(main(["--cli", "--zone", "office", "--interval", "3"]), 130)
        prompt.assert_called_once()
        cfg = monitor.return_value.start.call_args.args[0]
        self.assertEqual((cfg.username, cfg.password, cfg.interval_minutes), ("student", "hidden", 3))
        monitor.return_value.stop.assert_called_once()

    @patch("szu_guardian.network.NetworkClient.ensure_connected")
    def test_once_uses_overrides_without_writing_config(self, ensure):
        ensure.return_value = ConnectionResult(True, "online", 23)
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO(" secret \n")), redirect_stdout(out):
            result = main([
                "--once", "--username", "student", "--zone", "dormitory",
                "--no-direct", "--password-stdin",
            ])
        self.assertEqual(result, 0)
        ensure.assert_called_once()
        cfg = ensure.call_args.args[0]
        self.assertEqual((cfg.password, cfg.zone, cfg.direct_mode), (" secret ", "dormitory", False))
        self.assertIn("23 ms", out.getvalue())
        self.assertFalse(ConfigStore().path.exists())

    @patch("szu_guardian.network.NetworkClient.ensure_connected")
    def test_failed_request_never_emits_url_or_password(self, ensure):
        ensure.side_effect = requests.ConnectionError("GET /?user_password=secret")
        out = io.StringIO()
        with patch("sys.stdin", io.StringIO("secret\n")), redirect_stdout(out):
            code = main(["--once", "--username", "student", "--password-stdin"])
        self.assertEqual(code, 1)
        log = next((self.base / "logs").glob("*.log")).read_text(encoding="utf-8")
        self.assertIn("ConnectionError", log)
        self.assertNotIn("secret", out.getvalue() + log)

    @patch("szu_guardian.network.NetworkClient.ensure_connected")
    def test_bad_interval_does_not_contact_portal(self, ensure):
        with patch("sys.stdin", io.StringIO("secret\n")), redirect_stderr(io.StringIO()):
            code = main(["--once", "--username", "student", "--password-stdin", "--interval", "0"])
        self.assertEqual(code, 2)
        ensure.assert_not_called()
