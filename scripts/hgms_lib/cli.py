"""python scripts/hgms.py 的参数解析与 JSON 输出。"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .adb import AdbClient
from .device import doctor, verify_device
from .errors import HGMSError
from .fetch import fetch_packages, resources_report
from .packages import GOOGLE_PACKAGES, INCOMING_DIR
from .recovery import create_backup, rollback
from .util import redact_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hgms",
        description="华为 HarmonyOS 4.x 非官方 GMS 安全辅助工具（默认只读/仅规划）。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON（也可放在子命令后）")
    parser.add_argument("--adb-path", help="adb 可执行文件路径；默认从 PATH 查找")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("doctor", "只读检测 ADB、设备兼容性、Google 组件和 microG"),
        ("verify", "只读验证组件版本、GSF disabled-user、Play 商店与 FCM 5228"),
    ):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    resources = subparsers.add_parser("resources", help="列出锁定资源与手动导入文件，不联网")
    resources.add_argument("--incoming", default=str(INCOMING_DIR), help="手动导入目录")
    resources.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    fetch = subparsers.add_parser("fetch", help="从 APKMirror 下载并校验，或校验 incoming 文件；不安装")
    fetch.add_argument("packages", nargs="*", choices=GOOGLE_PACKAGES, metavar="PACKAGE", help="组件包名；默认四个")
    fetch.add_argument("--offline", action="store_true", help="只校验手动导入文件，不访问网络")
    fetch.add_argument("--incoming", default=str(INCOMING_DIR), help="手动导入目录")
    fetch.add_argument("--output-dir", help="已校验资源输出目录，默认 resources/downloaded")
    fetch.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    backup = subparsers.add_parser("backup", help="显式备份相关 APK 与只读清单，不卸载")
    backup.add_argument("--output", required=True, help="用户选择的新目录或空目录")
    backup.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    rollback_parser = subparsers.add_parser("rollback", help="默认只显示回退计划；恢复需双确认")
    rollback_parser.add_argument("--manifest", help="backup 生成的 manifest.json")
    rollback_parser.add_argument("--apply", action="store_true", help="实际恢复（仍需要 --confirm 和 --manifest）")
    rollback_parser.add_argument("--confirm", action="store_true", help="确认已理解恢复会覆盖安装备份 APK")
    rollback_parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    ui = subparsers.add_parser("ui", help="启动仅监听本机的可视化控制台")
    ui.add_argument("--host", default="127.0.0.1", help="监听地址，仅允许本机")
    ui.add_argument("--port", type=int, default=8766, help="端口，0 表示自动选择")
    ui.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    return parser


def _dispatch(args: argparse.Namespace) -> tuple[dict, int]:
    if args.command == "resources":
        return resources_report(incoming=args.incoming), 0
    if args.command == "fetch":
        options = {"output_dir": args.output_dir} if args.output_dir else {}
        return fetch_packages(args.packages, offline=args.offline, incoming=args.incoming, **options), 0
    if args.command == "rollback" and not args.apply:
        return rollback(apply=False, confirm=args.confirm, manifest_path=args.manifest), 0
    if args.command == "ui":
        from .web import serve
        serve(host=args.host, port=args.port, open_browser=not args.no_browser)
        return {"status": "stopped", "service_started": True, "device_writes": False}, 0

    adb = AdbClient(adb_path=args.adb_path)
    if args.command == "doctor":
        report = doctor(adb)
        return report, 0 if report["device"]["compatible"] else 3
    if args.command == "backup":
        return create_backup(adb, args.output), 0
    if args.command == "verify":
        report = verify_device(adb)
        return report, 1 if report["status"] == "failed" else 0
    if args.command == "rollback":
        return rollback(apply=True, confirm=args.confirm, manifest_path=args.manifest, adb=adb), 0
    raise HGMSError("UNKNOWN_COMMAND", "未知子命令。")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        data, exit_code = _dispatch(args)
        payload = {"ok": True, "command": args.command, "data": redact_data(data)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return exit_code
    except HGMSError as exc:
        payload = {"ok": False, "command": args.command, "error": redact_data(exc.to_dict())}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"错误 [{exc.code}]：{exc.message}", file=sys.stderr)
            if exc.details:
                print(json.dumps(redact_data(exc.details), ensure_ascii=False, indent=2), file=sys.stderr)
        return exc.exit_code
    except OSError:
        payload = {
            "ok": False,
            "command": args.command,
            "error": {"code": "HOST_IO_ERROR", "message": "本地文件或目录操作失败，请检查路径、权限和可用空间。", "details": {}},
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"错误 [{payload['error']['code']}]：{payload['error']['message']}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        if args.json:
            print(json.dumps({"ok": False, "error": {"code": "INTERRUPTED", "message": "用户中断，已停止。"}}, ensure_ascii=False))
        else:
            print("已中断，未继续执行。", file=sys.stderr)
        return 130
