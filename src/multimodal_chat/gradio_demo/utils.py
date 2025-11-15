import json
import logging
import os
import queue
import string
import time
import unicodedata

from multimodal_chat.gradio_demo.constants import FILE_FONT_STKAITI, SUBTITLE_POS_BOTTOM


logger = logging.getLogger(__name__)


def is_punctuation(char):
    # 英文标点符号
    if char in string.punctuation:
        return True
    # 中文标点符号
    if unicodedata.category(char).startswith("P"):
        return True
    return False


def obj_to_queue(obj):
    q = queue.Queue()
    for o in obj:
        q.put(o)
    return q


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


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)
