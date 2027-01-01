"""ComfyUI-Qwen2.1-PE2.0-PGS

Qwen2.1 PE 2.0 提示词增强节点。
匹配 ComfyUI-LLM-PGS 的 LLM 加载器（LLM_MODEL 类型输入）。
"""

from .nodes import TextGenerateQwen2_1PE2, comfy_entrypoint

WEB_DIRECTORY = "./web"

__all__ = ["TextGenerateQwen2_1PE2", "comfy_entrypoint", "WEB_DIRECTORY"]