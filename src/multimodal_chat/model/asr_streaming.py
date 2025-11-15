import numpy as np
from funasr import AutoModel
from scipy.signal import resample


model_asr_streaming = AutoModel(model="paraformer-zh-streaming", model_revision="v2.0.4", disable_update=True)

audio_cache = {}             # 模型处理数据缓存
audio_segment = {}           # 不同业务的临时缓存，需要定期清理
target_sample_rate = 16000   # 目前模型只能处理16000hz的音频
chunk_size = [0, 10, 5]      # 每次只处理600ms，采样16000HZ的数据，不够的积攒下来，后面再处理，除非is_final为True
encoder_chunk_look_back = 4  # number of chunks to lookback for encoder self-attention
decoder_chunk_look_back = 1  # number of encoder chunks to lookback for decoder cross-attention
chunk_stride = chunk_size[1] * 960

def generate(audio_data, buzi_id, dtype=np.float32, sample_rate=16000, is_final=False):
    """
    asr_streaming
    --------------------------

    流式语音识别。600毫秒数据处理一次，如果不足600毫秒，则返回空。
    """
    # 改变采样频率
    target_sample_rate = 16000
    if sample_rate != target_sample_rate:
        num_samples = int(len(audio_data) * target_sample_rate / sample_rate)
        audio_data = resample(audio_data, num_samples)
    # 缓存数据
    if len(audio_segment.get(buzi_id, np.array([], dtype=dtype))) == 0:
        audio_segment[buzi_id] = np.array([], dtype=dtype)
    audio_segment[buzi_id] = np.concatenate([audio_segment[buzi_id], audio_data])

    total_chunk_num = int(len((audio_segment[buzi_id]) - 1) / chunk_stride + 1)
    deal_chunk_num = total_chunk_num if is_final else total_chunk_num - 1
    ret_text = ""
    label_final = False
    if is_final:
        label_final = True
        is_final = False
    for i in range(deal_chunk_num):
        if label_final and i == deal_chunk_num - 1:
            is_final = True
        speech_chunk = audio_segment[buzi_id][:chunk_stride]
        res = model_asr_streaming.generate(
            input=speech_chunk,
            cache=audio_cache.setdefault(buzi_id, {}),
            is_final=is_final,
            chunk_size=chunk_size,
            encoder_chunk_look_back=encoder_chunk_look_back,
            decoder_chunk_look_back=decoder_chunk_look_back,
        )
        audio_segment[buzi_id] = audio_segment[buzi_id][chunk_stride:]
        ret_text += res[0]["text"]
    print(f"ret_text: {ret_text}")
    return ret_text

