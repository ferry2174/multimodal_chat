#!/bin/bash

# 获取脚本所在目录
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# 启动 Python 程序并执行 start_server() 函数
python -c "import sys; sys.path.insert(0, '$SCRIPT_DIR'); from multimodal_chat import stop_server; stop_server()"
