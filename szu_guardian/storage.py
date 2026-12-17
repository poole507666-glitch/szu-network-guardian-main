from __future__ import annotations

import base64
import ctypes
import json
import os
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

from .models import AppConfig, ZONE_AUTO


APP_DIRECTORY = "SZUNetworkGuardian"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _blob_from_bytes(data: bytes) -> tuple[DATA_BLOB, ctypes.Array]:
    buffer = ctypes.create_string_buffer(data, max(1, len(data)))
    blob = DATA_BLOB(
        len(data),
        ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    return blob, buffer


def protect_secret(secret: str) -> str:
    if not secret:
        return ""
    if sys.platform != "win32":
        raise OSError("DPAPI 仅适用于 Windows")

    raw = secret.encode("utf-8")
    input_blob, input_buffer = _blob_from_bytes(raw)
    output_blob = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    description = "SZU Network Guardian"

    ok = crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        description,
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    )
    _ = input_buffer
    if not ok:
        raise ctypes.WinError()
    try:
        protected = ctypes.string_at(output_blob.pbData, output_blob.cbData)
        return base64.b64encode(protected).decode("ascii")
    finally:
        kernel32.LocalFree(output_blob.pbData)


def unprotect_secret(encoded: str) -> str:
    if not encoded:
        return ""
    if sys.platform != "win32":
        return ""

    protected = base64.b64decode(encoded)
    input_blob, input_buffer = _blob_from_bytes(protected)
    output_blob = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(output_blob),
    )
    _ = input_buffer
    if not ok:
        raise ctypes.WinError()
    try:
        raw = ctypes.string_at(output_blob.pbData, output_blob.cbData)
        return raw.decode("utf-8")
    finally:
        kernel32.LocalFree(output_blob.pbData)


def _keyring_backend():
    # Only use OS vaults. A user-installed fallback may store secrets in plaintext.
    try:
        if sys.platform == "darwin":
            from keyring.backends.macOS import Keyring
        elif sys.platform.startswith("linux"):
            from keyring.backends.SecretService import Keyring
        else:
            return None
        return Keyring()
    except Exception:
        # Optional dependencies and desktop services can be absent on servers.
        return None


def _vault_account(path: Path, username: str) -> str:
    return f"{path.expanduser().resolve()}|{username}"


def _read_secret(path: Path, payload: dict) -> str:
    try:
        if sys.platform == "win32":
            return unprotect_secret(str(payload.get("password_dpapi", "")))
        if payload.get("password_keyring") is True:
            vault = _keyring_backend()
            if vault is not None:
                account = _vault_account(path, str(payload.get("username", "")))
                return vault.get_password(APP_DIRECTORY, account) or ""
    except Exception:
        # A locked vault must not discard the user's non-secret settings.
        pass
    return ""


def default_config_path() -> Path:
    override = os.environ.get("SZU_GUARDIAN_DATA_DIR")
    if override:
        return Path(override) / "config.json"
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / APP_DIRECTORY / "config.json"
        return Path.home() / "AppData" / "Local" / APP_DIRECTORY / "config.json"
    if sys.platform == "darwin":
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / APP_DIRECTORY
            / "config.json"
        )
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "szu-network-guardian" / "config.json"


class ConfigStore:
    def __init__(self, path: Path | None = None):
        self.path = path or default_config_path()

    def load(self, *, include_password: bool = True) -> AppConfig:
        if not self.path.exists():
            return AppConfig()
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                return AppConfig()
            password = _read_secret(self.path, payload) if include_password else ""
            schema_version = int(payload.get("schema_version", 1))
            zone = str(payload.get("zone", ZONE_AUTO))
            if schema_version < 2:
                zone = ZONE_AUTO
            return AppConfig(
                username=str(payload.get("username", "")),
                password=password,
                zone=zone,
                interval_minutes=int(payload.get("interval_minutes", 5)),
                autostart=bool(payload.get("autostart", False)),
                start_on_launch=bool(payload.get("start_on_launch", True)),
                direct_mode=bool(payload.get("direct_mode", True)),
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return AppConfig()

    def save(self, config: AppConfig) -> bool:
        """Save settings and report whether the password is available next time."""
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        payload = config.public_dict()
        payload["schema_version"] = 4
        saved = False
        if config.password and sys.platform == "win32":
            payload["password_dpapi"] = protect_secret(config.password)
            saved = True
        elif config.password:
            vault = _keyring_backend()
            if vault is not None:
                try:
                    vault.set_password(
                        APP_DIRECTORY, _vault_account(self.path, config.username), config.password
                    )
                    payload["password_keyring"] = True
                    saved = True
                except Exception:
                    # Secret Service may exist but have no unlocked collection.
                    pass

        stream = tempfile.NamedTemporaryFile(
            mode="w", dir=self.path.parent, encoding="utf-8", delete=False
        )
        temporary = Path(stream.name)
        try:
            with stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2)
            temporary.replace(self.path)
        finally:
            temporary.unlink(missing_ok=True)
        return saved
