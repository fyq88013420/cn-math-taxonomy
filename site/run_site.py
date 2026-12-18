#!/usr/bin/env python3
"""cn-math-taxonomy 本地站点：一键启动 / 重启 / 状态。

一般由项目根目录的 run-site.cmd（或桌面的“一键运行网站”）调用：
  python site/run_site.py           已启动则重启，未启动则启动，然后打开网页
  python site/run_site.py --no-open 同上，但不打开浏览器
  python site/run_site.py --status  只查看状态
  python site/run_site.py --stop    停止服务

说明：本仓库只带静态站点（site/）和 data/ 数据；原网站的账号/云同步后端是
Cloudflare Worker（site/api/），没有本地运行环境，因此本地“服务”只包含
页面 + /data 数据映射。
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
SERVE_PY = SITE_DIR / "serve.py"
HOST = os.environ.get("SITE_HOST", "127.0.0.1")
PORT = int(os.environ.get("SITE_PORT", "8791"))
APP_ID = "cn-math-taxonomy-site"
BASE = f"http://{HOST}:{PORT}"
LOG = Path(tempfile.gettempdir()) / "cn-math-taxonomy-site.log"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def health():
    """服务在跑且是本站服务时返回 health dict，否则 None。"""
    try:
        with urllib.request.urlopen(BASE + "/__health", timeout=1.5) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        if isinstance(data, dict) and data.get("app") == APP_ID:
            return data
    except Exception:
        pass
    return None


def port_pid():
    """找监听本端口的 PID（Windows 用 netstat，POSIX 用 lsof）。"""
    try:
        if os.name == "nt":
            out = subprocess.run(["netstat", "-ano"], capture_output=True, timeout=10).stdout
            text = out.decode("mbcs", "ignore")
            for line in text.splitlines():
                parts = line.split()
                if (len(parts) >= 5 and parts[0].upper() == "TCP"
                        and parts[3].upper() == "LISTENING"
                        and parts[1].endswith(f":{PORT}")):
                    return int(parts[4])
        else:
            out = subprocess.run(
                ["lsof", "-ti", f"tcp:{PORT}", "-sTCP:LISTEN"],
                capture_output=True, text=True, timeout=10,
            ).stdout.strip()
            if out:
                return int(out.splitlines()[0])
    except Exception:
        pass
    return None


def proc_name(pid):
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, timeout=10,
            ).stdout
            text = out.decode("mbcs", "ignore").strip()
            if text:
                first = text.splitlines()[0]
                if "," in first:
                    return first.split(",")[0].strip('"')
                return first
        else:
            return subprocess.run(
                ["ps", "-o", "comm=", "-p", str(pid)],
                capture_output=True, text=True, timeout=10,
            ).stdout.strip()
    except Exception:
        pass
    return ""


def kill_pid(pid):
    try:
        if os.name == "nt":
            r = subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                capture_output=True, creationflags=CREATE_NO_WINDOW, timeout=15,
            )
            return r.returncode == 0
        os.kill(pid, 15)
        return True
    except Exception:
        return False


def wait_gone(timeout=6.0):
    end = time.time() + timeout
    while time.time() < end:
        if health() is None and port_pid() is None:
            return True
        time.sleep(0.25)
    return health() is None and port_pid() is None


def start_server():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    logf = open(LOG, "w", encoding="utf-8")
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "DETACHED_PROCESS", 0)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                 | CREATE_NO_WINDOW)
    p = subprocess.Popen(
        [sys.executable, str(SERVE_PY)],
        cwd=str(SITE_DIR),
        stdin=subprocess.DEVNULL,
        stdout=logf,
        stderr=subprocess.STDOUT,
        creationflags=flags,
        close_fds=True,
    )
    for _ in range(60):
        time.sleep(0.25)
        h = health()
        if h:
            return h
        if p.poll() is not None:
            break
    try:
        msg = LOG.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        msg = ""
    print(f"[错误] 本地服务启动失败，日志：{LOG}")
    if msg:
        print(msg)
    return None


def stop_server(target_pid=None):
    h = health()
    pid = (h or {}).get("pid") or target_pid or port_pid()
    if not pid:
        print("本地站点未在运行。")
        return True
    name = proc_name(pid)
    if not kill_pid(pid):
        print(f"[错误] 无法结束进程 PID {pid}（{name}），请手动关闭。")
        return False
    if not wait_gone():
        print(f"[错误] 端口 {PORT} 仍未释放（PID {pid}）。")
        return False
    print(f"已停止旧的站点服务（PID {pid}，{name or '未知进程'}）。")
    return True


def main(argv):
    args = set(argv[1:])
    no_open = "--no-open" in args

    if "--status" in args:
        h = health()
        if h:
            print(f"运行中：{BASE}/  服务 PID {h.get('pid')}，数据目录 {SITE_DIR.parent / 'data'}")
        else:
            pid = port_pid()
            if pid:
                print(f"端口 {PORT} 被 PID {pid}（{proc_name(pid)}）占用，但不是本站服务。")
            else:
                print("未运行。")
        return 0

    if "--stop" in args:
        return 0 if stop_server() else 1

    h = health()
    if h:
        print(f"检测到站点已启动（PID {h.get('pid')}），正在重启…")
        if not stop_server(h.get("pid")):
            return 1
    else:
        pid = port_pid()
        if pid:
            name = proc_name(pid)
            if name.lower().startswith("python"):
                print(f"端口 {PORT} 被旧的 Python 静态服务占用（PID {pid}），将结束它并重启…")
                if not stop_server(pid):
                    return 1
            else:
                print(f"[错误] 端口 {PORT} 被其它程序占用：PID {pid}（{name}）。"
                      f"请先关闭它，或设置环境变量 SITE_PORT 换端口。")
                return 1
        else:
            print(f"站点未启动，正在启动（{BASE}/）…")

    h = start_server()
    if not h:
        return 1
    print(f"本地站点已就绪：{BASE}/  （服务 PID {h.get('pid')}）")
    print("前端页面与 /data 数据由本机 Python 服务提供；账号登录/云同步依赖线上 Cloudflare 后端，本地不可用。")
    if not no_open:
        try:
            webbrowser.open(BASE + "/")
            print("已打开浏览器。")
        except Exception as e:
            print(f"自动打开浏览器失败（{e}），请手动访问 {BASE}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
