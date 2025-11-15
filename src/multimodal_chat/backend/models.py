from typing import List, Optional, Union

from pydantic import BaseModel as PydanticBaseModel

from multimodal_chat.backend.constants import EXCEPTION_STEP_NOT_END, EXCEPTION_STEP_NOT_STARTED


class BaseModel(PydanticBaseModel):
    """
    class BaseModel::PydanticBaseModel
    ----------------------------------------

    所有参数和返回值的基类，用于配置可使用任意类型
    """

    class Config:
        arbitrary_types_allowed = True


class Response(BaseModel):
    """
    class Response::BaseModel
    ---------------------------------

    所有api服务返回值的类型或基类

    属性：
    :::::::::::::
    - **message**: 返回信息
    - **code**: 返回码，0表示成功，其他表示失败
    - **data**: 返回数据
    """
    message: str = "OK"
    code: int = 0
    data: dict = {}

class ChatState(BaseModel):
    """
    class ChatState::BaseModel
    --------------------------------------

    会话状态，用于会话流程驱动接口的返回值

    属性：
    :::::::::::::::
    - **id**: 会话ID
    - **stage**: 阶段
    - **type**: 节点类型
    """

    id: str  # 会话ID
    type: Optional[str] = None # step类型
    stage: Optional[str] = None  # 阶段

    @classmethod
    def from_stepinfo(cls, chat_id, stage, step_info: dict):
        return cls(id=chat_id, type=step_info.type, stage=stage)

class SpeechChatState(ChatState):
    """
    class SpeechChatState::ChatState
    --------------------------------------

    Speech类型节点的会话返回值

    属性：
    :::::::::::::::
    - **speaker**: 说话人 assistant/user
    - **video_subtitle**: 视频字幕
    - **video_subtitle_timestamps**: 视频字幕时间戳
    - **audio**: 音频文件
    """
    speaker: Optional[str] = None  # 说话人 assistant/user
    video_subtitle: Optional[str] = None
    video_subtitle_timestamps: Optional[List[List[int]]] = []
    audio: Optional[str] = None

    @classmethod
    def from_stepinfo(cls, chat_id, stage, step_info: dict):
        instance = super().from_stepinfo(chat_id, stage, step_info)
        instance.speaker = step_info.step.speaker
        instance.video_subtitle = step_info.step.text_asr
        instance.video_subtitle_timestamps = step_info.step.timestamp
        instance.audio = step_info.step.audio
        return instance

class FacerecChatState(ChatState):
    """
    class FacerecChatState::ChatState
    --------------------------------------

    face_rec类型节点的会话返回值

    属性：
    :::::::::::::::
    - **no_person_audio**: 当画面中没有人像时播放的音频
    - **check_fail_audio**: 当人脸检查失败时播放的音频
    """
    no_person_audio: Optional[str] = None
    check_fail_audio: Optional[str] = None

    @classmethod
    def from_stepinfo(cls, chat_id, stage, step_info: dict):
        instance = super().from_stepinfo(chat_id, stage, step_info)
        instance.no_person_audio = step_info.step.no_person_audio
        instance.check_fail_audio = step_info.step.check_fail_audio
        return instance

class ChatResponse(Response):
    """
    class ChatResponse::Response
    ----------------------------------

    会话响应，用于会话流程驱动接口的返回值，这是一个容器类，指定了data的类型为ChatState

    属性：
    ::::::::::::::
    - **data**: 会话返回数据，类型为`ChatState`
    """

    data: Union[ChatState, SpeechChatState, FacerecChatState]


class StepNotEnd(Exception):
    """
    class StepNotEnd::Exception
    --------------------------------------

    上一个步骤还没结束异常，用于开启一个新会话时的检查项

    属性：
    ::::::::::::::::
    - **errors**: 异常信息
    - **code**: 异常码，固定为1
    """

    def __init__(self, message="The previous conversation hasn't ended yet!"):
        super().__init__(message)
        self.errors = message
        self.code = EXCEPTION_STEP_NOT_END


class StepNotStarted(Exception):
    """
    class NotStartedStep::Exception
    -----------------------------------------

    步骤还没开始异常，用于对一个对话阶段做操作时的检查项

    属性：
    ::::::::::::::::
    - **errors**: 异常信息
    - **code**: 异常码，固定为2
    """

    def __init__(self, message="There are no conversations that have already started!"):
        super().__init__(message)
        self.errors = message
        self.code = EXCEPTION_STEP_NOT_STARTED
