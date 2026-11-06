#!/usr/bin/env python3
"""HUAWEI-GMS 命令行入口。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hgms_lib.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
