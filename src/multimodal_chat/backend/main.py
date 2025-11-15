import json
import os
import threading
import time
import uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from multimodal_chat import CACHE_PATH, get_root_path
from multimodal_chat.backend.audio import audio
from multimodal_chat.backend.constants import (
    API_VERSION_PREFIX_V1,
    DEAL_DATA_STATUS_CHATTING,
    DEAL_DATA_STATUS_COMPLETED,
    DIR_NAME_FRAME,
    DIR_NAME_TEMP,
    META_DICT,
)
from multimodal_chat.backend.data import data
from multimodal_chat.backend.models import (
    ChatResponse,
    ChatState,
    Response,
    StepNotEnd,
    StepNotStarted,
)
from multimodal_chat.backend.state_machine import ChatMeta, StateMachine, cache
from multimodal_chat.backend.video import video


app = FastAPI()

app.include_router(audio.router)
app.include_router(video.router)
app.include_router(data.router)


@app.get(f"{API_VERSION_PREFIX_V1}/start_chat/{{chat_meta}}")
async def start_chat(chat_meta: str):
    """
    get /api/v1/start_chat/{chat_meta}
    -------------------------------------------

    开始一个新的会话，会话过程可能包括多个阶段，每个阶段可能有多次交流

    参数：
    :::::::::::::::
    - **chat_meta**: `str` 会话配置文件名称

    返回：
    :::::::::::::::::
    - **ChatResponse**: 其值参见`ChatState`类的定义
    """
    id = str(uuid.uuid1())
    start_time = time.time()
    flow_json = json.load(open(META_DICT[chat_meta], "r"))
    # 去掉 question_num_plan 中 阶段问题数量为 0 的数据
    filtered_speech_num_plan = {key: value for key, value in flow_json["question_num_plan"].items() if value != 0}
    num_zero_speech = [key for key, value in flow_json["question_num_plan"].items() if value == 0]
    filtered_stage_order = [stage for stage in flow_json["stage_order"] if stage not in num_zero_speech]
    data = {
        "id": id,
        "chat_status": DEAL_DATA_STATUS_CHATTING,
        "chat_meta": ChatMeta(
            id=id,
            start_time=start_time,
            owner=flow_json["owner"],
            name=flow_json["name"],
            version=flow_json["version"],
        ),
        "frame_timestamps": [],
        "audio_list": {},
        "flow_meta": flow_json,
        "stage_order": filtered_stage_order,
        "question_num_plan": filtered_speech_num_plan,
        "only_assistant_speak_stage": flow_json["only_assistant_speak_stage"],
    }
    state_machine = StateMachine(**data)
    cache[id] = state_machine
    # 建立数据目录
    os.makedirs(os.path.join(CACHE_PATH, id, DIR_NAME_FRAME), exist_ok=True)
    os.makedirs(os.path.join(CACHE_PATH, id, DIR_NAME_TEMP), exist_ok=True)
    return ChatResponse(data=ChatState(id=id))


@app.get(f"{API_VERSION_PREFIX_V1}/start_step/{{id}}")
async def start_step(id: str):
    """
    get /api/v1/start_step/{id}
    -------------------------------------------

    开始一个新的发言，有可能是用户发言，也有可能是语音助手发言

    参数：
    ::::::::::::::::
    - **id**: `str` 会话id，用于找到此次对话的相关配置

    返回：
    :::::::::::::::::
    - **ChatResponse**: 在没有发生异常时返回，其值参见`ChatState`类的定义
    - **Response**: 在没有找到此次对话相关配置时返回，其值参见`Response`类的定义
    """
    try:
        return ChatResponse(data=cache[id].start_step())
    except StepNotEnd as e:
        return Response(code=e.code, message=e.errors)


