"""APKMirror 下载与 resources/incoming 离线校验；不切换到其他来源。"""

from __future__ import annotations

import os
import socket
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable

from .artifacts import ArtifactVerifier, base_apk_name, extract_apkm, install_plan
from .errors import HGMSError
from .packages import DOWNLOAD_DIR, INCOMING_DIR, PackageLock, PackageSpec, load_lock
from .util import sha256_file


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self.links.append(values["href"] or "")
        for key in ("data-download-url", "data-url"):
            if values.get(key):
                self.links.append(values[key] or "")


def _allowed_apkmirror_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    hostname = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and (hostname == "apkmirror.com" or hostname.endswith(".apkmirror.com"))
    )


class APKMirrorClient:
    """只访问 APKMirror；Cloudflare/nonce 不作为可绕过的下载协议。"""

    def __init__(self, opener: Callable | None = None, *, timeout: int = 30) -> None:
        self.opener = opener or urllib.request.urlopen
        self.timeout = timeout

    def _open(self, url: str):
        if not _allowed_apkmirror_url(url):
            raise HGMSError("UNTRUSTED_DOWNLOAD_URL", "下载地址离开 APKMirror，已拒绝访问。")
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "HUAWEI-GMS/0.1 (+local artifact verifier)", "Accept": "*/*"},
        )
        try:
            response = self.opener(request, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            raise HGMSError(
                "APKMIRROR_HTTP_ERROR",
                f"APKMirror 返回 HTTP {exc.code}，未改换来源；请手动下载后导入。",
                details={"http_status": exc.code},
            ) from exc
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
            raise HGMSError(
                "APKMIRROR_NETWORK_ERROR",
                "无法连接 APKMirror，未改换来源；请手动下载后导入。",
            ) from exc
        final_url = response.geturl()
        if not _allowed_apkmirror_url(final_url):
            response.close()
            raise HGMSError("UNTRUSTED_DOWNLOAD_URL", "APKMirror 重定向到非白名单主机，已拒绝下载。")
        return response

    def _page(self, url: str) -> str:
        with self._open(url) as response:
            content_type = response.headers.get("Content-Type", "")
            body = response.read(5 * 1024 * 1024 + 1)
        if len(body) > 5 * 1024 * 1024:
            raise HGMSError("APKMIRROR_PAGE_TOO_LARGE", "APKMirror 页面异常过大，已停止解析。")
        if content_type and "html" not in content_type.lower():
            raise HGMSError("APKMIRROR_PARSE_ERROR", "预期下载页面却返回了其他内容，请改用手动导入。")
        text = body.decode("utf-8", errors="replace")
        lowered = text.lower()
        if any(marker in lowered for marker in ("cf-chl", "just a moment", "cloudflare", "captcha", "download_invalid_nonce")):
            raise HGMSError(
                "APKMIRROR_CHALLENGE",
                "APKMirror 页面出现 Cloudflare、验证码或失效 nonce，工具不会绕过；请手动下载后导入。",
            )
        return text

    def resolve(self, variant_url: str) -> str:
        queue = [variant_url]
        visited: set[str] = set()
        for _ in range(4):
            if not queue:
                break
            url = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)
            parsed = urllib.parse.urlparse(url)
            path = parsed.path.lower()
            if path.endswith((".apk", ".apkm")) or "download.php" in path or parsed.hostname == "download.apkmirror.com":
                return url
            html = self._page(url)
            parser = _LinkParser()
            parser.feed(html)
            for href in parser.links:
                candidate = urllib.parse.urljoin(url, href)
                if not _allowed_apkmirror_url(candidate):
                    continue
                candidate_path = urllib.parse.urlparse(candidate).path.lower()
                if candidate_path.endswith((".apk", ".apkm")) or "download" in candidate_path:
                    queue.append(candidate)
        raise HGMSError(
            "APKMIRROR_DOWNLOAD_NOT_FOUND",
            "未能从 APKMirror 变体页解析出实际文件，可能需要网页验证；请手动下载后导入。",
        )

    def download(self, url: str, destination: Path) -> None:
        with self._open(url) as response:
            content_type = response.headers.get("Content-Type", "").lower()
            if "html" in content_type:
                raise HGMSError(
                    "APKMIRROR_CHALLENGE",
                    "实际文件地址返回 HTML/验证页，未保存为 APK；请手动下载后导入。",
                )
            total = 0
            with destination.open("wb") as stream:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    total += len(block)
                    if total > 2 * 1024**3:
                        raise HGMSError("DOWNLOAD_TOO_LARGE", "下载文件超过 2 GiB 安全限制。")
                    stream.write(block)
                stream.flush()
                os.fsync(stream.fileno())


def _manual_details(spec: PackageSpec) -> dict:
    return {
        "package": spec.package,
        "expected_version": spec.version_name,
        "variant": spec.variant,
        "release_url": spec.release_url,
        "variant_url": spec.variant_url,
        "incoming_dir": str(INCOMING_DIR),
        "manual_action": f"从上述 APKMirror 页面手动下载 .{spec.format}，放入 incoming 后执行 fetch --offline。",
    }


def _with_manual_context(error: HGMSError, spec: PackageSpec) -> HGMSError:
    details = {**error.details, **_manual_details(spec)}
    return HGMSError(error.code, error.message, details=details, exit_code=error.exit_code)


