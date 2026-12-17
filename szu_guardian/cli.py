from __future__ import annotations

import argparse
import datetime as dt
import getpass
import sys
import time
import warnings

from .local_log import LocalLog
from .models import AppConfig
from .monitor import MonitorController, MonitorEvent
from .storage import ConfigStore


def read_config(args: argparse.Namespace, store: ConfigStore) -> AppConfig:
    config = store.load(include_password=not args.password_stdin)
    if args.username is not None:
        if config.username != args.username.strip():
            config.password = ""
        config.username = args.username.strip()
    if args.zone is not None:
        config.zone = args.zone
    if args.interval is not None:
        config.interval_minutes = args.interval
    if args.direct is not None:
        config.direct_mode = args.direct

    interactive = sys.stdin.isatty()
    if not config.username:
        if not interactive:
            raise ValueError("请用 --username 指定校园网账号")
        config.username = input("校园网账号：").strip()
    if args.password_stdin and not interactive:
        config.password = sys.stdin.readline().rstrip("\r\n")
    elif args.password_stdin or not config.password:
        if not interactive:
            raise ValueError("缺少密码，请在交互终端输入或使用 --password-stdin")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                config.password = getpass.getpass("校园网密码（输入不显示）：")
            except getpass.GetPassWarning as exc:
                raise ValueError("此终端无法隐藏密码，请使用 --password-stdin") from exc
    config.validate()
    return config


def run_cli(args: argparse.Namespace, store: ConfigStore) -> int:
    try:
        config = read_config(args, store)
        if args.save and not store.save(config):
            print("系统凭据库不可用，其他设置已保存，下次仍需提供密码。", file=sys.stderr)
    except (OSError, ValueError, EOFError) as exc:
        print(f"配置错误：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    try:
        log = LocalLog(store.path.parent / "logs")
    except OSError:
        print("无法创建日志目录，继续在终端显示。", file=sys.stderr)
        log = None

    def report(event: MonitorEvent) -> None:
        nonlocal log
        delay = f"（{event.latency_ms} ms）" if event.latency_ms is not None else ""
        print(f"{dt.datetime.now():%H:%M:%S}  {event.message}{delay}", flush=True)
        if log is None:
            return
        try:
            log.write(event.message, event.level)
        except OSError:
            print("无法写入本地日志，继续在终端显示。", file=sys.stderr)
            log = None

    monitor = MonitorController(report)
    try:
        if args.once:
            return 0 if monitor.check_once(config) else 1
        print(f"开始守护，每 {config.interval_minutes} 分钟检测一次，按 Ctrl+C 停止。", flush=True)
        monitor.start(config)
        while monitor.running:
            time.sleep(0.25)
        return 1
    except KeyboardInterrupt:
        if monitor.running:
            monitor.stop()
        return 130
