from .nodes_gpt_image2 import NerapiGPTImage2
from .nodes_nano_banana import NerapiNanoBanana

NODE_CLASS_MAPPINGS = {
    "NerapiGPTImage2": NerapiGPTImage2,
    "NerapiNanoBanana": NerapiNanoBanana,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "NerapiGPTImage2": "Nerapi gpt-image-2",
    "NerapiNanoBanana": "Nerapi nano-banana",
}

# 前端扩展目录（用于动态过滤 nano-banana 的比例下拉）
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