@app.get(f"{API_VERSION_PREFIX_V1}/end_step/{{id}}")
async def end_step(id: str):
    """
    get /api/v1/end_step/{id}
    -------------------------------------------

    结束一个发言，有可能是用户发言，也有可能是语音助手发言

    参数：
    :::::::::::::::
    - **id**: `str`会话id，用于找到此次对话的相关配置

    返回：
    :::::::::::::::::
    - **ChatResponse**: 在没有发生异常时返回，其值参见`ChatState`类的定义
    - **Response**: 在没有找到发言相关配置时返回，其值参见`Response`类的定义
    """
    try:
        return ChatResponse(data=cache[id].end_step())
    except StepNotStarted as e:
        return Response(code=e.code, message=e.errors)


@app.get(f"{API_VERSION_PREFIX_V1}/end_chat/{{id}}")
async def end_chat(id: str):
    """
    get /api/v1/end_chat/{id}
    ----------------------------------

    结束一个会话，会话结束意味着用户和AI助理的交流结束，后面可以开始处理数据了
    如果用户想要查看后续的数据，可以用户调用
    如果用户不主动结束会话，然后开启数据处理流程，也可以等server端定时结束会话

    参数：
    - **id**: `str`会话id，用于找到此次对话的相关配置

    返回：
    - **Response**: 在没有发生异常时返回，其值参见`Response`类的定义
    ```
    data: {"status": "completed"}
    ```
    """
    cache[id].save_state()

    # 批处理数据
    def deal_data():
        cache[id].deal_data()

    threading.Thread(target=deal_data).start()
    return Response(code=0, message="Chat is end, data is processing.", data={"status": cache[id].chat_status})


@app.get(f"{API_VERSION_PREFIX_V1}/get_chat_state/{{id}}")
async def get_chat_state(id: str):
    """
    get /api/v1/get_chat_state/{id}
    --------------------------------------

    查询会话当前状态，其值可能是：
    - **chatting**: 会话正在进行中
    - **waiting_deal_data**: 会话已结束，正在等待处理数据
    - **merging_file**: 正在合并音频文件
    - **update_chat_meta**: 会话留存元数据正在更新
    - **recreate_video**: 会话视频正在重建
    - **generate_video**: 完整会话视频正在生成
    - **extract_structured_data**: 会话结构化数据正在提取
    - **voice_sentiment_analysis**: 会话语音情感分析正在进行
    - **completed**: 整个会话过程已结束，相关配置会在内存中被清理

    参数：
    :::::::::::::
    - **id**: `str`会话id，用于找到此次对话的相关配置

    返回：
    - **Response**: 在没有发生异常时返回，其值参见`Response`类的定义
      有两种特殊情况：
      1. 已结束会话，相关配置没在内存中，已经被持久化
      2. 未找到相关会话，返回code=404
    ```
    data: {"status": {当前状态}}
    ```
    """
    # 不存在某个会话，返回404
    state_machine = cache.get(id, None)
    if state_machine is None:
        all_chat_ids = [name for name in os.listdir(CACHE_PATH) if os.path.isdir(os.path.join(CACHE_PATH, name))]
        # 对话结束，查看是否存在过
        if id in all_chat_ids:
            return Response(
                code=0,
                message="Chat is already backup, use data interface to get more infomation.",
                data={"status": DEAL_DATA_STATUS_COMPLETED},
            )
        return Response(code=404, message=f"Chat id not found: {id}")
    return Response(data={"status": state_machine.chat_status})


# 挂载静态文件目录
static_path = os.path.join(get_root_path(), "frontend", "static")
app.mount("/static", StaticFiles(directory=static_path), name="static")

templates_path = os.path.join(get_root_path(), "frontend", "templates")
templates = Jinja2Templates(directory=templates_path)

@app.middleware("http")
async def add_cache_control_header(request, call_next):
    """
    add_cache_control_header
    ------------------------------------

    lock the response header to prevent caching
    临时调试用
    """
    response = await call_next(request)
    # 设置Cache-Control头，禁止缓存
    response.headers["Cache-Control"] = "no-store"
    return response

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
