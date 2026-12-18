#!/usr/bin/env python3
"""cn-math-taxonomy 本地站点服务。

- 站点根目录：site/（index.html、assets/、diagnose/、explore/ ...）
- /data/* 映射到项目根目录的 data/（官方仓库更新的知识图谱、课标、题库）
- /__health 返回 JSON 标识与 PID，供 run_site.py 判断是否已启动 / 重启用

只依赖 Python 标准库。
"""
import http.server
import json
import os
import sys
import urllib.parse
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
ROOT_DIR = SITE_DIR.parent
DATA_DIR = ROOT_DIR / "data"
HOST = os.environ.get("SITE_HOST", "127.0.0.1")
PORT = int(os.environ.get("SITE_PORT", "8791"))
APP_ID = "cn-math-taxonomy-site"


class Handler(http.server.SimpleHTTPRequestHandler):
    server_version = "CnMathTaxonomySite/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE_DIR), **kwargs)

    def _path_only(self):
        return urllib.parse.unquote(self.path.split("?", 1)[0].split("#", 1)[0])

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self._path_only() == "/__health":
            self._send_json({
                "ok": True,
                "app": APP_ID,
                "pid": os.getpid(),
                "port": self.server.server_address[1],
            })
            return
        super().do_GET()

    def translate_path(self, path):
        p = urllib.parse.unquote(path.split("?", 1)[0].split("#", 1)[0])
        if p == "/data" or p.startswith("/data/"):
            rel = p[len("/data"):].lstrip("/")
            data_root = DATA_DIR.resolve()
            target = (DATA_DIR / rel).resolve()
            try:
                target.relative_to(data_root)
            except ValueError:
                return str(data_root / "__forbidden__")
            return str(target)
        return super().translate_path(path)

    def log_message(self, fmt, *args):
        if os.environ.get("SITE_LOG"):
            super().log_message(fmt, *args)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def main():
    if not DATA_DIR.is_dir():
        print(f"找不到数据目录：{DATA_DIR}", file=sys.stderr)
        sys.exit(1)
    try:
        httpd = Server((HOST, PORT), Handler)
    except OSError as e:
        print(f"端口 {HOST}:{PORT} 无法绑定：{e}", file=sys.stderr)
        sys.exit(1)
    print(f"cn-math-taxonomy 本地站点已启动: http://{HOST}:{PORT}/ (pid {os.getpid()})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
