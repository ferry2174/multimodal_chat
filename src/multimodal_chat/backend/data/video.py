import base64
import io
import logging
import os
import time
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from PIL import Image

from multimodal_chat import CACHE_PATH
from multimodal_chat.backend.constants import (
    API_VERSION_PREFIX_V1,
    DIR_NAME_FRAME,
    EXCEPTION_FACEREC_NO_FACE,
    EXCEPTION_FACEREC_TOO_MANY_FACES,
    EXCEPTION_OBJECT_NOT_FOUND,
    FILE_NAME_FINAL_VIDEO,
)
from multimodal_chat.backend.models import BaseModel, Response
from multimodal_chat.backend.state_machine import cache
from multimodal_chat.model.face_detction import face_detection as face_detect


logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{API_VERSION_PREFIX_V1}/video")


class VideoFrameRequest(BaseModel):
    """
    class VideoFrameRequest::BaseModel
    ------------------------------------------

    用于客户端保存视频帧接口的请求参数模型。

    属性:
    :::::::::::::::::
    - **id**: `str`, 会话的唯一标识符。
    - **timestamp**: `float`, 视频帧的时间戳。
    - **frame**: `list`, 视频帧数据，后面需翻译成numpy array进行保存。
    - **width**: `int`, 视频帧宽度。
    - **height**: `int`, 视频帧高度。如果来的是错误数据，生成黑屏图片代替。
    """

    id: str
    timestamp: Optional[float] = None
    frame: str  # 以Base64编码上传
    width: Optional[int] = 640
    height: Optional[int] = 480


def save_frame(id: str, file_name: str, frame: np.ndarray):
    cv2.imwrite(os.path.join(CACHE_PATH, id, DIR_NAME_FRAME, file_name), frame)
    logger.info(f"Frame saved to {file_name}")


@router.post("/save_frame")
async def save_video_frame(data: VideoFrameRequest) -> Response:
    """
    post /api/v1/video/save_frame
    -------------------------------------

    用于客户端保存视频帧接口。

    参数:
    :::::::::::::::
    - **data**: 参见`VideoFrameRequest`类定义, 视频帧请求参数。

    返回:
    ::::::::::::::
    - **Response**: 参见`Response`类定义。
    """
    try:
        meta = cache[data.id].frame_timestamps
        frame_number = len(meta) + 1
        meta.append({"frame_number": frame_number, "timestamp": data.timestamp or time.time()})
        file_name = f"frame_{len(meta):05d}.jpg"
        # 生成保存路径
        save_path = os.path.join(CACHE_PATH, data.id, DIR_NAME_FRAME, file_name)
        # 解码Base64编码的图像数据
        frame_data = base64.b64decode(data.frame)
        if frame_data == b"":
            # 创建黑色图片
            if data.width == 0 or data.height == 0:
                data.width, data.height = 640, 480
            black_image = Image.new("RGB", (data.width, data.height), "black")
            black_image.save(save_path, "JPEG")
            return Response(code=500, message="Invalid frame data, using black frame instead")
        image = Image.open(io.BytesIO(frame_data))
        image = image.transpose(Image.FLIP_LEFT_RIGHT)
        # 保存图像为.jpg格式
        image.save(save_path, "JPEG")
        meta[-1]["face_detection"]= face_detect(image)
        return Response()
    except Exception as e:
        return Response(code=500, message=str(e))


@router.get("/get_frame_number/{id}")
async def get_frame_number(id: str) -> Response:
    """
    get /api/v1/video/get_frame_number/{id}
    -----------------------------------------------

    用于查询已上传视频帧数量。如果用户与AI助手交流结束后，才批量上传视频帧，此接口可以查询上传进度。

    参数:
    ::::::::::::::
    - **id**: `str` 会话的唯一标识符。

    返回:
    ::::::::::::::::
    - **Response**: 参见`Response`类定义。
      1. 如果会话不存在，返回`404`状态码和错误信息。
      2. 正常情况返回值格式：
    ```
    data={"frame_number": {int}}
    ```
    """
    state_machine = cache.get(id, None)
    if state_machine is None:
        return Response(code=404, message=f"Chat id not found: {id}")
    else:
        return Response(data={"frame_number": len(cache[id].frame_timestamps)})


@router.get("/streaming/{id}")
async def video_stream(id: str):
    """
    get /api/v1/video/streaming/{id}
    ---------------------------------------

    获取最终视频流接口。

    参数:
    :::::::::::::
    - **id**: `str` 会话的唯一标识符。

    返回:
    ::::::::::::
    - **StreamingResponse**: 视频流响应，为`fastapi`的`StreamingResponse`对象。
    """
    video_path = os.path.join(CACHE_PATH, id, FILE_NAME_FINAL_VIDEO)

    def iterfile(path):
        with open(path, mode="rb") as file_like:
            yield from file_like

    return StreamingResponse(iterfile(video_path), media_type="video/mp4")

@router.get("/face_detection/{id}")
def face_detection(id: str):
    """
    get /api/v1/video/face_detection/{id}
    ---------------------------------------

    人脸检测接口。

    参数:
    :::::::::::::
    - **id**: `str` 会话的唯一标识符。

    返回:
    ::::::::::::
    - **Response**: 人脸识别结果，data字段格式为:{"face_pos": [x1, y1, x2, y2]}, x1,y1为人脸左上角坐标，x2,y2为人脸右下角坐标。
    """
    state_machine = cache.get(id, None)
    detect_result = state_machine.frame_timestamps[-1]["face_detection"]
    scores = detect_result["scores"]
    if state_machine is None:
        return Response(code=EXCEPTION_OBJECT_NOT_FOUND, message=f"Chat id not found: {id}")
    elif len(scores) == 0 or (len(scores) == 1 and scores[0]) < 0.5:
        return Response(code=EXCEPTION_FACEREC_NO_FACE, message="Face not detected")
    elif len(scores) > 1:
        return Response(code=EXCEPTION_FACEREC_TOO_MANY_FACES, message="Too many faces detected")
    else:
        return Response(code=0, message="OK", data={"face_pos": detect_result["boxes"][0], "keypoints": detect_result["keypoints"][0]})