def _offline_candidate(incoming: Path, spec: PackageSpec, verifier: ArtifactVerifier) -> Path:
    if not incoming.is_dir():
        raise HGMSError("OFFLINE_FILE_MISSING", f"未找到手动导入目录：{incoming}")
    matches: list[Path] = []
    for path in sorted(incoming.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".apk", ".apkm"}:
            continue
        identity = None
        if verifier.aapt:
            try:
                identity = verifier.inspect(path)
            except HGMSError:
                identity = None
        normalized_name = path.name.lower().replace("_", "-").replace(" ", "-")
        hint_match = any(hint.lower() in normalized_name for hint in (spec.package, *spec.filename_hints))
        if (identity and identity.get("package") == spec.package) or hint_match:
            matches.append(path)
    if not matches:
        raise HGMSError(
            "OFFLINE_FILE_MISSING",
            f"incoming 中找不到 {spec.package} 的 .{spec.format} 文件。",
            details=_manual_details(spec),
        )
    if len(matches) > 1:
        raise HGMSError(
            "OFFLINE_FILE_AMBIGUOUS",
            f"incoming 中有多个可能的 {spec.package} 文件，请只保留目标版本。",
            details={"candidates": [path.name for path in matches]},
        )
    return matches[0]


def _atomic_copy(source: Path, temporary: Path) -> None:
    with source.open("rb") as input_stream, temporary.open("wb") as output_stream:
        while True:
            block = input_stream.read(1024 * 1024)
            if not block:
                break
            output_stream.write(block)
        output_stream.flush()
        os.fsync(output_stream.fileno())


def fetch_one(
    spec: PackageSpec,
    verifier: ArtifactVerifier,
    *,
    offline: bool = False,
    incoming: str | Path = INCOMING_DIR,
    output_dir: str | Path = DOWNLOAD_DIR,
    client: APKMirrorClient | None = None,
) -> dict:
    destination_dir = Path(output_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)
    safe_variant = "".join(char if char.isalnum() or char in "-." else "-" for char in spec.variant)
    final_path = destination_dir / f"{spec.package}-{spec.version_name}-{safe_variant}.{spec.format}"
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination_dir, prefix=".download-", suffix=f".{spec.format}", delete=False
        ) as stream:
            temporary_path = Path(stream.name)
        if offline:
            source = _offline_candidate(Path(incoming), spec, verifier)
            _atomic_copy(source, temporary_path)
            source_description = str(source)
        else:
            client = client or APKMirrorClient()
            try:
                download_url = client.resolve(spec.variant_url)
                client.download(download_url, temporary_path)
            except HGMSError as exc:
                raise _with_manual_context(exc, spec) from exc
            source_description = download_url
        verification = verifier.verify_artifact(temporary_path, spec)
        os.replace(temporary_path, final_path)

        if spec.format == "apk":
            apks = [final_path]
            apk_records = [verification]
        else:
            extraction_dir = destination_dir / f"{final_path.stem}-{verification['sha256'][:12]}-apks"
            if extraction_dir.exists():
                apks = sorted(extraction_dir.glob("*.apk"), key=lambda path: (path.name != "base.apk", path.name))
                if not apks:
                    raise HGMSError("INVALID_APKM", "已有 APKM 解包目录为空，请移走该目录后重试。")
                base_name = PurePosixPath(base_apk_name([path.name for path in apks])).name
                apks.sort(key=lambda path: (path.name != base_name, path.name))
            else:
                apks = extract_apkm(final_path, extraction_dir)
            apk_records = [verifier.verify_apk(path, spec) for path in apks]
        return {
            "package": spec.package,
            "status": "verified",
            "source": source_description,
            "offline": offline,
            "file": str(final_path),
            "sha256": verification["sha256"],
            "signature_status": "verified",
            "identity_status": verification["identity_status"],
            "apks": apk_records,
            "installation": install_plan(apks),
            "note": "仅生成 dry-run 安装规划，未连接手机、未执行安装。",
        }
    except HGMSError as exc:
        if offline and exc.code not in {"OFFLINE_FILE_MISSING", "OFFLINE_FILE_AMBIGUOUS"}:
            raise _with_manual_context(exc, spec) from exc
        raise
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def fetch_packages(
    package_names: Iterable[str] | None = None,
    *,
    offline: bool = False,
    incoming: str | Path = INCOMING_DIR,
    output_dir: str | Path = DOWNLOAD_DIR,
    lock: PackageLock | None = None,
    verifier: ArtifactVerifier | None = None,
    client: APKMirrorClient | None = None,
) -> dict:
    lock = lock or load_lock()
    verifier = verifier or ArtifactVerifier(lock)
    specs = [lock.get(name) for name in package_names] if package_names else list(lock.specs)
    results = [fetch_one(spec, verifier, offline=offline, incoming=incoming, output_dir=output_dir, client=client) for spec in specs]
    return {
        "status": "verified",
        "offline": offline,
        "results": results,
        "device_writes": False,
        "installation_executed": False,
    }


def resources_report(lock: PackageLock | None = None, incoming: str | Path = INCOMING_DIR) -> dict:
    lock = lock or load_lock()
    incoming_path = Path(incoming)
    files = []
    if incoming_path.is_dir():
        for path in sorted(incoming_path.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".apk", ".apkm", ".zip"}:
                files.append({"file": str(path), "sha256": sha256_file(path), "size": path.stat().st_size})
    return {
        "google_components": [spec.public_dict() for spec in lock.specs],
        "google_certificate_sha256": sorted(lock.certificate_sha256),
        "incoming_dir": str(incoming_path),
        "incoming_files": files,
        "third_party_lzplay": {
            "policy": "manual_import_only",
            "auto_download": False,
            "trusted": False,
            "message": "第三方 lzplay/谷歌服务助手恢复资源不自动下载、不背书；如确需使用，请用户自行研究并手动放入 incoming。",
        },
    }
