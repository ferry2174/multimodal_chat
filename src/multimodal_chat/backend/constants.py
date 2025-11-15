import os

from multimodal_chat import get_root_path


DIR_NAME_FRAME = "video_frames"
DIR_NAME_TEMP = "temp"
FILE_NAME_CHAT_META = "chat_meta.json"
FILE_NAME_VIDEO_TIMESTAMPS = "timestamps.json"
FILE_NAME_FINAL_VIDEO = "final_video.mp4"
FILE_NAME_CONVERSATION = "conversation.json"
FILE_NAME_STRUCTURED_DATA = "structured_data.json"

SUBTITLE_POS_TOP = "TOP"
SUBTITLE_POS_BOTTOM = "BOTTOM"
SUBTITLE_POS_TOP_LEFT = "TOP_LEFT"
SUBTITLE_POS_MIDDLE = "MIDDLE"
FILE_FONT_STKAITI = os.path.abspath(os.path.join(get_root_path(), "assets/font/STKAITI.TTF"))

FILE_DEFAULT_SYSTEM_PROMPT = os.path.abspath(
    os.path.join(get_root_path(), "assets/prompt/default_system_prompt_qwen.txt")
)
FILE_STRUCTURED_FIELD_DESCRIPTION = os.path.abspath(
    os.path.join(get_root_path(), "assets/prompt/structured_field_description.json")
)

API_VERSION = "v1"
API_VERSION_PREFIX_V1 = f"/api/{API_VERSION}"

DEFAULT_FLOW_META_PATH = os.path.join(get_root_path(), "assets", "chat_question", "flow_meta.json")
META_DICT = {"default_meta": DEFAULT_FLOW_META_PATH}

ROLE_USER = "user"
ROLE_ASSISTANT = "assistant"

STAGE_FINISHED = "finished"
STAGE_COMPLETED = "completed"

DEAL_DATA_STATUS_WAITING = "waiting"
DEAL_DATA_STATUS_CHATTING = "chatting"
DEAL_DATA_STATUS_WAITING_DEAL_DATA = "waiting_deal_data"
DEAL_DATA_STATUS_MERGING_FILE = "merging_file"
DEAL_DATA_STATUS_UPDATE_CHAT_META = "update_chat_meta"
DEAL_DATA_STATUS_RECREATE_VIDEO = "recreate_video"
DEAL_DATA_STATUS_GENERATE_VIDEO = "generate_video"
DEAL_DATA_STATUS_EXTRACT_STRUCTURED_DATA = "extract_structured_data"
DEAL_DATA_STATUS_VOICE_SENTIMENT_ANALYSIS = "voice_sentiment_analysis"
DEAL_DATA_STATUS_COMPLETED = "completed"

STEP_TYPE_FACE_REC = "face_rec"
STEP_TYPE_SPEECH = "speech"

EXCEPTION_OBJECT_NOT_FOUND = 404
EXCEPTION_STEP_NOT_END = 1
EXCEPTION_STEP_NOT_STARTED = 2
EXCEPTION_FACEREC_NO_FACE = 3
EXCEPTION_FACEREC_TOO_MANY_FACES = 4
