"""可供 CLI 与 Web API 共用的结构化错误。"""

from __future__ import annotations

from typing import Any


class HGMSError(Exception):
    """带稳定错误码和中文说明的预期错误。"""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        exit_code: int = 2,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.exit_code = exit_code

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }
