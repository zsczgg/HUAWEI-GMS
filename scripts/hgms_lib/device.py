"""只读设备诊断、安装状态与 FCM 检查。"""

from __future__ import annotations

import re
from typing import Any

from .adb import AdbClient
from .errors import HGMSError
from .packages import GOOGLE_PACKAGES, MICROG_PACKAGES, PackageLock, load_lock

# 逐项读取白名单属性，不执行完整 getprop，避免接触序列号等无关信息。
DEVICE_PROPERTIES = (
    "ro.product.model",
    "ro.build.version.release",
    "ro.build.version.sdk",
    "ro.product.cpu.abi",
    "ro.build.version.emui",
    "ro.build.version.harmony",
    "hw_sc.build.platform.version",
    "ro.build.display.id",
)


def _int_value(value: str | None) -> int | None:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def _harmony_version(props: dict[str, str | None]) -> str | None:
    base = None
    for key in ("hw_sc.build.platform.version", "ro.build.version.harmony", "ro.build.version.emui"):
        value = props.get(key)
        if value:
            match = re.search(r"\d+(?:\.\d+)+", value)
            base = match.group(0) if match else value
            break
    # 部分 HarmonyOS 4.2 设备把补丁号只放在 display.id 中，例如
    # ADY-AL10 4.2.0.245(C00...)，需补全才能准确匹配实测范围。
    display = props.get("ro.build.display.id") or ""
    display_match = re.search(r"\d+(?:\.\d+){2,}", display)
    if base and display_match:
        display_version = display_match.group(0)
        if display_version == base or display_version.startswith(base + "."):
            return display_version
    return base


def is_harmony_next(props: dict[str, str | None]) -> bool:
    """NEXT 明确标识或 HarmonyOS 5+ 均不进入 Android APK 流程。"""
    relevant = (
        "ro.build.version.emui",
        "ro.build.version.harmony",
        "hw_sc.build.platform.version",
        "ro.build.display.id",
    )
    for key in relevant:
        value = (props.get(key) or "").lower()
        if re.search(r"\bnext\b", value):
            return True
        # display.id 可能含型号数字，EMUI 14 也不等于 HarmonyOS NEXT；
        # 只有明确的 HarmonyOS 版本字段才用主版本号辅助判断。
        numeric_version = key in {"ro.build.version.harmony", "hw_sc.build.platform.version"} or (
            key == "ro.build.version.emui" and "harmonyos" in value
        )
        match = re.search(r"\d+", value) if numeric_version else None
        if match and int(match.group(0)) >= 5:
            return True
    return False


def get_device_info(adb: AdbClient) -> dict[str, Any]:
    adb.require_device()
    props = {name: adb.getprop(name) for name in DEVICE_PROPERTIES}
    harmony = _harmony_version(props)
    sdk = _int_value(props.get("ro.build.version.sdk"))
    next_device = is_harmony_next(props)
    model = props.get("ro.product.model")
    tested = model == "ADY-AL10" and harmony == "4.2.0.245"
    warnings: list[str] = []
    if next_device:
        warnings.append("检测到 HarmonyOS NEXT 或非 Android APK 目标，已拒绝后续部署与恢复操作。")
    if sdk is None:
        warnings.append("无法确认设备 Android SDK，已按不兼容处理并禁止写操作。")
    elif sdk < 31:
        warnings.append("设备 Android SDK 低于 31，不满足锁定 GSF 与 Play 商店变体的最低要求。")
    if not tested and not next_device:
        warnings.append("该型号/系统不在已人工实测的 ADY-AL10 / HarmonyOS 4.2.0.245 范围内。")
    return {
        "model": model,
        "harmonyos": harmony,
        "android": props.get("ro.build.version.release"),
        "sdk": sdk,
        "abi": props.get("ro.product.cpu.abi"),
        "is_harmony_next": next_device,
        "compatible": not next_device and sdk is not None and sdk >= 31,
        "within_tested_scope": tested,
        "warnings": warnings,
    }


def require_compatible_device(adb: AdbClient) -> dict[str, Any]:
    info = get_device_info(adb)
    if info["is_harmony_next"]:
        raise HGMSError(
            "HARMONY_NEXT_UNSUPPORTED",
            "HarmonyOS NEXT 不支持本项目的 Android APK 流程，已拒绝操作。",
            details={"device": info},
        )
    if not info["compatible"]:
        raise HGMSError(
            "DEVICE_INCOMPATIBLE",
            "设备不满足当前锁定组件的最低 Android SDK 要求，已停止操作。",
            details={"device": info},
        )
    return info


