import json
import logging
import os

from fastapi import APIRouter

from multimodal_chat import CACHE_PATH
from multimodal_chat.backend.constants import API_VERSION_PREFIX_V1, FILE_NAME_STRUCTURED_DATA
from multimodal_chat.backend.models import Response


logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{API_VERSION_PREFIX_V1}/data")


@router.get("/get_structured_data/{id}")
async def get_structured_data(id: str) -> Response:
    """
    get /api/v1/data/get_structured_data/{id}
    --------------------------------------------

    数据接口，用于在流程完成后获取结构化数据。

    参数：
    ::::::::::::::
    - **id**: `str` 会话ID

    返回：
    :::::::::::::::::
    - **Response**: 参见`Response`类定义。`data`格式如下：
    ```
    data={"structured_data": {"key1": "value1", "key2": "value2"}}
    ```
    """
    file_path = os.path.join(CACHE_PATH, id, FILE_NAME_STRUCTURED_DATA)
    if not os.path.exists(file_path):
        return Response(code=404, message="No structured data found")
    return Response(data={"structured_data": json.load(open(file_path, "r"))})
