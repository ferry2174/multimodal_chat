import numpy as np
from modelscope.outputs import OutputKeys
from modelscope.pipelines import pipeline


inference = pipeline("face_recognition", model='bubbliiiing/cv_retinafce_recognition', model_revision='v1.0.3')

def face_recognition(img1, img2):
    emb1 = inference(dict(user=img1))[OutputKeys.IMG_EMBEDDING]
    emb2 = inference(dict(user=img2))[OutputKeys.IMG_EMBEDDING]
    similarity = np.dot(emb1[0], emb2[0])
    return similarity
