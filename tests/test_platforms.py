import os
import plistlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from szu_guardian import startup
from szu_guardian.models import AppConfig
from szu_guardian.storage import ConfigStore, default_config_path


class PlatformTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.store = ConfigStore(self.base / "config.json")
        self.config = AppConfig(username="student", password="test-password", zone="dormitory")

    @patch("sys.platform", "darwin")
    @patch("szu_guardian.storage._keyring_backend")
    def test_vault_and_config_are_separate(self, backend):
        vault = backend.return_value
        vault.get_password.return_value = self.config.password
        self.assertTrue(self.store.save(self.config))
        self.assertNotIn(self.config.password, self.store.path.read_text(encoding="utf-8"))
        self.assertEqual(self.store.load(include_password=False).password, "")
        vault.get_password.assert_not_called()
        self.assertEqual(self.store.load(), self.config)
        self.assertEqual(vault.get_password.call_args.args, vault.set_password.call_args.args[:2])
        vault.get_password.side_effect = RuntimeError("locked")
        cfg = self.store.load()
        self.assertEqual((cfg.password, cfg.zone), ("", "dormitory"))

    @patch("sys.platform", "linux")
    @patch("szu_guardian.storage._keyring_backend")
    def test_unavailable_vault_preserves_only_settings(self, backend):
        backend.return_value.set_password.side_effect = RuntimeError("no D-Bus")
        self.assertFalse(self.store.save(self.config))
        self.assertNotIn(self.config.password, self.store.path.read_text(encoding="utf-8"))
        cfg = self.store.load()
        self.assertEqual((cfg.username, cfg.password, cfg.zone), ("student", "", "dormitory"))
        if os.name == "posix":
            self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)

    @patch("sys.platform", "linux")
    def test_linux_paths_and_login_toggle(self):
        with (
            patch.dict(os.environ, XDG_CONFIG_HOME=str(self.base), SZU_GUARDIAN_DATA_DIR=""),
            patch.object(startup, "_program_arguments", return_value=["/path x/100%/python", "--autostart"]),
        ):
            self.assertEqual(default_config_path(), self.base / "szu-network-guardian/config.json")
            startup.set_autostart(True)
            self.assertTrue(startup.is_autostart_enabled())
            entry = startup._linux_autostart_path().read_text(encoding="utf-8")
            self.assertIn('Exec="/path x/100%%/python" "--autostart"', entry)
            startup.set_autostart(False)
            self.assertFalse(startup.is_autostart_enabled())

    @patch("sys.platform", "darwin")
    def test_mac_login_agent_written_without_launching_duplicate(self):
        with (
            patch.object(Path, "home", return_value=self.base),
            patch.dict(os.environ, SZU_GUARDIAN_DATA_DIR=""),
            patch.object(startup.subprocess, "run") as run,
        ):
            self.assertEqual(default_config_path().parent.parent, self.base / "Library/Application Support")
            startup.set_autostart(True)
            agent = plistlib.loads(startup._mac_launch_agent_path().read_bytes())
            self.assertTrue(agent["RunAtLoad"])
            self.assertEqual(agent["ProgramArguments"][-1], "--autostart")
            startup.set_autostart(False)
            self.assertFalse(startup.is_autostart_enabled())
            run.assert_not_called()
