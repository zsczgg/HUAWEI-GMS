"""无 shell 拼接的 ADB 执行层；设备序列号不会进入结果或日志。"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .errors import HGMSError
from .util import redact_text, safe_log


@dataclass(frozen=True)
class CommandResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str = ""
    stderr: str = ""


Runner = Callable[[list[str], int], CommandResult]


def _system_runner(executable: str) -> Runner:
    def run(args: list[str], timeout: int) -> CommandResult:
        command = [executable, *args]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
                shell=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except FileNotFoundError as exc:
            raise HGMSError(
                "ADB_NOT_FOUND",
                "未找到 adb，请安装 Android Platform-Tools 并加入 PATH。",
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise HGMSError(
                "ADB_TIMEOUT",
                "ADB 命令执行超时，未继续操作设备。",
                details={"timeout_seconds": timeout},
            ) from exc
        return CommandResult(
            tuple(args), completed.returncode, completed.stdout, completed.stderr
        )

    return run


class AdbClient:
    """只暴露明确参数的命令，不允许调用方传入 shell 命令字符串。"""

    def __init__(
        self,
        runner: Runner | None = None,
        *,
        adb_path: str | None = None,
        logger: Callable[[str], None] | None = None,
    ) -> None:
        executable = adb_path or shutil.which("adb")
        if runner is None and not executable:
            raise HGMSError(
                "ADB_NOT_FOUND",
                "未找到 adb，请安装 Android Platform-Tools 并加入 PATH。",
            )
        self._runner = runner or _system_runner(executable or "adb")
        self._logger = logger
        self._device_checked = False

    def run(self, args: Iterable[str], *, timeout: int = 30, check: bool = True) -> CommandResult:
        arguments = [str(arg) for arg in args]
        if self._logger:
            self._logger(safe_log("adb " + " ".join(arguments)))
        result = self._runner(arguments, timeout)
        if check and result.returncode != 0:
            diagnostic = redact_text(result.stderr.strip() or result.stdout.strip())
            raise HGMSError(
                "ADB_COMMAND_FAILED",
                "ADB 命令执行失败，已停止后续操作。",
                details={"arguments": arguments, "diagnostic": diagnostic},
            )
        return result

    def require_device(self) -> None:
        """要求且仅要求一台已授权设备；不返回或保存其序列号。"""
        if self._device_checked:
            return
        result = self.run(["devices"])
        devices: list[str] = []
        for raw_line in result.stdout.splitlines():
            line = raw_line.strip()
            if not line or line.lower().startswith("list of devices"):
                continue
            fields = line.split()
            if len(fields) >= 2:
                devices.append(fields[1])
        if "unauthorized" in devices:
            raise HGMSError(
                "DEVICE_UNAUTHORIZED",
                "设备尚未授权 ADB，请在手机上确认授权后重试。",
            )
        ready = [state for state in devices if state == "device"]
        if not ready:
            raise HGMSError(
                "DEVICE_NOT_FOUND",
                "未检测到可用的已授权 ADB 设备，请检查 USB 连接与调试设置。",
            )
        if len(devices) != 1 or len(ready) != 1:
            raise HGMSError(
                "MULTIPLE_DEVICES",
                "检测到多台或未就绪的 ADB 设备；为避免误操作，请只保留一台目标手机。",
            )
        self._device_checked = True

    def shell(self, arguments: Iterable[str], *, timeout: int = 30, check: bool = True) -> CommandResult:
        self.require_device()
        return self.run(["shell", *arguments], timeout=timeout, check=check)

    def getprop(self, name: str) -> str | None:
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", name):
            raise ValueError("非法属性名")
        result = self.shell(["getprop", name])
        value = result.stdout.strip()
        return value or None

    def list_packages(self) -> set[str]:
        result = self.shell(["pm", "list", "packages"])
        packages: set[str] = set()
        for line in result.stdout.splitlines():
            match = re.match(r"^package:([A-Za-z0-9_.]+)\s*$", line.strip())
            if match:
                packages.add(match.group(1))
        return packages

    def package_paths(self, package: str) -> list[str]:
        _validate_package(package)
        result = self.shell(["pm", "path", package])
        paths = []
        for line in result.stdout.splitlines():
            if line.startswith("package:"):
                paths.append(line[len("package:") :].strip())
        return paths

    def package_dump(self, package: str) -> str:
        _validate_package(package)
        return self.shell(["dumpsys", "package", package]).stdout

    def pull(self, device_path: str, local_path: str | Path) -> None:
        if not device_path.startswith("/") or "\x00" in device_path:
            raise HGMSError("INVALID_DEVICE_PATH", "备份遇到无效的设备 APK 路径。")
        self.require_device()
        self.run(["pull", device_path, str(local_path)], timeout=120)


def _validate_package(package: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", package):
        raise HGMSError("INVALID_PACKAGE_NAME", "检测到无效的 Android 包名。")
