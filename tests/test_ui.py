"""Run the desktop check with SZU_TEST_GUI=1 and a real or virtual display."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from szu_guardian.storage import ConfigStore


@unittest.skipUnless(os.environ.get("SZU_TEST_GUI") == "1", "needs a Tk display")
class DesktopTests(unittest.TestCase):
    def test_window_without_tray_and_without_password_store(self):
        from szu_guardian.ui import GuardianApp, MonitorEvent

        with (
            tempfile.TemporaryDirectory() as directory,
            patch("szu_guardian.ui.is_autostart_enabled", return_value=False),
            patch("szu_guardian.ui.set_autostart") as set_startup,
            patch("szu_guardian.storage._keyring_backend", return_value=None),
            patch("szu_guardian.ui.MonitorController") as monitor,
            patch.dict(sys.modules, {"szu_guardian.tray": None}),
        ):
            monitor.return_value.running = False
            store = ConfigStore(Path(directory) / "config.json")
            app = GuardianApp(store)
            try:
                app.root.update()
                self.assertIsNone(app.tray)
                self.assertTrue(app.start_button.winfo_ismapped())
                app.username_var.set("student")
                app.password_var.set("test-password")
                app.start_button.invoke()
                monitor.return_value.start.assert_called_once()
                set_startup.assert_not_called()
                app.autostart_var.set(True)
                with patch("szu_guardian.ui.is_autostart_enabled", return_value=True):
                    self.assertTrue(app._save_settings())
                set_startup.assert_called_once_with(True)
                self.assertNotIn("test-password", store.path.read_text(encoding="utf-8"))
                app._apply_event(MonitorEvent("offline", "模拟掉线"))
                app._apply_event(MonitorEvent("waiting", "等待下次检测"))
                self.assertEqual(app.status_label.cget("text"), "网络异常")
                app._on_close()
                self.assertTrue(app.is_exiting)
            finally:
                if not app.is_exiting:
                    app._exit_application()
