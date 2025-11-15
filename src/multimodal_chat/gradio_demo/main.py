import logging
import os
import signal

import psutil
from importnb import Notebook

from multimodal_chat import CACHE_PATH


logger = logging.getLogger(__name__)

pid_file_name = ".demo_pid"

def start_demo():
    pid_file_path = os.path.join(CACHE_PATH, "..", pid_file_name)

    # 检查 PID 文件是否存在且不为空
    if os.path.exists(pid_file_path) and os.path.getsize(pid_file_path) > 0:
        with open(pid_file_path, "r") as pid_file:
            existing_pid = int(pid_file.read().strip())
            # 检查进程是否存在
            if psutil.pid_exists(existing_pid):
                raise ValueError("Another multimodal_chat demo server is already running with PID {}".format(existing_pid))

    with Notebook():
        # 记录当前进程的 PID
        with open(pid_file_path, "w") as pid_file:
            logger.info(f"Starting multimodal_chat demo server with PID {os.getpid()}")
            pid_file.write(str(os.getpid()))
        from multimodal_chat.gradio_demo import vc_gradio  # type: ignore  # noqa: F401


def stop_demo():
    with open(os.path.join(CACHE_PATH, "..", pid_file_name), "r") as pid_file:
        gradio_pid = int(pid_file.read().strip())
    os.kill(gradio_pid, signal.SIGTERM)
    logger.info(f"Stopping multimodal_chat demo server with PID {gradio_pid}")


if __name__ == "__main__":
    start_demo()
    #stop_demo()
