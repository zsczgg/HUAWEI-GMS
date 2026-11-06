"""显式 APK 备份与带安全门的恢复，不包含卸载或数据清除。"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from .adb import AdbClient
from .device import related_packages, require_compatible_device
from .errors import HGMSError
from .packages import RELATED_PACKAGES
from .util import sha256_file, write_json_atomic

MANIFEST_NAME = "manifest.json"
BACKUP_SCHEMA = "huawei-gms.backup.v1"


def create_backup(adb: AdbClient, output_dir: str | Path) -> dict[str, Any]:
    """仅在有明确 backup 命令时拉取 APK；不卸载任何包。"""
    device = require_compatible_device(adb)
    target = Path(output_dir).expanduser().resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise HGMSError("BACKUP_DIRECTORY_NOT_EMPTY", "备份目录必须不存在或为空，以免覆盖已有备份。")
    target.mkdir(parents=True, exist_ok=True)
    packages = related_packages(adb)
    manifest_packages: dict[str, Any] = {}
    for package, details in packages.items():
        device_paths = adb.package_paths(package)
        if not device_paths:
            raise HGMSError("BACKUP_PATH_MISSING", f"无法取得 {package} 的 APK 路径，备份未完成。")
        package_dir = target / "apks" / package
        package_dir.mkdir(parents=True, exist_ok=True)
        apk_records = []
        used_names: set[str] = set()
        for index, device_path in enumerate(device_paths):
            original_name = PurePosixPath(device_path).name
            safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", original_name) or f"part-{index}.apk"
            if not safe_name.lower().endswith(".apk"):
                safe_name += ".apk"
            if safe_name in used_names:
                safe_name = f"{index}-{safe_name}"
            used_names.add(safe_name)
            local_path = package_dir / safe_name
            adb.pull(device_path, local_path)
            apk_records.append(
                {
                    "file": local_path.relative_to(target).as_posix(),
                    "device_path": device_path,
                    "sha256": sha256_file(local_path),
                    "size": local_path.stat().st_size,
                }
            )
        manifest_packages[package] = {**details, "apks": apk_records}
    manifest = {
        "schema": BACKUP_SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "device": device,
        "packages": manifest_packages,
        "device_writes_performed": False,
        "note": "仅备份 APK 与只读设备清单；不含账号数据，不卸载、不清空数据。",
    }
    manifest_path = target / MANIFEST_NAME
    write_json_atomic(manifest_path, manifest)
    return {
        "status": "completed",
        "manifest": str(manifest_path),
        "package_count": len(manifest_packages),
        "packages": list(manifest_packages),
        "uninstalled": False,
        "device_writes_performed": False,
    }


def load_backup_manifest(path: str | Path) -> tuple[Path, dict[str, Any]]:
    manifest_path = Path(path).expanduser().resolve()
    try:
        with manifest_path.open("r", encoding="utf-8") as stream:
            manifest = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise HGMSError("INVALID_BACKUP_MANIFEST", "无法读取备份 manifest。") from exc
    if manifest.get("schema") != BACKUP_SCHEMA or not isinstance(manifest.get("packages"), dict):
        raise HGMSError("INVALID_BACKUP_MANIFEST", "备份 manifest 的 schema 或 packages 无效。")
    root = manifest_path.parent
    for package, details in manifest["packages"].items():
        if package not in RELATED_PACKAGES or not isinstance(details, dict):
            raise HGMSError("INVALID_BACKUP_MANIFEST", "备份 manifest 包含不允许恢复的包。")
        apks = details.get("apks")
        if not isinstance(apks, list) or not apks:
            raise HGMSError("INVALID_BACKUP_MANIFEST", f"{package} 没有可恢复的 APK 记录。")
        for apk in apks:
            if not isinstance(apk, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(apk.get("sha256", ""))):
                raise HGMSError("INVALID_BACKUP_MANIFEST", f"{package} 的 APK 哈希记录无效。")
            relative = PurePosixPath(str(apk.get("file", "")))
            if relative.is_absolute() or ".." in relative.parts:
                raise HGMSError("INVALID_BACKUP_MANIFEST", "备份 manifest 含不安全的本地路径。")
            local_path = (root / Path(*relative.parts)).resolve()
            if not local_path.is_relative_to(root) or not local_path.is_file():
                raise HGMSError("BACKUP_FILE_MISSING", f"备份 APK 不存在：{relative}")
    return manifest_path, manifest


def _manifest_files(manifest_path: Path, manifest: dict, package: str) -> list[Path]:
    return [manifest_path.parent / Path(*PurePosixPath(item["file"]).parts) for item in manifest["packages"][package]["apks"]]


def rollback_plan(manifest_path: str | Path | None = None) -> dict[str, Any]:
    if manifest_path is None:
        return {
            "apply": False,
            "executed": False,
            "steps": [
                "选择由 backup 命令生成的 manifest。",
                "校验每个备份 APK 的 SHA-256，并确认设备型号一致。",
                "以 adb install -r/install-multiple -r 恢复备份 APK；失败即停止。",
                "若备份包含 GSF，可执行 pm enable --user 0 com.google.android.gsf。",
            ],
            "guarantees": ["默认不连接设备", "不卸载", "不清空数据", "真正恢复需要 --apply --confirm --manifest"],
        }
    path, manifest = load_backup_manifest(manifest_path)
    steps = []
    for package in manifest["packages"]:
        files = _manifest_files(path, manifest, package)
        arguments = ["adb", "install", "-r"] if len(files) == 1 else ["adb", "install-multiple", "-r"]
        steps.append({"action": "restore_apks", "package": package, "arguments": [*arguments, *map(str, files)]})
        if package == "com.google.android.gsf":
            steps.append(
                {
                    "action": "enable_package",
                    "package": package,
                    "arguments": ["adb", "shell", "pm", "enable", "--user", "0", package],
                }
            )
    return {
        "apply": False,
        "executed": False,
        "manifest": str(path),
        "steps": steps,
        "guarantees": ["不卸载", "不清空数据", "恢复前重新校验 SHA-256"],
    }


def rollback(
    *,
    apply: bool = False,
    confirm: bool = False,
    manifest_path: str | Path | None = None,
    adb: AdbClient | None = None,
) -> dict[str, Any]:
    if not apply:
        if confirm:
            raise HGMSError("ROLLBACK_CONFIRMATION_MISMATCH", "--confirm 只能与 --apply 一起使用。")
        return rollback_plan(manifest_path)
    if not confirm or manifest_path is None:
        raise HGMSError(
            "ROLLBACK_CONFIRMATION_REQUIRED",
            "真正恢复必须同时指定 --apply、--confirm 和 --manifest。",
        )
    if adb is None:
        raise HGMSError("ADB_REQUIRED", "执行恢复需要 ADB 客户端。")
    path, manifest = load_backup_manifest(manifest_path)
    device = require_compatible_device(adb)
    backup_model = (manifest.get("device") or {}).get("model")
    if backup_model and backup_model != device.get("model"):
        raise HGMSError("BACKUP_DEVICE_MISMATCH", "备份与当前设备型号不同，已拒绝恢复。")

    for package in manifest["packages"]:
        files = _manifest_files(path, manifest, package)
        expected_hashes = [item["sha256"] for item in manifest["packages"][package]["apks"]]
        for file, expected in zip(files, expected_hashes):
            actual = sha256_file(file)
            if actual != expected:
                raise HGMSError(
                    "BACKUP_HASH_MISMATCH",
                    f"备份 APK 的 SHA-256 已变化，已停止恢复：{file.name}",
                    details={"expected": expected, "actual": actual},
                )
        arguments = ["install", "-r"] if len(files) == 1 else ["install-multiple", "-r"]
        adb.run([*arguments, *map(str, files)], timeout=300)
        if package == "com.google.android.gsf":
            adb.shell(["pm", "enable", "--user", "0", package])
    return {
        "status": "completed",
        "apply": True,
        "executed": True,
        "manifest": str(path),
        "restored_packages": list(manifest["packages"]),
        "uninstalled": False,
        "data_cleared": False,
    }
