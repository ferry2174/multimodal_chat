import os
import time
from decimal import ROUND_HALF_UP, Decimal

from multimodal_chat import CACHE_PATH, get_root_path
from multimodal_chat.backend.constants import FILE_FONT_STKAITI, ROLE_ASSISTANT, ROLE_USER, SUBTITLE_POS_BOTTOM


def classic_round(number):
    return int(Decimal(number).to_integral_value(rounding=ROUND_HALF_UP))


class TimedString:
    def __init__(self, duration, font_size=32, pos=SUBTITLE_POS_BOTTOM, font_path=FILE_FONT_STKAITI):
        self.chars = []
        self.duration = duration
        self.font_size = font_size
        self.pos = pos
        self.font_path = font_path

    def add_char(self, char):
        expire_time = time.time() + self.duration
        if char:
            self.chars.append((char, expire_time))
        self._remove_expired_chars()

    def clear(self):
        self.chars = []

    def empty(self):
        self._remove_expired_chars()
        return len(self.chars) == 0

    def _remove_expired_chars(self):
        current_time = time.time()
        self.chars = [(char, expire_time) for char, expire_time in self.chars if expire_time > current_time]

    def __str__(self):
        self._remove_expired_chars()
        return "".join(char for char, _ in self.chars)


def load_content(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def get_audio_dirname(flow_meta, id, stage, speaker):
    path_in_system = os.path.join(get_root_path(), "assets/chat_question")
    path_in_storage = os.path.join(CACHE_PATH, id)

    if speaker == ROLE_USER:
        return path_in_storage

    if speaker == ROLE_ASSISTANT and (
        stage in flow_meta.get("only_assistant_speak_stage", []) or flow_meta.get(stage)
    ):
        return path_in_system

    return path_in_storage
