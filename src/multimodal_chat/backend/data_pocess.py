import json
import logging
import math
import os
import re
import shutil
import subprocess
import wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from multimodal_chat import CACHE_PATH
from multimodal_chat.backend.constants import (
    DIR_NAME_FRAME,
    DIR_NAME_TEMP,
    FILE_DEFAULT_SYSTEM_PROMPT,
    FILE_NAME_CHAT_META,
    FILE_NAME_CONVERSATION,
    FILE_NAME_FINAL_VIDEO,
    FILE_NAME_VIDEO_TIMESTAMPS,
    FILE_STRUCTURED_FIELD_DESCRIPTION,
    ROLE_ASSISTANT,
    ROLE_USER,
    SUBTITLE_POS_BOTTOM,
    SUBTITLE_POS_MIDDLE,
    SUBTITLE_POS_TOP,
    SUBTITLE_POS_TOP_LEFT,
)
from multimodal_chat.backend.utils import TimedString, get_audio_dirname, load_content
from multimodal_chat.model.asr_batch import generate as asr_batch_generate
from multimodal_chat.model.audio_emotion import generate as audio_emotion_generate
from multimodal_chat.model.llm import generate as llm_generate


logger = logging.getLogger(__name__)


def merge_wav_files(directory):
    # 正则表达式匹配文件名和序号
    pattern = re.compile(r"(.+?)_(\d+)\.wav")

    # 创建一个字典，按名称分组文件
    wav_files = {}
    for file in os.listdir(directory):
        if file.endswith(".wav"):
            match = pattern.match(file)
            if match:
                name = match.group(1)
                index = int(match.group(2))
                if name not in wav_files:
                    wav_files[name] = []
                wav_files[name].append((index, file))

    # 按序号合并文件
    for name, file_list in wav_files.items():
        file_list.sort()  # 按序号排序
        output_path = os.path.join(directory, f"{name}.wav")

        # 打开输出文件
        with wave.open(output_path, "wb") as output_wav:
            for idx, file in file_list:
                file_path = os.path.join(directory, file)
                with wave.open(file_path, "rb") as input_wav:
                    # 获取参数并设置到输出文件
                    if idx == 0:
                        output_wav.setparams(input_wav.getparams())

                    # 读取并写入数据
                    output_wav.writeframes(input_wav.readframes(input_wav.getnframes()))

        # 删除原文件
        for _, file in file_list:
            os.remove(os.path.join(directory, file))
        logger.info(f"已合并并删除: {output_path}")


def update_chat_meta(id, stages):
    with open(os.path.join(CACHE_PATH, id, FILE_NAME_CHAT_META), "r+", encoding="utf-8") as f:
        chat_meta = json.load(f)
        stage_state = chat_meta["stages"]
        for stage in stages:
            metadata = stage_state[stage]
            for i in range(len(metadata)):
                if metadata[i]["step"]["speaker"] == "user":
                    audio = os.path.join(CACHE_PATH, id, metadata[i]["step"]["audio"])
                    metadata[i]["step"]["text_asr"], metadata[i]["step"]["timestamp"] = asr_batch_generate(audio)
                stage_state[stage][i] = metadata[i]

        f.seek(0)
        json.dump(chat_meta, f, ensure_ascii=False, indent=4)
        f.truncate()
    logger.info(f"已更新聊天元数据: {CACHE_PATH}/{FILE_NAME_CHAT_META}")