def parse_package_dump(dump: str) -> dict[str, Any]:
    version_name = None
    version_code = None
    name_match = re.search(r"(?m)^\s*versionName=(.*?)\s*$", dump)
    code_match = re.search(r"(?m)^\s*versionCode=(\d+)(?:\s|$)", dump)
    if name_match:
        version_name = name_match.group(1)
    if code_match:
        version_code = code_match.group(1)

    disabled_user: bool | None = None
    disabled_match = re.search(
        r"(?im)disabled[-_ ]users?\s*[:=]\s*(?:user\s*0\s*[:=]\s*)?(true|false|1|0)\b",
        dump,
    )
    if disabled_match:
        disabled_user = disabled_match.group(1).lower() in {"true", "1"}
    else:
        user_zero = re.search(r"(?im)^\s*User\s+0\s*:(.*)$", dump)
        if user_zero:
            enabled = re.search(r"\benabled=(\d+)\b", user_zero.group(1))
            # 2=disabled、3=disabled_user、4=disabled_until_used。
            if enabled and enabled.group(1) in {"2", "3", "4"}:
                disabled_user = True
            elif enabled:
                disabled_user = False
    return {
        "version_name": version_name,
        "version_code": version_code,
        "disabled_user": disabled_user,
    }


def related_packages(adb: AdbClient) -> dict[str, dict[str, Any]]:
    installed = adb.list_packages()
    result: dict[str, dict[str, Any]] = {}
    for package in (*GOOGLE_PACKAGES, *MICROG_PACKAGES):
        if package not in installed:
            continue
        details = parse_package_dump(adb.package_dump(package))
        result[package] = {"package": package, "installed": True, **details}
    return result


def doctor(adb: AdbClient, lock: PackageLock | None = None) -> dict[str, Any]:
    lock = lock or load_lock()
    device = get_device_info(adb)
    packages = related_packages(adb)
    microg = [name for name in packages if name in MICROG_PACKAGES]
    return {
        "status": "error" if not device["compatible"] else "ok",
        "device": device,
        "packages": packages,
        "microg_detected": microg,
        "expected_packages": [spec.public_dict() for spec in lock.specs],
        "read_only": True,
        "privacy": "未读取账号、IMEI、序列号或 dumpsys account。",
    }


def parse_netstat_5228(output: str, returncode: int = 0) -> dict[str, Any]:
    if returncode != 0 or not output.strip():
        return {"status": "unknown", "established": None, "reason": "设备未返回可用的 netstat 结果。"}
    if re.search(r"(?i)(not found|permission denied|unknown option|usage:)", output):
        return {"status": "unknown", "established": None, "reason": "设备 netstat 不可用或参数不受支持。"}
    for line in output.splitlines():
        if "ESTABLISHED" not in line.upper():
            continue
        for token in line.split():
            if ":" in token and token.rsplit(":", 1)[1] == "5228":
                return {"status": "connected", "established": True, "port": 5228}
    return {"status": "disconnected", "established": False, "port": 5228}


def verify_device(adb: AdbClient, lock: PackageLock | None = None) -> dict[str, Any]:
    lock = lock or load_lock()
    device = require_compatible_device(adb)
    installed = related_packages(adb)
    components: dict[str, dict[str, Any]] = {}
    all_components_ok = True
    for spec in lock.specs:
        current = installed.get(spec.package)
        if current is None:
            components[spec.package] = {
                "installed": False,
                "expected_version": spec.version_name,
                "status": "missing",
            }
            all_components_ok = False
            continue
        version_ok = current.get("version_name") == spec.version_name
        code_ok = spec.version_code is None or current.get("version_code") == spec.version_code
        # Play 服务与商店按流程会自动更新；更高或不同版本只标记 updated，
        # 不把正常的商店更新误判为安装失败。
        status = "ok" if version_ok and code_ok else "updated"
        components[spec.package] = {
            **current,
            "expected_version": spec.version_name,
            "expected_version_code": spec.version_code,
            "status": status,
        }

    gsf = installed.get("com.google.android.gsf")
    if not gsf:
        gsf_check = {"status": "missing", "disabled_user": None}
        all_components_ok = False
    elif gsf.get("disabled_user") is True:
        # 原帖方法最终需要 disabled-user，以抑制未认证弹窗并保留 FCM。
        gsf_check = {"status": "disabled", "disabled_user": True, "expected": True}
    elif gsf.get("disabled_user") is None:
        gsf_check = {"status": "unknown", "disabled_user": None, "expected": None}
    else:
        gsf_check = {"status": "enabled", "disabled_user": False, "expected": False}

    play_store_present = "com.android.vending" in installed
    netstat = adb.shell(["netstat", "-an"], check=False)
    fcm = parse_netstat_5228(netstat.stdout, netstat.returncode)
    if not all_components_ok or gsf_check["status"] == "missing":
        status = "failed"
    elif fcm["status"] != "connected" or gsf_check["status"] in {"unknown", "enabled"}:
        status = "warning"
    else:
        status = "ok"
    return {
        "status": status,
        "read_only": True,
        "device": device,
        "components": components,
        "gsf": gsf_check,
        "play_store_present": play_store_present,
        "fcm_5228": fcm,
    }
