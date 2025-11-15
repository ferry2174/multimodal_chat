from funasr import AutoModel


# emotion2vec 语音情感识别
model_emotion = AutoModel(model="iic/emotion2vec_plus_large", disable_update=True)

def generate(audio_file):
    return model_emotion.generate(
        audio_file, output_dir="./outputs", granularity="utterance", extract_embedding=False
    )
