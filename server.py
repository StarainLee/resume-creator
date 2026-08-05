#!/usr/bin/env python3
"""
简历编辑本地服务 — stdlib http.server 实现

启动:
    python3 server.py
    # 默认端口 8765,浏览器打开 http://localhost:8765/

API:
    GET  /                          → 编辑器单页
    GET  /api/files                 → 列出 data 下所有 yaml 文件
    GET  /api/file?path=<rel>       → 返回 yaml 文本
    POST /api/file?path=<rel>       → body=text, 保存 yaml
    POST /api/build                 → 跑 build.py,返回结果
    GET  /api/preview               → 返回最新预览 png(添加缓存破坏 query)
    GET  /api/pdf                   → 返回最新成品 pdf
    GET  /api/txt                   → 返回最新 ATS txt
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


BUILD_DIR = Path(__file__).resolve().parent
DATA_DIR = BUILD_DIR / "data"
OUTPUT_DIR = BUILD_DIR / "out"

OUT_BASENAME = "resume"
PREVIEW_NAME = "resume-preview.png"

DEFAULT_PORT = 8765


# ===========================================================
# 工具
# ===========================================================

def safe_data_path(rel: str) -> Path:
    """限制 path 必须在 data/ 内部,防止目录遍历"""
    target = (DATA_DIR / rel).resolve()
    if not str(target).startswith(str(DATA_DIR)):
        raise ValueError(f"path 越界: {rel}")
    return target


def list_yaml_files() -> list[dict]:
    """列出 data/ 下所有 yaml 文件,按指定顺序分组返回"""
    rels: list[str] = []
    # 顶层
    for name in ("profile.yaml", "education.yaml"):
        p = DATA_DIR / name
        if p.exists():
            rels.append(name)
    # experience/ 按 _company.yaml 在前 + 数字 prefix 排序
    exp = DATA_DIR / "experience"
    if exp.exists():
        company = exp / "_company.yaml"
        if company.exists():
            rels.append("experience/_company.yaml")
        for p in sorted(exp.glob("[!_]*.yaml"), key=lambda p: p.name):
            rels.append(f"experience/{p.name}")
    # 末尾
    for name in ("internships.yaml", "ai_practice.yaml", "summary.yaml"):
        p = DATA_DIR / name
        if p.exists():
            rels.append(name)
    return [{"path": r, "name": Path(r).name} for r in rels]


# 友好显示名(用户在前端看到的标题)— 通用化 + 尊重工作子模块的自定义文件名
DISPLAY_NAMES = {
    "profile.yaml": "1 · 头部(姓名/联系方式)",
    "education.yaml": "2 · 教育经历",
    "experience/_company.yaml": "3 · 工作经历:公司行",
    "internships.yaml": "4 · 实习经历",
    "ai_practice.yaml": "5 · 项目 / AI 实操经历",
    "summary.yaml": "6 · 个人总结",
}


def display_for(rel: str) -> str:
    if rel in DISPLAY_NAMES:
        return DISPLAY_NAMES[rel]
    # experience/01-xxx.yaml 类:提取序号 + 文件名
    if rel.startswith("experience/") and rel.endswith(".yaml"):
        stem = Path(rel).stem
        return f"3 · 工作子模块 · {stem}"
    return rel


# ===========================================================
# 全局构建状态(避免并发构建)
# ===========================================================

_build_lock = threading.Lock()


def run_build() -> dict:
    """跑 build.py,返回 {ok, stdout, stderr}"""
    with _build_lock:
        proc = subprocess.run(
            [sys.executable, str(BUILD_DIR / "build.py")],
            capture_output=True,
            text=True,
            cwd=BUILD_DIR,
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }


# ===========================================================
# HTTP Handler
# ===========================================================

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def _send(self, code: int, ctype: str, body: bytes, extra_headers: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj, code: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, "application/json; charset=utf-8", body)

    def _send_text(self, text: str, code: int = 200, ctype: str = "text/plain; charset=utf-8") -> None:
        self._send(code, ctype, text.encode("utf-8"))

    def _send_file(self, path: Path, ctype: str) -> None:
        if not path.exists():
            self._send_json({"error": f"not found: {path.name}"}, 404)
            return
        data = path.read_bytes()
        self._send(200, ctype, data,
                   extra_headers={"Content-Disposition": f'inline; filename*=UTF-8\'\'{urllib.parse.quote(path.name)}'})

    def _parse_query(self) -> dict:
        parsed = urllib.parse.urlparse(self.path)
        return dict(urllib.parse.parse_qsl(parsed.query))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/" or path == "/index.html":
                html = (BUILD_DIR / "editor.html").read_text(encoding="utf-8")
                self._send_text(html, ctype="text/html; charset=utf-8")
            elif path == "/editor.js":
                js = (BUILD_DIR / "editor.js").read_text(encoding="utf-8")
                self._send_text(js, ctype="application/javascript; charset=utf-8")
            elif path == "/api/files":
                files = list_yaml_files()
                for f in files:
                    f["display"] = display_for(f["path"])
                self._send_json({"files": files})
            elif path == "/api/file":
                q = self._parse_query()
                target = safe_data_path(q["path"])
                if not target.exists():
                    self._send_json({"error": "not found"}, 404)
                    return
                self._send_text(target.read_text(encoding="utf-8"))
            elif path == "/api/preview":
                self._send_file(OUTPUT_DIR / PREVIEW_NAME, "image/png")
            elif path == "/api/pdf":
                self._send_file(OUTPUT_DIR / f"{OUT_BASENAME}.pdf", "application/pdf")
            elif path == "/api/txt":
                self._send_file(OUTPUT_DIR / f"{OUT_BASENAME}.txt", "text/plain; charset=utf-8")
            else:
                self._send_json({"error": "not found"}, 404)
        except Exception as e:
            self._send_json({"error": str(e)}, 500)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b""
            if path == "/api/file":
                q = self._parse_query()
                target = safe_data_path(q["path"])
                import yaml as _yaml
                try:
                    _yaml.safe_load(raw.decode("utf-8"))
                except _yaml.YAMLError as ye:
                    self._send_json({"error": f"YAML 语法错误: {ye}"}, 400)
                    return
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                self._send_json({"ok": True, "bytes": len(raw)})
            elif path == "/api/build":
                result = run_build()
                self._send_json(result, 200 if result["ok"] else 500)
            else:
                self._send_json({"error": "not found"}, 404)
        except Exception as e:
            self._send_json({"error": str(e)}, 500)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    port = int(os.environ.get("PORT", DEFAULT_PORT))
    addr = ("127.0.0.1", port)
    httpd = ThreadingHTTPServer(addr, Handler)
    url = f"http://localhost:{port}/"
    print("📝 简历编辑器已启动")
    print(f"   打开浏览器访问: {url}")
    print("   按 Ctrl+C 停止")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 已停止")


if __name__ == "__main__":
    main()
