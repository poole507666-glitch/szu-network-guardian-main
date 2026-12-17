"""Use the project's Conda environment, or a local venv without Conda."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CLI_REQUIREMENTS = ROOT / "requirements-cli.txt"
FULL_REQUIREMENTS = ROOT / "requirements.txt"
FULL_ENV = "szu-guardian"
CLI_ENV = "szu-guardian-cli"


def conda_command(conda: str, *, cli: bool) -> list[str]:
    """Reuse a full installation for both interfaces when possible."""
    result = subprocess.run(
        [conda, "env", "list", "--json"],
        stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, check=True,
    )
    names = {Path(path).name for path in json.loads(result.stdout)["envs"]}
    name = CLI_ENV if cli and FULL_ENV not in names else FULL_ENV
    if name not in names:
        manifest = "environment-cli.yml" if name == CLI_ENV else "environment.yml"
        print(f"正在创建 Conda 环境 {name}…", file=sys.stderr)
        subprocess.run(
            [conda, "env", "create", "--file", manifest],
            cwd=ROOT, stdin=subprocess.DEVNULL, check=True,
        )
    # Conda normally captures stdin and output, which breaks getpass and pipes.
    return [conda, "run", "--no-capture-output", "--name", name, "python"]


def python_command(*, cli: bool) -> list[str]:
    prefix = Path(sys.prefix)
    if (prefix / "conda-meta").is_dir() and (
        prefix.name == FULL_ENV or (cli and prefix.name == CLI_ENV)
    ):
        return [sys.executable]
    conda = os.environ.get("CONDA_EXE") or shutil.which("conda")
    if conda:
        return conda_command(conda, cli=cli)
    return [str(prepare_environment(cli=cli))]


def environment_directory() -> Path:
    # Moving the source tree should not invalidate an existing local install.
    identity = (
        sys.implementation.cache_tag,
        sysconfig.get_platform(),
        platform.machine(),
        sys.base_prefix,
        sys.version.split()[0],
    )
    digest = hashlib.sha256(repr(identity).encode())
    for manifest in (CLI_REQUIREMENTS, FULL_REQUIREMENTS):
        digest.update(manifest.read_bytes().replace(b"\r\n", b"\n"))
    return Path.home() / ".szu-network-guardian" / "venvs" / digest.hexdigest()[:16]


def prepare_environment(*, cli: bool) -> Path:
    directory = environment_directory()
    python = directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    marker = directory / ".installed"
    installed = marker.read_text(encoding="ascii") if marker.is_file() else ""
    if python.is_file() and (installed == "full" or (cli and installed == "cli")):
        return python

    # Setup must leave stdin untouched for --password-stdin.
    if not python.is_file() or not installed:
        print("正在为当前用户创建 Python 环境…", file=sys.stderr)
        subprocess.run(
            [sys.executable, "-m", "venv", directory],
            stdin=subprocess.DEVNULL,
            check=True,
        )
    requirements = CLI_REQUIREMENTS if cli else FULL_REQUIREMENTS
    print("正在安装运行依赖…", file=sys.stderr)
    subprocess.run(
        [
            python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
            "--no-input", "-r", requirements,
        ],
        stdin=subprocess.DEVNULL,
        check=True,
    )
    marker.write_text("cli" if cli else "full", encoding="ascii")
    return python


def main() -> int:
    if sys.version_info < (3, 10):
        print("请使用 Python 3.10 或更高版本。", file=sys.stderr)
        return 2
    from main import parse_args

    # Help and argument errors need neither a virtual environment nor a network.
    args = parse_args()
    try:
        # On macOS and Linux the full manifest adds only the OS keyring.
        use_keyring = args.save and sys.platform in ("darwin", "linux")
        launcher = python_command(cli=(args.cli or args.once) and not use_keyring)
        command = [*launcher, str(ROOT / "main.py"), *sys.argv[1:]]
        if os.name == "nt":
            return subprocess.call(command)
        os.execv(command[0], command)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        print("环境准备失败，请检查上方提示。可按 README 的说明手动创建环境。", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"无法启动程序：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
