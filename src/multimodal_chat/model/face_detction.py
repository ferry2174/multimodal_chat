from modelscope.pipelines import pipeline
from modelscope.utils.constant import Tasks
from PIL import Image


retina_face_detection = pipeline(Tasks.face_detection, 'damo/cv_resnet50_face-detection_retinaface')

def face_detection(image: Image):
    return retina_face_detection(image)
