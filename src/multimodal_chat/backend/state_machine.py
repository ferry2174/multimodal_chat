import json
import logging
import os
import time
from typing import Any, Dict, List, Optional, Union

from pydantic import Field

from multimodal_chat import CACHE_PATH
from multimodal_chat.backend.constants import (
    DEAL_DATA_STATUS_COMPLETED,
    DEAL_DATA_STATUS_EXTRACT_STRUCTURED_DATA,
    DEAL_DATA_STATUS_GENERATE_VIDEO,
    DEAL_DATA_STATUS_MERGING_FILE,
    DEAL_DATA_STATUS_RECREATE_VIDEO,
    DEAL_DATA_STATUS_UPDATE_CHAT_META,
    DEAL_DATA_STATUS_VOICE_SENTIMENT_ANALYSIS,
    DEAL_DATA_STATUS_WAITING,
    DEAL_DATA_STATUS_WAITING_DEAL_DATA,
    DIR_NAME_FRAME,
    FILE_NAME_CHAT_META,
    FILE_NAME_STRUCTURED_DATA,
    FILE_NAME_VIDEO_TIMESTAMPS,
    ROLE_ASSISTANT,
    ROLE_USER,
    STAGE_FINISHED,
    STEP_TYPE_FACE_REC,
    STEP_TYPE_SPEECH,
)
from multimodal_chat.backend.data_pocess import (
    generate_video,
    get_structured_data,
    merge_wav_files,
    recreate_video_with_subtitles,
    update_chat_meta,
    user_audios_analysis,
)
from multimodal_chat.backend.models import (
    BaseModel,
    ChatState,
    FacerecChatState,
    SpeechChatState,
    StepNotEnd,
    StepNotStarted,
)


logger = logging.getLogger(__name__)

class Speech(BaseModel):
    speaker: str
    audio: str
    text: Optional[str] = None
    text_asr: Optional[str] = None
    timestamp: Optional[list] = None

class FaceRec(BaseModel):
    no_person_audio: str
    check_fail_audio: str

class OneStep(BaseModel):
    type: str
    index: int
    start_time: float
    end_time: Optional[float] = None
    step: Union[BaseModel, Speech, FaceRec]

class ChatMeta(BaseModel):
    owner: str
    name: str
    version: str
    id: str
    start_time: float
    end_time: Optional[float] = None
    stages: Optional[Dict[str, List[OneStep]]] = {}

