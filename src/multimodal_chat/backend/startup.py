import argparse
import logging
import os
import signal

import psutil
import uvicorn

from multimodal_chat import CACHE_PATH, get_root_path


logger = logging.getLogger(__name__)

pid_file_name = ".app_pid"

def start_app(reload=False):
    parser = argparse.ArgumentParser(description="YUHE, a chatbot framework.")
    parser.add_argument("--root_dir", type=str, default=None, help="App root directory")
    parser.add_argument("--port", type=int, default=8000, help="App startup port")
    args = parser.parse_args()

    if args.root_dir is not None:
        os.environ["ROOT_DIR"] = args.root_dir

    pid_file_path = os.path.join(CACHE_PATH, "..", pid_file_name)

    # 检查 PID 文件是否存在且不为空
    if os.path.exists(pid_file_path) and os.path.getsize(pid_file_path) > 0:
        with open(pid_file_path, "r") as pid_file:
            existing_pid = int(pid_file.read().strip())
            # 检查进程是否存在
            if psutil.pid_exists(existing_pid):
                raise ValueError(f"Another instance of multimodal_chat is already running with PID {existing_pid}.")

    # 记录当前进程的 PID
    with open(pid_file_path, "w") as pid_file:
        logger.info(f"Starting multimodal_chat app server with PID {os.getpid()}")
        pid_file.write(str(os.getpid()))

#    uvicorn.run("multimodal_chat.backend.main:app", host="0.0.0.0", port=args.port, reload=False)
    uvicorn.run(
        "multimodal_chat.backend.main:app",
        host="0.0.0.0",
        port=args.port,
        reload=reload,
        ssl_keyfile=os.path.join(get_root_path(), "assets", "cert", "192.168.1.7+2-key.pem"),
        ssl_certfile=os.path.join(get_root_path(), "assets", "cert", "192.168.1.7+2.pem"),
    )

def stop_app():
    with open(os.path.join(CACHE_PATH, "..", pid_file_name), "r") as pid_file:
        app_pid = int(pid_file.read().strip())
    os.kill(app_pid, signal.SIGTERM)
    logger.info(f"Stopping multimodal_chat app with PID {app_pid}")

if __name__ == "__main__":
    start_app(False)
