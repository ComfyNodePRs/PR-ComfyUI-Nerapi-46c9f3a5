# -*- coding: utf-8 -*-
from .nerapi_client import ASPECT_RATIOS, DEFAULT_BASE_URL, run_generation, upload_many_to_host


NANO_MODELS = ["nano-banana-pro", "nano-banana-2"]

# nano-banana-2 series additionally supports these ratios (per Nerapi docs).
# They only work with nano-banana-2; using them with nano-banana-pro will be rejected.
NANO_ASPECT_RATIOS = ASPECT_RATIOS + ["1:4", "4:1", "1:8", "8:1"]

IMAGE_SIZES = ["1K", "2K", "4K"]


class NerapiNanoBanana:
    """Generate images with nano-banana-pro / nano-banana-2 through the nerapi.com gateway."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "密钥": ("STRING", {"default": "", "multiline": False}),
                "提示词": ("STRING", {"default": "", "multiline": True}),
                "模型": (NANO_MODELS, {"default": "nano-banana-pro"}),
                "比例": (NANO_ASPECT_RATIOS, {"default": "1:1"}),
                "清晰度": (IMAGE_SIZES, {"default": "1K"}),
            },
            "optional": {
                "图片1": ("IMAGE",),
                "图片2": ("IMAGE",),
                "图片3": ("IMAGE",),
                "图片4": ("IMAGE",),
                "图片5": ("IMAGE",),
                "图片6": ("IMAGE",),
                "图片7": ("IMAGE",),
                "图片8": ("IMAGE",),
                "接口地址": ("STRING", {"default": DEFAULT_BASE_URL}),
                "轮询间隔": ("FLOAT", {"default": 3.0, "min": 1.0, "max": 30.0, "step": 0.5}),
                "超时秒数": ("INT", {"default": 300, "min": 30, "max": 1800, "step": 10}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("图像",)
    FUNCTION = "generate"
    CATEGORY = "Nano-Banana / GPT-Image"

    def generate(self, **kw):
        base_url = kw.get("接口地址", DEFAULT_BASE_URL)
        api_key = kw.get("密钥", "")
        refs = [kw.get("图片%d" % i) for i in range(1, 9)]
        payload = {
            "model": kw.get("模型", "nano-banana-pro"),
            "prompt": kw.get("提示词", ""),
            "images": upload_many_to_host(base_url, api_key, refs),
            "aspectRatio": kw.get("比例", "1:1"),
            "imageSize": kw.get("清晰度", "1K"),
            "replyType": "async",
        }
        img = run_generation(base_url, api_key, payload,
                             kw.get("轮询间隔", 3.0), kw.get("超时秒数", 300))
        return (img,)