class StateMachine(BaseModel):
    id: str
    chat_meta: ChatMeta
    structured_data: Optional[Dict[str, Any]] = None

    frame_timestamps: List[Dict]
    audio_list: Dict[str, List[str]]

    flow_meta: dict
    stage_order: List[str]
    question_num_plan: Dict[str, int]
    only_assistant_speak_stage: List[str]

    chat_status: str = DEAL_DATA_STATUS_WAITING

    # 主状态流转逻辑
    def start_step(self) -> ChatState:
        stage_state = self.chat_meta.stages
        # 判断当前处于哪个stage
        current_stage = self.stage_order[0 if len(stage_state) == 0 else len(stage_state) - 1]
        # 首次进入初始化
        if len(stage_state) == 0:
            stage_state[current_stage] = []
        # 上一个Step必须已经结束
        if len(stage_state.get(current_stage, [])) > 0 and stage_state[current_stage][-1].end_time is None:
            raise StepNotEnd()

        current_stage_config = self.flow_meta[current_stage]
        current_stage_type = current_stage_config[0]["type"]

        # 判断下一个stage是什么
        # 当只有ai讲话的阶段
        if (
            # 对话阶段，且只有ai讲话阶段，配置对话已经结束了
            current_stage_type == STEP_TYPE_SPEECH and current_stage in self.only_assistant_speak_stage \
            and len(stage_state.get(current_stage, [])) == len(current_stage_config) or \
            # 对话阶段，且人机对话阶段，配置问答都结束了
            (current_stage_type == STEP_TYPE_SPEECH and current_stage not in self.only_assistant_speak_stage \
            and len(stage_state.get(current_stage, [])) // 2 == self.question_num_plan[current_stage]) or \
            # 非对话阶段，且配置的step已经结束
            (current_stage_type != STEP_TYPE_SPEECH and len(stage_state.get(current_stage, [])) == len(current_stage_config))
        ):
            next_stage = self.stage_order[self.stage_order.index(current_stage) + 1]
            stage_state[next_stage] = []
        else:
            next_stage = current_stage

        # 判断下一个speaker
        next_stage_type = self.flow_meta[next_stage][0]["type"]
        if next_stage_type != STEP_TYPE_SPEECH:
            next_speaker = None
        elif next_stage in self.only_assistant_speak_stage or \
            len(stage_state.get(next_stage, [])) % 2 == 0:
            next_speaker = ROLE_ASSISTANT
        else:
            next_speaker = ROLE_USER

        # 提取配置信息。 优化：提炼一个meta_util， 用工厂方法
        if next_stage_type == STEP_TYPE_FACE_REC:
            meta = self.flow_meta[next_stage][len(stage_state[next_stage])]
            step = FaceRec(no_person_audio=meta["no_person_audio"], check_fail_audio=meta["check_fail_audio"])
        elif next_stage_type == STEP_TYPE_SPEECH:
            if next_stage in self.only_assistant_speak_stage:
                meta = self.flow_meta[next_stage][len(stage_state[next_stage])]
                text, text_asr, timestamp, audio = meta["text"], meta["text_asr"], meta["timestamp"], meta["audio"]
            elif next_speaker == ROLE_ASSISTANT:
                meta_stage = self.flow_meta.get(next_stage, [])
                if len(meta_stage) == 0:
                    # TODO 这是一个llm生成问题环节，暂时不做处理
                    pass
                else:
                    meta = self.flow_meta[next_stage][len(stage_state[next_stage]) // 2]
                    text, text_asr, timestamp, audio = meta["text"], meta["text_asr"], meta["timestamp"], meta["audio"]
            else: # next_speaker == ROLE_USER
                text, text_asr, timestamp = None, None, None
                audio = f"{next_stage}_answer_{len(stage_state[next_stage]) // 2 + 1}.wav"
            step = Speech(speaker=next_speaker, audio=audio, text=text, text_asr=text_asr, timestamp=timestamp)
        else:
            raise ValueError("Invalid step type")
        # 添加元数据
        one_step = OneStep(
            type=next_stage_type,
            index=len(stage_state[next_stage]) + 1,
            start_time=time.time(),
            step=step,
        )
        stage_state[next_stage].append(one_step)

        return get_response(self.id, next_stage, one_step)

    def end_step(self) -> ChatState:
        stage_state = self.chat_meta.stages
        # 判断当前处于哪个stage
        if (
            len(stage_state) == 0
            or len(stage_state[self.stage_order[len(stage_state) - 1]]) == 0
            or stage_state[self.stage_order[len(stage_state) - 1]][-1].end_time is not None
        ):
            raise StepNotStarted()
        else:
            stage_state[self.stage_order[len(stage_state) - 1]][-1].end_time = time.time()
        current_stage = self.stage_order[len(stage_state) - 1]
        current_stage_type = self.flow_meta[current_stage][0]["type"]
        is_last_stage = len(stage_state) == len(self.stage_order)

        # 只需要计算结束结果即可
        if is_last_stage and current_stage_type == STEP_TYPE_SPEECH and current_stage in self.only_assistant_speak_stage \
            and len(stage_state[current_stage]) == self.question_num_plan[current_stage]:
            next_stage = STAGE_FINISHED
        elif is_last_stage and current_stage_type == STEP_TYPE_SPEECH and current_stage not in self.only_assistant_speak_stage \
            and len(stage_state[current_stage]) == self.question_num_plan[current_stage] * 2:
            next_stage = STAGE_FINISHED
        elif is_last_stage and current_stage_type != STEP_TYPE_SPEECH and len(stage_state[current_stage]) == len(self.flow_meta[current_stage]):
            next_stage = STAGE_FINISHED
        else:
            next_stage = None

        if next_stage == STAGE_FINISHED:
            self.chat_meta.end_time = time.time()
            self.chat_status = DEAL_DATA_STATUS_WAITING_DEAL_DATA
        return ChatState(id=self.id, stage=next_stage)

    def save_state(self) -> None:
        with open(os.path.join(CACHE_PATH, self.id, FILE_NAME_CHAT_META), "w") as file:
            json.dump(self.chat_meta.model_dump(), file, ensure_ascii=False, indent=4)
        with open(os.path.join(CACHE_PATH, self.id, DIR_NAME_FRAME, FILE_NAME_VIDEO_TIMESTAMPS), "w") as file:
            json.dump(self.frame_timestamps, file, ensure_ascii=False, indent=4)

    def deal_data(self):
        # 合并音频文件
        logger.info(f"merge wav files for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_MERGING_FILE
        merge_wav_files(os.path.join(CACHE_PATH, self.id))
        # 去掉非speech类型节点
        speech_stages = self.question_num_plan.keys()
        # 处理元数据
        logger.info(f"update chat meta for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_UPDATE_CHAT_META
        stages = [stage for stage in speech_stages if stage not in self.only_assistant_speak_stage]
        update_chat_meta(self.id, stages)
        # 生成视频
        logger.info(f"recreate video for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_RECREATE_VIDEO
        recreate_video_with_subtitles(self.id, speech_stages)
        # 视频音轨合成
        logger.info(f"generate video for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_GENERATE_VIDEO
        generate_video(self.id, speech_stages, self.flow_meta)
        # 提取结构化数据
        logger.info(f"extract structured data for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_EXTRACT_STRUCTURED_DATA
        stages = [stage for stage in speech_stages if stage not in self.only_assistant_speak_stage]
        self.structured_data = get_structured_data(self.id, stages)
        # 语音情感识别
        logger.info(f"voice sentiment analysis for chat {self.id}")
        self.chat_status = DEAL_DATA_STATUS_VOICE_SENTIMENT_ANALYSIS
        self.structured_data["audio_emotion"] = user_audios_analysis(self.id, stages, self.flow_meta)
        with open(os.path.join(CACHE_PATH, self.id, FILE_NAME_STRUCTURED_DATA), "w", encoding="utf-8") as f:
            json.dump(self.structured_data, f, ensure_ascii=False, indent=4)
        logger.info(f"chat {self.id} deal data completed")
        self.chat_status = DEAL_DATA_STATUS_COMPLETED
        del cache[self.id]


class Cache(BaseModel):
    data: Dict[str, StateMachine] = Field(default_factory=dict)

    def __getitem__(self, key: str) -> StateMachine:
        return self.data[key]

    def __setitem__(self, key: str, value: StateMachine) -> None:
        self.data[key] = value

    def __delitem__(self, key: str) -> None:
        del self.data[key]

    def __iter__(self):
        return iter(self.data)

    def __len__(self):
        return len(self.data)

    def keys(self):
        return self.data.keys()

    def values(self):
        return self.data.values()

    def items(self):
        return self.data.items()

    def get(self, key: str, default: Optional[Any] = None) -> Optional[StateMachine]:
        return self.data.get(key, default)

STAGE_TYPE_MAPPING = {
    STEP_TYPE_FACE_REC: FacerecChatState,
    STEP_TYPE_SPEECH: SpeechChatState
}

def get_response(chat_id, stage, step_info: OneStep):
    if step_info.type not in STAGE_TYPE_MAPPING:
        raise ValueError(f"Invalid stage: {step_info.type}")
    return STAGE_TYPE_MAPPING[step_info.type].from_stepinfo(chat_id, stage, step_info)

cache = Cache()