def print_subtitle(frame, timed_string, chatbot=None):
    if isinstance(timed_string, str):
        raise TypeError("When printing subtitle, a TimedString object expected.")
    font = ImageFont.truetype(timed_string.font_path, timed_string.font_size)
    if type(frame) is np.ndarray:
        frame = Image.fromarray(frame)
    draw = ImageDraw.Draw(frame)

    def _get_position(pos, frame):
        if pos == SUBTITLE_POS_TOP:
            position = (frame.size[0] // 2, 50)
        elif pos == SUBTITLE_POS_BOTTOM:
            position = (frame.size[0] // 2, int(frame.size[1] * 0.96))
        elif pos == SUBTITLE_POS_TOP_LEFT:
            position = (50, 50)
        elif pos == SUBTITLE_POS_MIDDLE:
            position = (frame.size[0] // 2, frame.size[1] // 2)
        return position

    # 分割字幕为多行，适用于汉语
    def _wrap_text(text, font, max_width):
        lines = []
        line = ""
        for char in text:
            if draw.textbbox((0, 0), line + char, font=font)[2] <= max_width:
                line += char
            else:
                lines.append(line)
                line = char
        if line:
            lines.append(line)
        return lines

    # 写字幕
    position = _get_position(timed_string.pos, frame)
    max_width = int(frame.size[0] * 0.9)  # 最大宽度为屏幕宽度的90%

    # 分割字幕为多行
    lines = _wrap_text(str(timed_string), font, max_width)

    # 计算每行文字的高度
    text_height = (
        0
        if len(lines) == 0
        else draw.textbbox((0, 0), lines[0], font=font)[3] - draw.textbbox((0, 0), lines[0], font=font)[1]
    )

    # 计算每行文字的宽度，取最长的一行
    text_width = 0 if len(lines) == 0 else max(draw.textbbox((0, 0), line, font=font)[2] for line in lines)

    # 创建白色矩形背景
    bg_height = 0 if text_height == 0 else text_height * len(lines) + 20  # 计算背景高度，增加30像素的上下边距
    bg_x1 = (frame.size[0] - text_width) // 2 - 10  # 矩形背景左上角 x 坐标
    bg_y1 = position[1] - bg_height - 10  # 矩形背景左上角 y 坐标
    bg_x2 = bg_x1 + text_width + 20  # 矩形背景右下角 x 坐标
    bg_y2 = bg_y1 + bg_height  # 矩形背景右下角 y 坐标
    if len(lines) > 0:
        draw.rectangle([bg_x1, bg_y1, bg_x2, bg_y2], fill=(255, 255, 255))

    # 在矩形区域内添加文本
    text_y = bg_y1 + 10  # 调整文本起始 y 坐标，使得文本在背景内居中
    for line in lines:
        text_x = (frame.size[0] - draw.textbbox((0, 0), line, font=font)[2]) // 2  # 计算每行文字的 x 坐标，使其居中
        draw.text((text_x, text_y), line, font=font, fill=(0, 0, 0))
        text_y += text_height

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


def recreate_video_with_subtitles(id, stages):
    logger.info("Recreating video with subtitles...")

    video_path = os.path.join(CACHE_PATH, id, DIR_NAME_FRAME)
    temp_output_video_path = os.path.join(CACHE_PATH, id, DIR_NAME_TEMP, "temp.mp4")
    meta_data = json.load(open(os.path.join(CACHE_PATH, id, FILE_NAME_CHAT_META), "r", encoding="utf-8"))
    timestamps = json.load(open(os.path.join(video_path, FILE_NAME_VIDEO_TIMESTAMPS), "r", encoding="utf-8"))

    # 检查时间戳的长度
    if not timestamps:
        logger.error("No timestamps found in the file.")
        return

    # 获取所有帧文件
    frame_files = sorted([os.path.join(video_path, f) for f in os.listdir(video_path) if f.endswith(".jpg")])
    if not frame_files:
        logger.error("No frames found in the directory.")
        return

    # 设置视频参数
    fps = math.ceil(len(timestamps) / (timestamps[-1]["timestamp"] - timestamps[0]["timestamp"]))
    fps = fps if fps > 20 else 20
    font_size_ratio = 32 / 1280

    # 初始化视频写入器
    first_frame = cv2.imread(frame_files[0])
    height, width, _ = first_frame.shape
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    video = cv2.VideoWriter(temp_output_video_path, fourcc, fps, (width, height))

    # 写入视频帧和字幕
    start_time = timestamps[0]["timestamp"]
    writen_frames = 0
    for i, frame_file in enumerate(frame_files):
        if i > len(timestamps) - 1:
            break
        frame = cv2.imread(frame_file)

        current_time = timestamps[i]["timestamp"] - start_time
        for section in stages:
            for item in meta_data["stages"].get(section, []):
                abs_start_time = item["start_time"] - meta_data["start_time"]
                abs_end_time = item["end_time"] - meta_data["start_time"]
                if abs_start_time <= current_time <= abs_end_time:
                    text = TimedString(5)
                    text.add_char(item["step"]["text_asr"])
                    text.font_size = font_size_ratio * width
                    frame = print_subtitle(frame, text)

        if isinstance(frame, Image.Image):
            frame = np.array(frame)

        # 计算每帧显示时长并写入视频
        if i + 1 < len(timestamps):
            while current_time * fps >= writen_frames:
                video.write(
                    cv2.putText(
                        frame,
                        f"Time: {current_time:.2f}s",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (255, 255, 255),
                        1,
                    )
                )
                writen_frames += 1
        else:
            video.write(frame)
            writen_frames += 1

    video.release()
    logger.info(f"Video saved as {temp_output_video_path}")


def generate_video(id, stages, flow_meta):
    def get_sample_rate(audio_file):
        command = [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=sample_rate",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            audio_file,
        ]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return int(result.stdout.strip())

    def resample_audio(input_audio, output_audio, sample_rate):
        command = ["ffmpeg", "-i", input_audio, "-ar", str(sample_rate), output_audio]
        subprocess.run(command, check=True)

    def get_video_duration(video_file):
        command = [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_file,
        ]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.stdout.strip():
            return float(result.stdout.strip())
        else:
            return 0.0

    meta_data = json.load(open(os.path.join(CACHE_PATH, id, FILE_NAME_CHAT_META), "r", encoding="utf-8"))
    temp_video_path = os.path.join(CACHE_PATH, id, DIR_NAME_TEMP, "temp.mp4")
    final_output_video_path = os.path.join(CACHE_PATH, id, FILE_NAME_FINAL_VIDEO)
    temp_dir = os.path.dirname(temp_video_path)
    total_duration = get_video_duration(temp_video_path)

    # 获取助理音频的采样率
    assistant_audio = next(
        (
            os.path.join(get_audio_dirname(flow_meta, id, section, ROLE_ASSISTANT), item["step"]["audio"])
            for section in stages
            for item in meta_data["stages"].get(section, [])
            if item["step"]["speaker"] == ROLE_ASSISTANT
        ),
        None,
    )
    assistant_sample_rate = get_sample_rate(assistant_audio)

    # 计算每段音频的相对开始时间和结束时间
    start_time = meta_data["start_time"]
    audio_segments = []

    for section in stages:
        for item in meta_data["stages"].get(section, []):
            audio = os.path.join(get_audio_dirname(flow_meta, id, section, item["step"]["speaker"]), item["step"]["audio"])
            segment_start_time = item["start_time"] - start_time
            segment_end_time = item["end_time"] - start_time
            audio_segments.append((audio, segment_start_time, segment_end_time, item["step"]["speaker"]))

    # 创建空白音频文件
    silence_audio = os.path.join(temp_dir, "silence.wav")
    command = [
        "ffmpeg",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t",
        str(total_duration),
        silence_audio,
    ]
    subprocess.run(command, check=True)
    delay_clips = [(silence_audio, 0)]

    # 处理每段音频
    for audio, segment_start_time, _, speaker in audio_segments:
        if speaker == "user":
            # 重新采样用户音频
            resampled_audio = os.path.join(temp_dir, os.path.basename(audio).replace(".wav", "_resampled.wav"))
            resample_audio(audio, resampled_audio, assistant_sample_rate)
            audio = resampled_audio
        delay_clips.append((audio, segment_start_time))

    # 合并所有延迟的音频片段
    input_audio = os.path.join(temp_dir, "merged_audio.wav")
    inputs = " ".join([f"-i {audio}" for audio, _ in delay_clips])
    filter_complex = " ".join(
        [
            f"[{i}:a]adelay={int(start_time * 1000)}|{int(start_time * 1000)}[a{i}];"
            for i, (_, start_time) in enumerate(delay_clips)
        ]
    )
    filter_complex += (
        "".join([f"[a{i}]" for i in range(len(delay_clips))])
        + f"amix=inputs={len(delay_clips)}:duration=longest[outa]"
    )
    command = f'ffmpeg {inputs} -filter_complex "{filter_complex}" -map "[outa]" {input_audio}'
    subprocess.run(command, shell=True, check=True)

    # 将音频添加到视频中
    command = [
        "ffmpeg",
        "-i",
        temp_video_path,
        "-i",
        input_audio,
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-strict",
        "experimental",
        final_output_video_path,
    ]
    subprocess.run(command, check=True)

    # 删除临时文件
    shutil.rmtree(temp_dir)

    logger.info(f"Final video with audio saved as {final_output_video_path}")


# 提取对话内容
def extract_dialogues(data, stage, index=1):
    dialogues = []
    paragraph = data.get(stage, [])
    for i in range(0, len(paragraph) - 1, 2):
        question = paragraph[i]["step"]
        answer = paragraph[i + 1]["step"]
        if question["speaker"] == ROLE_ASSISTANT and answer["speaker"] == ROLE_USER:
            dialogues.append(
                {"index": index, "assistant": question.get("text_asr", ""), "user": answer.get("text_asr", "")}
            )
            index += 1
    return dialogues

def get_structured_data(id, stages):
    json_data = json.load(open(os.path.join(CACHE_PATH, id, FILE_NAME_CHAT_META), "r", encoding="utf-8"))
    # 处理对话数据
    conversation_data = []
    for stage in stages:
        conversation_data.extend(extract_dialogues(json_data["stages"], stage, len(conversation_data)))
    conversation_file = os.path.join(CACHE_PATH, id, FILE_NAME_CONVERSATION)
    with open(conversation_file, "w", encoding="utf-8") as f:
        json.dump(conversation_data, f, ensure_ascii=False, indent=4)

    # 默认系统提示
    default_prompt = load_content(FILE_DEFAULT_SYSTEM_PROMPT)
    # 需要抽取的结构化字段描述
    structured_field_description = load_content(FILE_STRUCTURED_FIELD_DESCRIPTION)

    prompt = f"""
        Conversation data is:
        \"""
        {conversation_data}
        \""",
        Extract requirement data is:
        \"""
        {structured_field_description}
        \""".
        You can follow the steps below to process it:
        1. Translate all Chinese used in conversation data into English.
        2. Extract structured information from Extract requirement data according to its requirements.
        3. Check if all content has been parsed according to the requirements of Extract requirement data.
        4. If the number of analyses does not match the number of requirements, regenerate it again.
        Now extract appropriate structured data from the conversation data according to the Extract requirement data.
    """
    prompt = [{"role": "system", "content": default_prompt}, {"role": "user", "content": prompt}]

    response = llm_generate(prompt)

    def clean_json_string(input_string):
        if input_string.startswith("```json"):
            input_string = input_string[len("```json") :]
        if input_string.endswith("```"):
            input_string = input_string[: -len("```")]
        return input_string.strip()

    response = clean_json_string(response)
    try:
        json_data = json.loads(response)
    except ValueError:
        json_data = {"response": response}

    #    with open(os.path.join(DATA_PATH, id, FILE_NAME_STRUCTURED_DATA), "w", encoding="utf-8") as f:
    #        json.dump(json_data, f, ensure_ascii=False, indent=4)

    return json_data


def user_audios_analysis(id, stages, flow_meta):
    def extract_user_audio(file_path):
        user_audio_files = []
        json_data = json.load(open(file_path, "r", encoding="utf-8"))["stages"]
        # 从 JSON 数据中提取相关内容
        for key in stages:
            if key in json_data:
                for entry in json_data[key]:
                    if entry["step"]["speaker"] == ROLE_USER:
                        audio_file_path = os.path.join(
                            get_audio_dirname(flow_meta, id, key, entry["step"]["speaker"]), entry["step"]["audio"]
                        )
                        user_audio_files.append(audio_file_path)
        return user_audio_files

    def merge_audio_files(target_file_path, user_audio_files):
        with wave.open(target_file_path, "wb") as output_wav:
            idx = 0
            for file_path in user_audio_files:
                with wave.open(file_path, "rb") as input_wav:
                    # 获取参数并设置到输出文件
                    if idx == 0:
                        output_wav.setparams(input_wav.getparams())
                    # 读取并写入数据
                    output_wav.writeframes(input_wav.readframes(input_wav.getnframes()))
                    idx += 1

    def extract_top_scores(data):
        labels = data[0]["labels"]
        scores = data[0]["scores"]
        # 获取分值及其索引，并排序
        sorted_scores_indices = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:3]
        top_scores_labels = [(labels[i], scores[i]) for i, _ in sorted_scores_indices]
        return top_scores_labels

    meta_file = os.path.join(CACHE_PATH, id, FILE_NAME_CHAT_META)
    user_audios = extract_user_audio(meta_file)
    user_audio_file = os.path.join(os.path.dirname(meta_file), "complete_user_audio.wav")
    merge_audio_files(user_audio_file, user_audios)
    res = audio_emotion_generate(user_audio_file)
    os.remove(user_audio_file)
    return extract_top_scores(res)
