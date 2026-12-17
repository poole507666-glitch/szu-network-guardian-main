from __future__ import annotations

import argparse
import sys

from szu_guardian.models import VALID_ZONES
from szu_guardian.storage import ConfigStore


def enable_windows_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SZU 校园网自动重连工具（默认打开图形界面）")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--gui", action="store_true", help="打开图形界面")
    modes.add_argument("--cli", action="store_true", help="在终端持续监控，Ctrl+C 停止")
    modes.add_argument("--autostart", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--once", action="store_true", help="终端检测一次，必要时重连并复查")
    cli = parser.add_argument_group("终端选项（配合 --cli 或 --once）")
    cli.add_argument("--username", help="校园网账号，可交互输入")
    cli.add_argument("--zone", choices=sorted(VALID_ZONES), help="office 教学办公区，dormitory 宿舍区，auto 自动尝试")
    cli.add_argument("--interval", type=int, metavar="MIN", help="检测间隔，1～1440 分钟")
    cli.add_argument("--direct", action=argparse.BooleanOptionalAction, help="启用或关闭网卡地址绑定")
    cli.add_argument("--password-stdin", action="store_true", help="从标准输入读取一行密码")
    cli.add_argument("--save", action="store_true", help="保存设置，尝试用系统凭据库保存密码")
    args = parser.parse_args(argv)
    if args.once and (args.gui or args.autostart):
        parser.error("--once 仅适用于终端模式")
    if not (args.cli or args.once) and (
        args.save or args.password_stdin or args.username is not None or args.zone
        or args.interval is not None or args.direct is not None
    ):
        parser.error("终端选项需要指定 --cli 或 --once")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    store = ConfigStore()
    if args.cli or args.once:
        from szu_guardian.cli import run_cli

        return run_cli(args, store)

    enable_windows_dpi_awareness()
    try:
        import tkinter as tk
    except ImportError:
        print("当前 Python 缺少 Tk，请安装 Tk 或加上 --cli 使用终端模式。", file=sys.stderr)
        return 2
    from szu_guardian.ui import GuardianApp

    try:
        app = GuardianApp(store, launched_by_autostart=args.autostart)
    except tk.TclError as exc:
        print(f"无法打开图形界面（{exc}），可加上 --cli 使用终端模式。", file=sys.stderr)
        return 2
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
