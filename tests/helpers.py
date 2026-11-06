from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from hgms_lib.adb import AdbClient, CommandResult

DEFAULT_PROPS = {
    "ro.product.model": "ADY-AL10",
    "ro.build.version.release": "12",
    "ro.build.version.sdk": "31",
    "ro.product.cpu.abi": "arm64-v8a",
    "ro.build.version.emui": "HarmonyOS_4.2.0",
    "ro.build.version.harmony": "4.2.0.245",
    "hw_sc.build.platform.version": "4.2.0.245",
    "ro.build.display.id": "ADY-AL10 4.2.0.245",
}

DEFAULT_VERSIONS = {
    "com.google.android.gsf.login": ("7.1.2", "25"),
    "com.google.android.gsf": ("12-7567768", "31"),
    "com.google.android.gms": ("23.36.14 (100400-567131450)", "233614028"),
    "com.android.vending": ("50.4.17-31 [0] [PR] 877544065", "85041730"),
}


class FakeAdbRunner:
    """仅按白名单 ADB 参数生成响应，缺省失败，绝不启动子进程。"""

    def __init__(
        self,
        *,
        props=None,
        versions=None,
        microg=(),
        gsf_dump=None,
        netstat="tcp 0 0 10.0.0.2:49152 142.250.1.1:5228 ESTABLISHED",
        netstat_returncode=0,
        devices="List of devices attached\nFAKE-SERIAL\tdevice\n",
    ) -> None:
        self.props = dict(DEFAULT_PROPS if props is None else props)
        self.versions = dict(DEFAULT_VERSIONS if versions is None else versions)
        self.microg = tuple(microg)
        self.gsf_dump = gsf_dump
        self.netstat = netstat
        self.netstat_returncode = netstat_returncode
        self.devices = devices
        self.calls: list[list[str]] = []
        self.extra_responses = {}

    def __call__(self, args: list[str], timeout: int) -> CommandResult:
        self.calls.append(list(args))
        key = tuple(args)
        if key in self.extra_responses:
            value = self.extra_responses[key]
            return CommandResult(tuple(args), *value)
        if args == ["devices"]:
            return CommandResult(tuple(args), 0, self.devices, "")
        if args[:2] == ["shell", "getprop"] and len(args) == 3:
            return CommandResult(tuple(args), 0, self.props.get(args[2], "") or "", "")
        if args == ["shell", "pm", "list", "packages"]:
            names = [*self.versions, *self.microg]
            return CommandResult(tuple(args), 0, "".join(f"package:{name}\n" for name in names), "")
        if args[:3] == ["shell", "dumpsys", "package"] and len(args) == 4:
            package = args[3]
            if package == "com.google.android.gsf" and self.gsf_dump is not None:
                dump = self.gsf_dump
            elif package in self.versions:
                version_name, version_code = self.versions[package]
                dump = f"  versionCode={version_code} minSdk=23\n  versionName={version_name}\n  User 0: installed=true enabled=0\n"
            elif package in self.microg:
                dump = "  versionCode=1\n  versionName=fake\n  User 0: installed=true enabled=0\n"
            else:
                return CommandResult(tuple(args), 1, "", "unknown package")
            return CommandResult(tuple(args), 0, dump, "")
        if args[:3] == ["shell", "pm", "path"] and len(args) == 4:
            package = args[3]
            if package in self.versions or package in self.microg:
                return CommandResult(tuple(args), 0, f"package:/data/app/{package}/base.apk\n", "")
            return CommandResult(tuple(args), 0, "", "")
        if args and args[0] == "pull":
            Path(args[2]).write_bytes(b"fake backed up apk")
            return CommandResult(tuple(args), 0, "1 file pulled\n", "")
        if args == ["shell", "netstat", "-an"]:
            return CommandResult(tuple(args), self.netstat_returncode, self.netstat, "")
        return CommandResult(tuple(args), 1, "", "unexpected fake adb command")


def make_adb(**kwargs) -> tuple[AdbClient, FakeAdbRunner]:
    runner = FakeAdbRunner(**kwargs)
    return AdbClient(runner=runner), runner
