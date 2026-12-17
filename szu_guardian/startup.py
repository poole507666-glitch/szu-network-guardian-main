from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from pathlib import Path


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "SZUNetworkGuardian"
MAC_LAUNCH_AGENT_LABEL = "edu.szu.network-guardian"


def _program_arguments() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--autostart"]
    main_file = Path(__file__).resolve().parents[1] / "main.py"
    executable = Path(sys.executable)
    if sys.platform == "win32":
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            executable = pythonw
    return [str(executable), str(main_file), "--autostart"]


def _startup_command() -> str:
    return subprocess.list2cmdline(_program_arguments())


def _linux_autostart_path() -> Path:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config_home / "autostart" / "szu-network-guardian.desktop"


def _mac_launch_agent_path() -> Path:
    return (
        Path.home()
        / "Library"
        / "LaunchAgents"
        / f"{MAC_LAUNCH_AGENT_LABEL}.plist"
    )


def _desktop_quote(argument: str) -> str:
    if "\n" in argument or "\r" in argument:
        raise ValueError("登录启动路径不能包含换行符")
    escaped = (
        argument.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
    )
    # The desktop entry parser unescapes strings before parsing Exec.
    escaped = escaped.replace("\\", "\\\\").replace("%", "%%")
    return f'"{escaped}"'


def is_autostart_enabled() -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                RUN_KEY,
                0,
                winreg.KEY_READ,
            ) as key:
                value, _ = winreg.QueryValueEx(key, VALUE_NAME)
                return bool(value)
        except FileNotFoundError:
            return False
    if sys.platform == "darwin":
        return _mac_launch_agent_path().exists()
    if sys.platform.startswith("linux"):
        return _linux_autostart_path().exists()
    return False


def set_autostart(enabled: bool) -> None:
    if sys.platform == "win32":
        import winreg

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key,
                    VALUE_NAME,
                    0,
                    winreg.REG_SZ,
                    _startup_command(),
                )
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return

    if sys.platform == "darwin":
        path = _mac_launch_agent_path()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "Label": MAC_LAUNCH_AGENT_LABEL,
                "ProgramArguments": _program_arguments(),
                "RunAtLoad": True,
                "KeepAlive": False,
            }
            # The agent is picked up at next login. Loading it here would
            # start another instance every time settings are saved.
            path.write_bytes(plistlib.dumps(payload))
        else:
            path.unlink(missing_ok=True)
        return

    if sys.platform.startswith("linux"):
        path = _linux_autostart_path()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            command = " ".join(_desktop_quote(part) for part in _program_arguments())
            path.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=SZU Network Guardian\n"
                f"Exec={command}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n",
                encoding="utf-8",
            )
            path.chmod(0o700)
        else:
            path.unlink(missing_ok=True)
        return

    if enabled:
        raise OSError("当前系统暂不支持开机启动")
