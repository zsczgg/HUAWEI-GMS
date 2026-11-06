"""路径、哈希和日志脱敏工具。"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


_SECRET_LABELS = r"(?:serial(?:no|number)?|imei|meid|android_id|account|email)"
_SERIAL_RE = re.compile(
    rf"(?i)\b({_SECRET_LABELS})\b\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_ADB_SERIAL_RE = re.compile(r"(?i)(\badb\s+(?:-[^\s]+\s+)*-s\s+)(\S+)")
_DEVICE_LINE_RE = re.compile(r"(?im)(^|[;|]\s*)([^\s:]+)\s+(device|unauthorized|offline|recovery|sideload)\s*$")


def redact_text(text: str) -> str:
    """隐藏常见账号、设备标识和 ADB 序列号，不改变其他诊断文本。"""
    text = _ADB_SERIAL_RE.sub(r"\1<设备标识>", text)
    text = _DEVICE_LINE_RE.sub(lambda match: f"{match.group(1)}<设备标识> {match.group(3)}", text)
    text = _SERIAL_RE.sub(lambda match: f"{match.group(1)}=<已脱敏>", text)
    return _EMAIL_RE.sub("<账号已脱敏>", text)


def redact_data(value: Any) -> Any:
    """递归脱敏准备写入日志或 JSON 的数据。"""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, list):
        return [redact_data(item) for item in value]
    if isinstance(value, tuple):
        return [redact_data(item) for item in value]
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if re.fullmatch(_SECRET_LABELS, str(key), re.IGNORECASE):
                result[key] = "<已脱敏>"
            else:
                result[key] = redact_data(item)
        return result
    return value


def safe_log(message: str) -> str:
    """供上层 logger 使用的单行脱敏消息。"""
    return redact_text(message).replace("\r", " ").replace("\n", " | ")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json_atomic(path: str | Path, data: Any) -> None:
    """在目标目录写临时文件并原子替换，避免留下半个 JSON。"""
    import os
    import tempfile

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=destination.parent, prefix=".hgms-", delete=False
        ) as stream:
            temporary_name = stream.name
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, destination)
    finally:
        if temporary_name and Path(temporary_name).exists():
            Path(temporary_name).unlink()
