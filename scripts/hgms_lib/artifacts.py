"""Android SDK 工具定位、APK 身份/签名校验和 APKM 安全解包。"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable

from .errors import HGMSError
from .packages import PackageLock, PackageSpec, load_lock
from .util import sha256_file


@dataclass(frozen=True)
class ToolResult:
    returncode: int
    stdout: str
    stderr: str


ToolRunner = Callable[[list[str], int], ToolResult]


def _run_tool(command: list[str], timeout: int) -> ToolResult:
    try:
        result = subprocess.run(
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
    except OSError as exc:
        raise HGMSError("ANDROID_TOOL_FAILED", f"无法执行 Android 校验工具：{Path(command[0]).name}。") from exc
    except subprocess.TimeoutExpired as exc:
        raise HGMSError("ANDROID_TOOL_TIMEOUT", f"Android 校验工具 {Path(command[0]).name} 执行超时。") from exc
    return ToolResult(result.returncode, result.stdout, result.stderr)


def _sdk_roots() -> list[Path]:
    roots: list[Path] = []
    for variable in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        value = os.environ.get(variable)
        if value:
            roots.append(Path(value))
    if os.name == "nt":
        for variable in ("LOCALAPPDATA", "USERPROFILE"):
            value = os.environ.get(variable)
            if value:
                roots.append(Path(value) / "AppData" / "Local" / "Android" / "Sdk" if variable == "USERPROFILE" else Path(value) / "Android" / "Sdk")
        roots.append(Path("C:/Android/Sdk"))
    else:
        roots.extend((Path.home() / "Android" / "Sdk", Path.home() / "Library" / "Android" / "sdk"))
    unique: list[Path] = []
    for root in roots:
        if root not in unique:
            unique.append(root)
    return unique


def find_android_tool(name: str) -> str | None:
    if name not in {"apksigner", "aapt"}:
        raise ValueError("仅支持定位 apksigner/aapt")
    path_match = shutil.which(name)
    if path_match:
        return path_match
    names = (f"{name}.bat", f"{name}.exe", name) if os.name == "nt" else (name,)
    candidates: list[tuple[str, Path]] = []
    for root in _sdk_roots():
        build_tools = root / "build-tools"
        if not build_tools.is_dir():
            continue
        for version_dir in build_tools.iterdir():
            if not version_dir.is_dir():
                continue
            for filename in names:
                candidate = version_dir / filename
                if candidate.is_file():
                    candidates.append((version_dir.name, candidate))
    def version_key(item: tuple[str, Path]) -> tuple[int, ...]:
        return tuple(int(part) if part.isdigit() else 0 for part in re.split(r"[.-]", item[0]))

    for _, candidate in sorted(candidates, key=version_key, reverse=True):
        return str(candidate)
    return None


def parse_badging(output: str) -> dict[str, str | None]:
    match = re.search(
        r"^package:\s+name='([^']+)'\s+versionCode='([^']*)'\s+versionName='([^']*)'",
        output,
        re.MULTILINE,
    )
    sdk_match = re.search(r"^sdkVersion:'([^']+)'", output, re.MULTILINE)
    if not match:
        return {"package": None, "version_code": None, "version_name": None, "min_api": None}
    return {
        "package": match.group(1),
        "version_code": match.group(2),
        "version_name": match.group(3),
        "min_api": sdk_match.group(1) if sdk_match else None,
    }


def base_apk_name(names: Iterable[str]) -> str:
    bases = [name for name in names if PurePosixPath(name).name in {"base.apk", "base-master.apk"}]
    if not bases:
        bases = [name for name in names if PurePosixPath(name).name.startswith("base") and name.endswith(".apk")]
    if len(bases) != 1:
        raise HGMSError("INVALID_APKM", "APKM 中必须且只能有一个 base APK。")
    return bases[0]


def extract_apkm(archive: str | Path, destination: str | Path) -> list[Path]:
    """只将 APK 内容写入扁平目录，不沿用 ZIP 路径，阻止路径穿越。"""
    source = Path(archive)
    target = Path(destination)
    if source.suffix.lower() != ".apkm":
        raise HGMSError("INVALID_APKM", "仅支持 ZIP 格式的 .apkm 文件。")
    if target.exists():
        raise HGMSError("OUTPUT_EXISTS", f"解包目录已存在，为避免覆盖已停止：{target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".apkm-", dir=target.parent))
    total_size = 0
    try:
        with zipfile.ZipFile(source) as bundle:
            apk_entries = []
            seen_names: set[str] = set()
            for info in bundle.infolist():
                pure = PurePosixPath(info.filename)
                if pure.is_absolute() or ".." in pure.parts:
                    raise HGMSError("UNSAFE_APKM", "APKM 含不安全路径，已拒绝解包。")
                if info.is_dir() or not info.filename.lower().endswith(".apk"):
                    continue
                if info.flag_bits & 0x1:
                    raise HGMSError("UNSAFE_APKM", "不支持加密 APKM。")
                filename = pure.name
                if filename in seen_names:
                    raise HGMSError("UNSAFE_APKM", "APKM 含重复 APK 文件名。")
                seen_names.add(filename)
                total_size += info.file_size
                if info.file_size > 1024**3 or total_size > 2 * 1024**3:
                    raise HGMSError("UNSAFE_APKM", "APKM 解包尺寸超过安全限制。")
                apk_entries.append((info, filename))
            if not apk_entries:
                raise HGMSError("INVALID_APKM", "APKM 中没有 APK 文件。")
            base_name = PurePosixPath(base_apk_name([info.filename for info, _ in apk_entries])).name
            for info, filename in apk_entries:
                output = temporary / filename
                with bundle.open(info, "r") as source_stream, output.open("xb") as output_stream:
                    shutil.copyfileobj(source_stream, output_stream)
            ordered = sorted(temporary.glob("*.apk"), key=lambda path: (path.name != base_name, path.name))
            os.replace(temporary, target)
            return [target / path.name for path in ordered]
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise HGMSError("INVALID_APKM", "APKM 不是有效的 ZIP 或解包失败。") from exc
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


class ArtifactVerifier:
    def __init__(
        self,
        lock: PackageLock | None = None,
        *,
        apksigner: str | None = None,
        aapt: str | None = None,
        runner: ToolRunner | None = None,
        auto_detect: bool = True,
    ) -> None:
        self.lock = lock or load_lock()
        self.apksigner = apksigner or (find_android_tool("apksigner") if auto_detect else None)
        self.aapt = aapt or (find_android_tool("aapt") if auto_detect else None)
        self.runner = runner or _run_tool

    def _run(self, executable: str, args: list[str]) -> ToolResult:
        return self.runner([executable, *args], 120)

    def inspect(self, path: str | Path) -> dict[str, str | None] | None:
        """有 aapt 时读取包身份；没有时明确返回 None。"""
        if not self.aapt:
            return None
        source = Path(path)
        if source.suffix.lower() == ".apkm":
            temporary = Path(tempfile.mkdtemp(prefix="hgms-inspect-"))
            try:
                apks = extract_apkm(source, temporary / "apks")
                return self._badging(apks[0])
            finally:
                shutil.rmtree(temporary)
        return self._badging(source)

    def _badging(self, path: str | Path) -> dict[str, str | None]:
        result = self._run(self.aapt or "aapt", ["dump", "badging", str(path)])
        if result.returncode != 0:
            raise HGMSError("APK_IDENTITY_FAILED", "aapt 无法读取 APK 包名和版本，文件可能损坏。")
        identity = parse_badging(result.stdout)
        if not identity["package"]:
            raise HGMSError("APK_IDENTITY_FAILED", "aapt 输出中没有有效的 APK 包名和版本。")
        return identity

    def verify_certificate(self, path: str | Path) -> list[str]:
        if not self.apksigner:
            raise HGMSError(
                "APKSIGNER_NOT_FOUND",
                "未找到 apksigner，无法证明 APK 的 Google 签名；为安全起见已停止。",
                details={"manual_action": "安装 Android SDK Build-Tools，或配置 ANDROID_HOME/ANDROID_SDK_ROOT 后重试。"},
            )
        result = self._run(self.apksigner, ["verify", "--print-certs", str(path)])
        if result.returncode != 0:
            raise HGMSError("APK_SIGNATURE_INVALID", f"apksigner 校验失败：{Path(path).name}，文件已拒绝。")
        certificates = [
            match.lower()
            for match in re.findall(r"certificate\s+SHA-256\s+digest:\s*([0-9a-fA-F]{64})", result.stdout)
        ]
        if not certificates:
            raise HGMSError("APK_CERTIFICATE_MISSING", "apksigner 未返回证书 SHA-256，无法确认签名身份。")
        untrusted = [digest for digest in certificates if digest not in self.lock.certificate_sha256]
        if untrusted:
            raise HGMSError(
                "APK_CERTIFICATE_UNTRUSTED",
                "APK 签名证书不在 Google 证书白名单中，文件已拒绝。",
                details={"untrusted_certificate_sha256": untrusted},
            )
        return certificates

    def verify_apk(self, path: str | Path, spec: PackageSpec) -> dict:
        source = Path(path)
        certificates = self.verify_certificate(source)
        identity = self._badging(source) if self.aapt else None
        if identity:
            mismatches = []
            if identity["package"] != spec.package:
                mismatches.append("package")
            if identity["version_name"] != spec.version_name:
                mismatches.append("version_name")
            if spec.version_code is not None and identity["version_code"] != spec.version_code:
                mismatches.append("version_code")
            if identity["min_api"] and int(identity["min_api"]) != spec.min_api:
                mismatches.append("min_api")
            if mismatches:
                raise HGMSError(
                    "APK_IDENTITY_MISMATCH",
                    "APK 的包名、版本或 Min API 与锁清单不一致，文件已拒绝。",
                    details={"expected": spec.public_dict(), "actual": identity, "mismatches": mismatches},
                )
        return {
            "file": str(source),
            "sha256": sha256_file(source),
            "size": source.stat().st_size,
            "package": identity["package"] if identity else spec.package,
            "version_name": identity["version_name"] if identity else spec.version_name,
            "identity_status": "verified" if identity else "unknown_aapt_unavailable",
            "certificate_sha256": certificates,
            "signature_status": "verified",
        }

    def verify_artifact(self, path: str | Path, spec: PackageSpec) -> dict:
        source = Path(path)
        if source.suffix.lower() != f".{spec.format}":
            raise HGMSError("ARTIFACT_FORMAT_MISMATCH", f"{spec.package} 应使用 .{spec.format} 文件。")
        if spec.format == "apk":
            return {**self.verify_apk(source, spec), "format": "apk"}
        temporary = Path(tempfile.mkdtemp(prefix="hgms-bundle-check-"))
        try:
            apks = extract_apkm(source, temporary / "apks")
            records = [self.verify_apk(apk, spec) for apk in apks]
            return {
                "file": str(source),
                "format": "apkm",
                "sha256": sha256_file(source),
                "size": source.stat().st_size,
                "signature_status": "verified",
                "identity_status": "verified" if self.aapt else "unknown_aapt_unavailable",
                "apks": records,
            }
        finally:
            shutil.rmtree(temporary)


def install_plan(apk_files: Iterable[str | Path]) -> dict:
    """只生成安装参数，不连接设备，也不执行安装。"""
    files = [str(Path(path).resolve()) for path in apk_files]
    if not files:
        raise HGMSError("INSTALL_PLAN_EMPTY", "没有可用于安装规划的 APK。")
    command = ["adb", "install-multiple" if len(files) > 1 else "install", *files]
    return {"dry_run": True, "executed": False, "arguments": command}
