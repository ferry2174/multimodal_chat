禹和（YUHE）
==============================

.. automodule:: multimodal_chat

API Parameters
-------------------
.. autofunction:: multimodal_chat.backend.BaseModel
.. autofunction:: multimodal_chat.backend.Response
.. autofunction:: multimodal_chat.backend.ChatResponse
.. autofunction:: multimodal_chat.backend.ChatState

API Exception
---------------
.. autofunction:: multimodal_chat.backend.StepNotEnd
.. autofunction:: multimodal_chat.backend.NotStartedStep

API interface - Flow Control
--------------------------------
.. autofunction:: multimodal_chat.backend.main.start_chat
.. autofunction:: multimodal_chat.backend.main.end_chat
.. autofunction:: multimodal_chat.backend.main.start_step
.. autofunction:: multimodal_chat.backend.main.end_step
.. autofunction:: multimodal_chat.backend.main.get_chat_state

API interface - Video
--------------------------
.. autofunction:: multimodal_chat.backend.video.video.VideoFrameRequest
.. autofunction:: multimodal_chat.backend.video.video.save_video_frame
.. autofunction:: multimodal_chat.backend.video.video.get_frame_number
.. autofunction:: multimodal_chat.backend.video.video.video_stream

API interface - Audio
---------------------------
.. autofunction:: multimodal_chat.backend.audio.audio.StreamingASRRequest
.. autofunction:: multimodal_chat.backend.audio.audio.asr_streaming
.. autofunction:: multimodal_chat.backend.audio.audio.play_streaming

API interface - Data
-----------------------------
.. autofunction:: multimodal_chat.backend.data.data.get_structured_data
