"""仅监听本机的 Web 控制台；所有设备操作复用 CLI 安全门。"""
from __future__ import annotations

import json
import secrets
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = PROJECT_ROOT / "web"
ENTRY = PROJECT_ROOT / "scripts" / "hgms.py"
MAX_BODY = 16_384


def run_command(command: str, options: dict, token: str) -> dict:
    allowed = {"doctor", "verify", "resources", "fetch", "backup", "rollback"}
    if command not in allowed:
        return {"ok": False, "error": {"code": "INVALID_COMMAND", "message": "不支持的操作。"}}
    args = [sys.executable, str(ENTRY), "--json", command]
    if command == "fetch":
        args.append("--offline" if options.get("offline") else "--output-dir")
        if options.get("offline"):
            pass
        else:
            args.append(str(PROJECT_ROOT / "resources" / "downloaded"))
    elif command == "backup":
        output = str(options.get("output", "")).strip()
        if not output:
            return {"ok": False, "error": {"code": "OUTPUT_REQUIRED", "message": "请填写一个新的空备份目录。"}}
        args.extend(["--output", output])
    elif command == "rollback":
        manifest = str(options.get("manifest", "")).strip()
        if manifest:
            args.extend(["--manifest", manifest])
        if options.get("apply"):
            if options.get("confirmation") != "确认恢复":
                return {"ok": False, "error": {"code": "CONFIRM_REQUIRED", "message": "实际恢复必须输入“确认恢复”。"}}
            if not manifest:
                return {"ok": False, "error": {"code": "MANIFEST_REQUIRED", "message": "实际恢复必须选择备份 manifest.json。"}}
            args.extend(["--apply", "--confirm"])
    try:
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            payload = {"ok": False, "error": {"code": "COMMAND_OUTPUT_INVALID", "message": (result.stderr or result.stdout or "命令无输出")[-2000:]}}
        payload["exit_code"] = result.returncode
        return payload
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": {"code": "COMMAND_TIMEOUT", "message": "操作超时，已停止等待；请检查连接后重试。"}}


def serve(host: str = "127.0.0.1", port: int = 8766, open_browser: bool = True) -> None:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("控制台只允许监听本机地址。")
    token = secrets.token_urlsafe(24)
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "HUAWEI-GMS/0.1"

        def log_message(self, fmt, *args):
            return

        def send_bytes(self, status: int, body: bytes, content_type: str):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status: int, data: dict):
            self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/health":
                self.send_json(200, {"ok": True, "version": "0.1.0"})
                return
            relative = "index.html" if path == "/" else path.lstrip("/")
            target = (WEB_ROOT / relative).resolve()
            if not target.is_relative_to(WEB_ROOT.resolve()) or not target.is_file():
                self.send_json(404, {"ok": False, "error": {"message": "页面不存在。"}})
                return
            types = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
            self.send_bytes(200, target.read_bytes(), types.get(target.suffix, "application/octet-stream"))

        def do_POST(self):
            if urlparse(self.path).path != "/api/command":
                self.send_json(404, {"ok": False, "error": {"message": "接口不存在。"}})
                return
            if self.headers.get("X-HGMS-Token") != token:
                self.send_json(403, {"ok": False, "error": {"message": "控制台会话无效，请重新启动。"}})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_BODY:
                    raise ValueError
                body = json.loads(self.rfile.read(length))
                command = str(body["command"])
                options = body.get("options") or {}
                if not isinstance(options, dict):
                    raise ValueError
            except (ValueError, KeyError, json.JSONDecodeError):
                self.send_json(400, {"ok": False, "error": {"message": "请求格式不正确。"}})
                return
            with lock:
                result = run_command(command, options, token)
            self.send_json(200, result)

    server = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{server.server_port}/?token={token}"
    print(f"HUAWEI-GMS 控制台：{url}", flush=True)
    print("仅监听本机；关闭此终端即可退出控制台。", flush=True)
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
