import base64
import logging
import os
import threading
import time

import cv2
import numpy as np
import requests

from multimodal_chat.gradio_demo.constants import (
    BACKEND_URL_END_CHAT,
    BACKEND_URL_END_STEP,
    BACKEND_URL_FINAL_VIDEO_STREAMING,
    BACKEND_URL_GET_CHAT_STATE,
    BACKEND_URL_GET_FRAME_NUMBER,
    BACKEND_URL_GET_STRUCTURED_DATA,
    BACKEND_URL_SAVE_FRAME,
    BACKEND_URL_START_STEP,
    SUBTITLE_POS_MIDDLE,
    VIDEO_TEMP_PATH,
    WAIT_USER_SPEAK_TIME,
)
from multimodal_chat.gradio_demo.utils import TimedString, is_punctuation, obj_to_queue


logger = logging.getLogger(__name__)


# 聊天机器人，可以保存聊天记录，并提供回复。
class ChatBot:
    def __init__(self, stage=None, speaker=None, state=None):
        self.id = None
        self.speaker = speaker
        self.stage = stage
        self.state = state
        self.subtitle = None
        self.subtitle_timestamps = None

        self.is_recording = False

        # assistant讲话时的状态
        self.question_generator = None
        self.chat_history = []
        self.current_message = TimedString(5)
        self.audio = None
        self.speak_start_time = None
        self.temp_message = None, None, None  # msg, timestamp, is_finish
        self.last_message_time = None

        # user说话时的状态
        self.user_speech_state = "waiting"  # waiting, speaking, go_end

        # 视频帧元数据
        self.timestamps = []

        self.structured_data = None
        self.video_streaming_url = None

        self.deal_data_step_code = -1
        self.deal_data_step = {  # 0:上传数据；1:合成音轨；2:处理元数据；3:生成视频；4:视频音轨合成；5:提取结构化数据; 6:语音情感分析
            0: "正在上传数据...",
            1: "正在合成音轨...",
            2: "正在处理元数据...",
            3: "正在生成视频...",
            4: "正在视频音轨合成...",
            5: "正在提取结构化数据...",
            6: "正在进行语音情感分析...",
            99: "正在获取结果...",
        }
        self.backend_state_mapping = {
            "merging_file": 1,
            "update_chat_meta": 2,
            "recreate_video": 3,
            "generate_video": 4,
            "extract_structured_data": 5,
            "voice_sentiment_analysis": 6,
            "completed": 98,
        }
        self.last_deal_data_step_code = -1
        self.deal_data_start_time = None
        self.last_get_state_time = time.time()

    # 随着视频每帧调用
    def process(self):
        if self.speaker == "assistant":
            if self.state == "waiting":
                print(f"BACKEND_URL_START_CHAT: {BACKEND_URL_START_STEP}, id: {self.id}")
                response = requests.get(os.path.join(BACKEND_URL_START_STEP, self.id)).json()
                if response["code"] == 0:
                    self.speaker = response["data"]["speaker"]
                    self.stage = response["data"]["stage"]
                    self.state = "speaking"
                    self.subtitle = response["data"]["video_subtitle"]
                    self.subtitle_timestamps = response["data"]["video_subtitle_timestamps"]
                    self.audio = response["data"]["audio"]
                else:
                    logger.error(f"获取流程信息失败：{response['message']}")
                    raise Exception(response["message"])
                self.question_generator = self.generate_subtitle()
                self.speak_start_time = time.time()
                self.chat_history.append({"role": self.speaker, "content": ""})
                self.state = "speaking"
            elif self.state == "speaking":
                if self.temp_message[2] is None:
                    self.temp_message = next(self.question_generator)
                    self.last_message_time = time.time()
                if (
                    self.temp_message[2] is False
                    and (time.time() - self.speak_start_time) * 1000 > self.temp_message[1][0]
                ):
                    self.last_message_time = time.time()
                    self.current_message.add_char(self.temp_message[0])
                    self.chat_history[-1]["content"] += self.temp_message[0]
                    self.temp_message = None, None, None
                elif self.temp_message[2]:  # and time.time() - self.last_message_time > 2:
                    response = requests.get(os.path.join(BACKEND_URL_END_STEP, self.id)).json()
                    if response["code"] == 0:
                        self.speaker = response["data"]["speaker"]
                        self.stage = response["data"]["stage"]
                        self.state = "" if self.stage == "finished" else "waiting"
                    else:
                        logger.error(f"结束流程失败：{response['message']}")
                        raise Exception(response["message"])
                    self.question_generator = None
                    self.temp_message = None, None, None
                    self.current_message.clear()
                    self.audio = None
                    self.speak_start_time = None
                    self.last_message_time = None
        elif self.speaker == "user":
            if self.state == "waiting":
                response = requests.get(os.path.join(BACKEND_URL_START_STEP, self.id)).json()
                if response["code"] == 0:
                    self.speaker = response["data"]["speaker"]
                    self.stage = response["data"]["stage"]
                    self.state = "speaking"
                else:
                    logger.error(f"获取流程信息失败：{response['message']}")
                    raise Exception(response["message"])
                self.speak_start_time = time.time()
                self.last_message_time = self.speak_start_time
                self.chat_history.append({"role": self.speaker, "content": ""})
                self.user_speech_state = "speaking"
            elif self.state == "speaking":
                # 判断何时结束
                if time.time() - self.last_message_time > WAIT_USER_SPEAK_TIME:
                    self.speak_start_time = None
                    self.last_message_time = None
                    self.user_speech_state = "go_end"
                    response = requests.get(os.path.join(BACKEND_URL_END_STEP, self.id)).json()
                    if response["code"] == 0:
                        self.speaker = response["data"]["speaker"]
                        self.stage = response["data"]["stage"]
                        self.state = "" if self.stage == "finished" else "waiting"
                    else:
                        logger.error(f"结束流程失败：{response['message']}")
                        raise Exception(response["message"])
        elif (
            self.stage == self.FINISHED.stage
            and self.speaker == self.FINISHED.speaker
            and self.state == self.FINISHED.state
        ):
            self.is_recording = False

            def upload_frames():
                # 上传文件
                response = requests.get(os.path.join(BACKEND_URL_GET_FRAME_NUMBER, self.id)).json()
                if response["code"] == 0:
                    frame_number = response["data"]["frame_number"]
                for i in range(frame_number, len(self.timestamps)):
                    frame_number, timestamp = self.timestamps[i]["frame_number"], self.timestamps[i]["timestamp"]
                    file_path = os.path.join(VIDEO_TEMP_PATH, self.id, f"frame_{frame_number:05d}.jpg")
                    # 读取图像并转换为Base64编码
                    with open(file_path, "rb") as image_file:
                        image_data = image_file.read()
                        base64_image = base64.b64encode(image_data).decode("utf-8")
                    # 发送Base64编码的图像数据到FastAPI后台
                    response = requests.post(
                        BACKEND_URL_SAVE_FRAME, json={"id": self.id, "timestamp": timestamp, "frame": base64_image}
                    ).json()
                    if response["code"] != 0:
                        logger.error(f"保存视频帧失败：{response['message']}")
                        raise Exception(response["message"])
                self.deal_data_step_code = 99

            self.deal_data_start_time = time.time()
            threading.Thread(target=upload_frames).start()
            self.deal_data_step_code = 0
            self.stage = self.BACKEND_PROCESSING.stage
        elif (
            self.stage == self.BACKEND_PROCESSING.stage
            and self.speaker == self.BACKEND_PROCESSING.speaker
            and self.state == self.BACKEND_PROCESSING.state
        ):
            if self.deal_data_step_code == 0:
                self.current_message.clear()
                self.current_message.add_char(
                    f"{self.deal_data_step[self.deal_data_step_code]}{(time.time() - self.deal_data_start_time):.2f}"
                )
                self.current_message.font_size = 72
                self.current_message.pos = SUBTITLE_POS_MIDDLE
            elif self.deal_data_step_code == 99:
                # 调用后台end_chat
                response = requests.get(os.path.join(BACKEND_URL_END_CHAT, self.id)).json()
                if response["code"] == 0:
                    self.deal_data_step_code = self.backend_state_mapping[response["data"]["status"]]
            else:
                # 查询后台数据处理状态
                if time.time() - self.last_get_state_time > 1:
                    response = requests.get(os.path.join(BACKEND_URL_GET_CHAT_STATE, self.id)).json()
                    if response["code"] == 0:
                        status = response["data"]["status"]
                        if status in self.backend_state_mapping.keys():
                            self.deal_data_step_code = self.backend_state_mapping[status]
                            if self.deal_data_step_code == 98:
                                self.stage = self.COMPLETED.stage
                                # 获取结构化数据
                                response = requests.get(os.path.join(BACKEND_URL_GET_STRUCTURED_DATA, self.id)).json()
                                if response["code"] == 0:
                                    self.structured_data = response["data"]["structured_data"]
                                self.video_streaming_url = os.path.join(BACKEND_URL_FINAL_VIDEO_STREAMING, self.id)
                    self.last_get_state_time = time.time()
                if self.deal_data_step_code != 98:
                    if self.deal_data_step_code != self.last_deal_data_step_code:
                        self.deal_data_start_time = time.time()
                    self.current_message.clear()
                    self.current_message.add_char(
                        f"{self.deal_data_step[self.deal_data_step_code]}{(time.time() - self.deal_data_start_time):.2f}"
                    )
                    self.current_message.font_size = 72
                    self.current_message.pos = SUBTITLE_POS_MIDDLE
                    self.last_deal_data_step_code = self.deal_data_step_code
        elif (
            self.stage == self.COMPLETED.stage
            and self.speaker == self.COMPLETED.speaker
            and self.state == self.COMPLETED.state
        ):
            self.current_message.clear()
            self.current_message.add_char("数据处理完成，请查看结果页！")
            self.current_message.font_size = 72
            self.current_message.pos = SUBTITLE_POS_MIDDLE
        return self.current_message

    def listen(self, message):
        # 这里接收用户语音输入的asr文字，
        if len(message) > 0:
            self.current_message.add_char(message)
            self.last_message_time = time.time()
            if self.chat_history[-1]["role"] == "assistant":
                self.chat_history[-2]["content"] += message
            else:
                self.chat_history[-1]["content"] += message

    def init(self):
        self.ASSISTANT_SPEAK_DESCRIPTION = ChatBot("description", "assistant", "speaking")
        self.ASSISTANT_SPEAK_QUESTION = ChatBot("fixed_question", "assistant", "speaking")
        self.ASSISTANT_SPEAK_LLM = ChatBot("llm", "assistant", "speaking")
        self.ASSISTANT_SPEAK_COMPLETE = ChatBot("complete", "assistant", "speaking")
        self.FINISHED = ChatBot("finished", "", "")
        self.BACKEND_PROCESSING = ChatBot("backend_processing", "", "")
        self.COMPLETED = ChatBot("completed", "", "")

    def generate_subtitle(self):
        texts, timestamps = obj_to_queue(self.subtitle), obj_to_queue(self.subtitle_timestamps)

        def speak_char_gen():
            while not timestamps.empty():
                char = texts.get()
                if is_punctuation(char):
                    char = char + texts.get()
                yield char, timestamps.get(), False
            yield None, None, True

        return speak_char_gen()

    def save_frame(self, id, frame, gen_time):
        frame = frame.resize((frame.size[0] // 2, frame.size[1] // 2))
        frame = np.array(frame)
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        # 先保存到本地，然后再上传到服务器
        def save_frame_to_disk(id: str, file_name: str, frame: np.ndarray):
            cv2.imwrite(os.path.join(VIDEO_TEMP_PATH, id, file_name), frame)

        self.timestamps.append({"frame_number": len(self.timestamps) + 1, "timestamp": gen_time})
        file_name = f"frame_{len(self.timestamps):05d}.jpg"
        save_thread = threading.Thread(target=save_frame_to_disk, args=(id, file_name, frame))
        save_thread.start()

    def __eq__(self, other):
        return isinstance(other, ChatBot) and (self.stage, self.speaker, self.state) == (
            other.stage,
            other.speaker,
            other.state,
        )

    def __str__(self):
        return f"Stage: {self.stage}, Speaker: {self.speaker}, State: {self.state}"

    def __deepcopy__(self, memo):
        # 创建新对象
        new_obj = type(self)()
        memo[id(self)] = new_obj  # 防止循环引用

        setattr(new_obj, "stage", self.stage)
        setattr(new_obj, "speaker", self.speaker)
        setattr(new_obj, "state", self.state)
        return new_obj

    def __hash__(self):
        return hash((self.stage, self.speaker, self.state))
