#!/bin/bash

# 获取脚本所在目录
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# 设置 LD_LIBRARY_PATH
export LD_LIBRARY_PATH=$SCRIPT_DIR/assets/lib:$LD_LIBRARY_PATH

# 日志文件路径
USER_HOME=$(echo $HOME)
LOG_FILE="$USER_HOME/.cache/multimodal_chat/log/third_party.log"
PID_FILE="$USER_HOME/.cache/multimodal_chat/.gradio_pid"

# 检查日志文件是否存在且不为空
if [ -s $LOG_FILE ]; then
    TIMESTAMP=$(date +"%Y%m%d%H%M%S")
    mv $LOG_FILE "$LOG_FILE.$TIMESTAMP"
fi

# 检查 PID 文件是否存在且不为空
if [ -s $PID_FILE ]; then
    existing_pid=$(cat $PID_FILE)
    if ps -p $existing_pid > /dev/null; then
        echo "进程已存在，请先用 stop.sh 关闭进程后重试！"
        exit 1
    fi
fi

# 启动 Python 程序并执行 start_server() 函数，后台执行并重定向输出
nohup python -c "import sys; sys.path.insert(0, '$SCRIPT_DIR'); from multimodal_chat import start_server; start_server()" > $LOG_FILE 2>&1 &
