"""Windows 本地启动入口。绑定成功后才向本进程的服务发起健康检查。"""

import argparse
import json
import os
import sys
import time
import webbrowser
from http.client import HTTPConnection, HTTPException
from threading import Thread

from werkzeug.serving import make_server

from src.config import Config, DEFAULT_DB_PATH


def wait_until_healthy(host: str, port: int, worker: Thread) -> None:
    deadline = time.monotonic() + 10
    while worker.is_alive() and time.monotonic() < deadline:
        conn = HTTPConnection(host, port, timeout=0.75)
        try:
            conn.request("GET", "/api/health")
            response = conn.getresponse()
            if response.status == 200:
                data = json.load(response)
                if data.get("ok") and data.get("service") == "FrameLedger":
                    return
        except (OSError, HTTPException, ValueError):
            pass
        finally:
            conn.close()
        time.sleep(0.2)
    raise RuntimeError("服务未能通过 /api/health 健康检查，请检查启动日志")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="检查启动和健康响应后退出，不打开浏览器")
    args = parser.parse_args()
    # 导入 Config 时 python-dotenv 已读取项目根目录 .env，系统环境变量优先。
    host = os.getenv("HOST", "").strip() or "127.0.0.1"
    raw_port = os.getenv("PORT", "").strip() or "5000"
    if not raw_port.isdecimal() or not 1 <= int(raw_port) <= 65535:
        parser.error("PORT 必须是 1 到 65535 之间的整数")
    port = int(raw_port)
    if Config.SQLALCHEMY_DATABASE_URI == f"sqlite:///{DEFAULT_DB_PATH.as_posix()}":
        if DEFAULT_DB_PATH.exists():
            print("保留已有数据库。手动执行 python src/init_db.py 将覆盖重建，请先备份。")
        else:
            print("首次启动，缺少默认数据库，将自动初始化七表和种子数据。")

    from src.app import app

    target = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    address = f"[{target}]" if ":" in target else target
    url = f"http://{address}:{port}"
    with make_server(host, port, app, threaded=True) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            wait_until_healthy(target, port, worker)
            print(f"[FrameLedger] 健康检查通过 {url}", flush=True)
            if args.check:
                return
            if not webbrowser.open(url):
                print("未能自动打开浏览器，请访问上方地址。")
            while worker.is_alive():
                worker.join(timeout=1)
            raise RuntimeError("服务意外退出")
        finally:
            if worker.is_alive():
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as err:
        sys.exit(f"[启动失败] {err}")
