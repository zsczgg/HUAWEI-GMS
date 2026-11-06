"""读取并校验固定组件清单，不将页面哈希误认为 APK 签名。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from .errors import HGMSError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOCK_PATH = PROJECT_ROOT / "config" / "packages.lock.json"
INCOMING_DIR = PROJECT_ROOT / "resources" / "incoming"
DOWNLOAD_DIR = PROJECT_ROOT / "resources" / "downloaded"

GOOGLE_PACKAGES = (
    "com.google.android.gsf.login",
    "com.google.android.gsf",
    "com.google.android.gms",
    "com.android.vending",
)
MICROG_PACKAGES = (
    "com.mgoogle.android.gms",
    "com.mgoogle.android.gsf",
    "org.microg.gms",
    "org.microg.gsf",
    "app.revanced.android.gms",
    "app.revanced.android.gsf",
)
RELATED_PACKAGES = frozenset(GOOGLE_PACKAGES + MICROG_PACKAGES)


@dataclass(frozen=True)
class PackageSpec:
    package: str
    display_name: str
    version_name: str
    version_code: str | None
    variant: str
    min_api: int
    format: str
    release_url: str
    variant_url: str
    filename_hints: tuple[str, ...]

    @classmethod
    def from_dict(cls, data: dict) -> "PackageSpec":
        spec = cls(
            package=data["package"],
            display_name=data["display_name"],
            version_name=str(data["version_name"]),
            version_code=str(data["version_code"]) if data.get("version_code") is not None else None,
            variant=str(data["variant"]),
            min_api=int(data["min_api"]),
            format=data["format"],
            release_url=data["release_url"],
            variant_url=data["variant_url"],
            filename_hints=tuple(data.get("filename_hints", ())),
        )
        if spec.package not in GOOGLE_PACKAGES:
            raise HGMSError("INVALID_LOCK", "锁清单包含未授权的 Google 组件包名。")
        if spec.format not in {"apk", "apkm"}:
            raise HGMSError("INVALID_LOCK", "锁清单包含不支持的文件格式。")
        if spec.min_api < 1:
            raise HGMSError("INVALID_LOCK", "锁清单中的 Min API 无效。")
        for url in (spec.release_url, spec.variant_url):
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname not in {"apkmirror.com", "www.apkmirror.com"}:
                raise HGMSError("INVALID_LOCK", "锁清单只允许 APKMirror 的 HTTPS 发布页和变体页。")
        return spec

    def public_dict(self) -> dict:
        return {
            "package": self.package,
            "display_name": self.display_name,
            "version_name": self.version_name,
            "version_code": self.version_code,
            "variant": self.variant,
            "min_api": self.min_api,
            "format": self.format,
            "release_url": self.release_url,
            "variant_url": self.variant_url,
        }


@dataclass(frozen=True)
class PackageLock:
    specs: tuple[PackageSpec, ...]
    certificate_sha256: frozenset[str]

    def get(self, package: str) -> PackageSpec:
        for spec in self.specs:
            if spec.package == package:
                return spec
        raise HGMSError(
            "UNKNOWN_PACKAGE",
            f"锁清单中没有组件 {package}。",
            details={"supported_packages": list(GOOGLE_PACKAGES)},
        )


@lru_cache(maxsize=4)
def load_lock(path: str | Path = DEFAULT_LOCK_PATH) -> PackageLock:
    lock_path = Path(path)
    try:
        with lock_path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise HGMSError("INVALID_LOCK", "无法读取组件锁清单，请检查配置文件。") from exc
    try:
        specs = tuple(PackageSpec.from_dict(item) for item in data["packages"])
        certificates = frozenset(item.lower() for item in data["google_signing_cert_sha256"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HGMSError("INVALID_LOCK", "组件锁清单字段不完整或格式错误。") from exc
    if {spec.package for spec in specs} != set(GOOGLE_PACKAGES) or len(specs) != 4:
        raise HGMSError("INVALID_LOCK", "锁清单必须且只能包含四个指定的 Google 组件。")
    if not certificates or any(not re.fullmatch(r"[0-9a-f]{64}", item) for item in certificates):
        raise HGMSError("INVALID_LOCK", "Google 证书 SHA-256 白名单格式错误。")
    return PackageLock(specs, certificates)
