from funasr import AutoModel


model_asr = AutoModel(
    model="paraformer-zh",
    model_version="v2.0.5",
    vad_model="fsmn-vad",
    vad_model_version="v2.0.5",
    punc_model="ct-punc",
    punc_model_version="v2.0.5",
    disable_update=True,
)

def generate(audio_path, batch_size_s=300):
    res = model_asr.generate(input=audio_path, batch_size_s=batch_size_s)
    if len(res) > 0:  # 有杂音的情况，没有解析出文字
        return res[0]["text"], res[0]["timestamp"]
    else:
        return "", []
