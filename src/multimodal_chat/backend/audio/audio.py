import logging
import os
import threading

import numpy as np
import soundfile
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from multimodal_chat import CACHE_PATH, get_root_path
from multimodal_chat.backend.constants import API_VERSION_PREFIX_V1, ROLE_ASSISTANT
from multimodal_chat.backend.models import BaseModel, Response
from multimodal_chat.backend.state_machine import cache
from multimodal_chat.model.asr_streaming import generate


logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{API_VERSION_PREFIX_V1}/audio")


class StreamingASRRequest(BaseModel):
    """
    class StreamingASRRequest::BaseModel
    ----------------------------------------------

    用于语音识别流式接口的请求参数。

    属性：
    :::::::::::::::::
    - **id**: str，会话 ID
    - **sample_rate**: int，音频采样率
    - **audio**: list，音频数据
    - **is_final**: bool，是否是结尾
    - **dtype**: str，音频数据需要被转化为numpy array类型，这是numpy的dtype参数
    """

    id: str
    sample_rate: int
    audio: list
    is_final: bool
    dtype: str


def save_audio_data(id: str, file_name: str, audio_data: np.ndarray, sample_rate: int):
    file_path = os.path.join(CACHE_PATH, id, file_name)
    with open(file_path, "wb") as file:
        soundfile.write(file, audio_data, sample_rate)
    logger.info(f"Audio data saved to {file_path}")


@router.post("/asr_streaming")
async def asr_streaming(data: StreamingASRRequest) -> Response:
    """
    post /api/v1/audio/streaming
    -------------------------------------------

    语音识别流式接口，用于实时识别语音。

    参数：
    :::::::::::::::
    - **data**: 参见`StreamingASRRequest`类的定义

    返回：
    :::::::::::::::::
    - **Response**: 其值参见`Response`类的定义
    ```
    data={"text": {识别结果}}
    ```
    """
    print("in asr_streaming.............")
    audio = np.array(data.audio, dtype=data.dtype)
    # 获取业务状态
    state = cache[data.id]
    current_stage = state.chat_meta.stages[state.stage_order[len(state.chat_meta.stages) - 1]][-1]
    if current_stage.step.speaker == ROLE_ASSISTANT:
        return Response(data={"text": ""})
    # 保存音频文件
    saved_segments = len(state.audio_list.get(current_stage.step.audio, []))
    file_name = f"{current_stage.step.audio.rsplit('.', 1)[0]}_{saved_segments}.wav"
    file_path = os.path.join(CACHE_PATH, data.id, file_name)
    if saved_segments == 0:
        state.audio_list[current_stage.step.audio] = []
    state.audio_list[current_stage.step.audio].append(file_path)

    save_thread = threading.Thread(target=save_audio_data, args=(data.id, file_path, audio, data.sample_rate))
    save_thread.start()
    # asr
    text = generate(audio, data.id, dtype=data.dtype, sample_rate=data.sample_rate, is_final=data.is_final)

    logger.info(f"asr_streaming: {text}")
    return Response(data={"text": text})


@router.get("/play_streaming/{audio}")
async def stream_audio(audio: str):
    """
    get /api/v1/audio/play_streaming/{audio}
    --------------------------------------------------

    向客户端输出音频流。目前用于输出AI 助理的提前录制的音频。

    参数:
    :::::::::::::::
    - **audio**: `str` 音频文件名称，来自会话流程定义文件。

    返回:
    ::::::::::::::::
    - **StreamingResponse**: 音频流响应，为`fastapi`的`StreamingResponse`对象。
    """
    audio_path = os.path.join(get_root_path(), "assets/chat_question", audio)
    if not os.path.exists(audio_path):
        return {"error": "Audio file not found"}

    def iterfile():
        with open(audio_path, mode="rb") as file:
            while chunk := file.read(1024):
                yield chunk

    return StreamingResponse(iterfile(), media_type="audio/mpeg")
