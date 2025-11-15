import logging

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from multimodal_chat.gradio_demo.constants import (
    SUBTITLE_POS_BOTTOM,
    SUBTITLE_POS_MIDDLE,
    SUBTITLE_POS_TOP,
    SUBTITLE_POS_TOP_LEFT,
)


logger = logging.getLogger(__name__)


class VideoController:
    def _get_position(self, pos, frame):
        if pos == SUBTITLE_POS_TOP:
            position = (frame.size[0] // 2, 50)
        elif pos == SUBTITLE_POS_BOTTOM:
            position = (frame.size[0] // 2, frame.size[1] - 50)
        elif pos == SUBTITLE_POS_TOP_LEFT:
            position = (50, 50)
        elif pos == SUBTITLE_POS_MIDDLE:
            position = (frame.size[0] // 2, frame.size[1] // 2)
        return position

    def print_subtitle(self, frame, timed_string, chatbot=None):
        if isinstance(timed_string, str):
            raise TypeError("When printing subtitle, a TimedString object expected.")
        font = ImageFont.truetype(timed_string.font_path, timed_string.font_size)
        if type(frame) is np.ndarray:
            frame = Image.fromarray(frame)
        draw = ImageDraw.Draw(frame)

        # 写字幕
        position = self._get_position(timed_string.pos, frame)
        text_size = draw.textbbox((0, 0), str(timed_string), font=font)
        text_width = text_size[2] - text_size[0]
        text_height = text_size[3] - text_size[1]
        text_x = (frame.size[0] - text_width) // 2
        text_y = position[1]
        # 创建白色矩形背景
        bg_x1 = text_x - 10
        bg_y1 = text_y - text_height - 10
        bg_x2 = text_x + text_width + 10
        bg_y2 = text_y + 10
        draw.rectangle([bg_x1, bg_y1, bg_x2, bg_y2], fill=(255, 255, 255))
        # 在矩形区域内添加文本
        draw.text((text_x, text_y - text_height), str(timed_string), font=font, fill=(0, 0, 0))

        # 画提示圆圈
        if chatbot is not None:
            # 计算圆心位置
            x, y = 50, 50
            radius = 20
            # 绘制红色填充的圆
            if chatbot.speaker == "user" and chatbot.state == "speaking":
                color = (0, 255, 0)  # 绿色
            else:
                color = (255, 0, 0)  # 红色
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

        return frame

    @staticmethod
    def js_start_stream():
        return """
            function start_stream() {
                video = document.getElementById("chat_cam");
                var buttons = video.getElementsByTagName('button');
                for (var i = 0; i < buttons.length; i++) {
                    if (buttons[i].getAttribute('aria-label') == 'capture photo') {
                        buttons[i].click();
                        //buttons[i].parentElement.style.display = 'none';
                        break;
                    }
                }
            }
            """


class AudioController:
    def __init__(self):
        pass

    @staticmethod
    def js_start_stream():
        return """
            function start_audio_stream() {
                console.log("hehehehehehhehehe);
                alert("start audio stream");
                audio = document.getElementById("chat_mic_answer");
                var buttons = audio.getElementsByTagName('button');
                alert(11);
                for (var i = 0; i < buttons.length; i++) {
                    if (buttons[i].textContent.includes('停止')) {
                        buttons[i].click();
                        break;
                    }
                }
                alert(22);
                function start_stream() {
                    audio = document.getElementById("chat_mic_answer");
                    var buttons = audio.getElementsByTagName('button');
                    for (var i = 0; i < buttons.length; i++) {
                        if (buttons[i].textContent.includes('录制')) {
                            buttons[i].click();
                            clearInterval(interval);
                            break;
                        }
                    }
                }
                alert(33);
                let interval = setInterval(start_stream, 100);
            }
            """
