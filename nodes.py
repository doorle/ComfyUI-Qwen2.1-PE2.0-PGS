"""TextGenerate Qwen2.1 PE 2.0 — ComfyUI node（qwen_pe 后端）。

匹配 ComfyUI-LLM-PGS 的 LLM 加载器（LLM_MODEL 类型输入）。
- 41 个子任务全覆盖
- zh / en 双语模板
- 每个子任务带 3 条 few-shot
- 6 个策略开关：上传示例 / 自我反思 / 角色扮演 / 思维链 / 精简输出 / 硬严格

采样参数策略：
- widget 上填什么，就实际用什么（UI 显示 = 实际生效）
- 填 -1 = 跟随 LLM 加载器里填的值
- presence_penalty / top_p / top_k / min_p 永远由 profile 决定，不受 widget 影响
"""

from __future__ import annotations

import base64
import io as _io
import json
import re
import sys
from pathlib import Path
import time
import urllib.request
import urllib.error

import numpy as np
from PIL import Image

from comfy_api.latest import ComfyExtension, io
from typing_extensions import override

# ---------------------------------------------------------------------------
# 路径 & 导入 qwen_pe
# ---------------------------------------------------------------------------
NODE_DIR = Path(__file__).parent
QWEN_PE_DIR = NODE_DIR / "qwen_pe"

if not QWEN_PE_DIR.is_dir():
    raise RuntimeError(f"[Qwen2.1PE2.0] 缺失 qwen_pe 目录：{QWEN_PE_DIR}")

if str(QWEN_PE_DIR) not in sys.path:
    sys.path.insert(0, str(QWEN_PE_DIR))

from core.loader import PromptLoader                    # noqa: E402
from core.router import pick_template, rule_route       # noqa: E402
from core.pe_core import get_profile, parse_answer      # noqa: E402
from core.postprocess import normalize, needs_retry     # noqa: E402
from core.schema_loader import SchemaLoader             # noqa: E402


# ---------------------------------------------------------------------------
# 单例
# ---------------------------------------------------------------------------
_LOADER: PromptLoader | None = None
_SCHEMA_LOADER: SchemaLoader | None = None


def _get_loader() -> PromptLoader:
    global _LOADER
    if _LOADER is None:
        _LOADER = PromptLoader(str(QWEN_PE_DIR / "prompts"))
    return _LOADER


def _get_schema_loader() -> SchemaLoader:
    global _SCHEMA_LOADER
    if _SCHEMA_LOADER is None:
        _SCHEMA_LOADER = SchemaLoader(str(QWEN_PE_DIR / "schemas"))
    return _SCHEMA_LOADER


# ---------------------------------------------------------------------------
# 选项映射
# ---------------------------------------------------------------------------
MODE_OPTIONS = ["自动", "文生图", "图像编辑"]
MODE_MAP = {"自动": "auto", "文生图": "t2i", "图像编辑": "edit"}

LANG_OPTIONS = ["自动", "中文", "英文"]
LANG_MAP = {"自动": "auto", "中文": "zh", "英文": "en"}

SUBTASK_MAP = {
    "自动判断": ("auto", ""),
    # ===== 人像/人物 =====
    "人像-写实摄影":     ("t2i", "portrait_realistic"),
    "人像-二次元插画":   ("t2i", "portrait_anime"),
    "人像-3D数字人":     ("t2i", "portrait_3d"),
    # ===== 风景/场景 =====
    "风景-自然风光":     ("t2i", "scene_nature"),
    "风景-城市建筑":     ("t2i", "scene_city"),
    "风景-幻想世界":     ("t2i", "scene_fantasy"),
    "风景-室内空间":     ("t2i", "scene_interior"),
    # ===== 产品/商业 =====
    "产品-电商主图":     ("t2i", "product_ecommerce"),
    "产品-产品渲染":     ("t2i", "product_render"),
    "产品-包装展示":     ("t2i", "product_packaging"),
    "产品-细分行业":     ("t2i", "product_industry"),
    # ===== 海报/排版 =====
    "海报-商业促销":     ("t2i", "poster_commercial"),
    "海报-文化娱乐":     ("t2i", "poster_entertainment"),
    "海报-企业宣传":     ("t2i", "poster_corporate"),
    # ===== 信息图/图表 =====
    "信息图-数据可视化": ("t2i", "infographic_data"),
    "信息图-结构图解":   ("t2i", "infographic_structure"),
    "信息图-流程导图":   ("t2i", "infographic_flow"),
    # ===== 图标/Logo =====
    "图标-App图标":      ("t2i", "icon_app"),
    "图标-品牌Logo":     ("t2i", "icon_logo"),
    "图标-矢量插画":     ("t2i", "icon_vector"),
    # ===== 界面/UI =====
    "界面-移动端":       ("t2i", "ui_mobile"),
    "界面-网页端":       ("t2i", "ui_web"),
    "界面-游戏UI":       ("t2i", "ui_game"),
    # ===== 文字设计 =====
    "文字-字体设计":     ("t2i", "text_font"),
    "文字-特效文字":     ("t2i", "text_effect"),
    "文字-文字排版":     ("t2i", "text_layout"),
    # ===== 设计素材/元素 =====
    "素材-人物物品抠图": ("t2i", "asset_cutout"),
    "素材-特效元素":     ("t2i", "asset_effect"),
    "素材-贴纸":         ("t2i", "asset_sticker"),
    "素材-透明底":       ("t2i", "transparent"),
    # ===== 概念艺术/设定 =====
    "概念-角色设定":     ("t2i", "concept_character"),
    "概念-场景氛围":     ("t2i", "concept_scene"),
    "概念-道具载具":     ("t2i", "concept_prop"),
    "概念-故事板":       ("t2i", "concept_storyboard"),
    # ===== 3D资产 =====
    "3D-单资产":         ("t2i", "threed_single"),
    "3D-游戏资产":       ("t2i", "threed_game"),
    # ===== 3D 资产块（新增） =====
    "3D-载具":           ("t2i", "asset/vehicle"),
    "3D-宇宙飞船":       ("t2i", "asset/spacecraft"),
    "3D-武器":           ("t2i", "asset/weapon"),
    "3D-地形岩石":       ("t2i", "asset/terrain_rock"),
    "3D-植物":           ("t2i", "asset/foliage"),
    "3D-建筑":           ("t2i", "asset/architecture"),
    # ===== 3D 角色设计表（新增） =====
    "3D-角色表-特写+三视图":   ("t2i", "threed_sheet_closeup3"),
    "3D-角色表-双特写+三视图": ("t2i", "threed_sheet_dualcloseup"),
    "3D-角色表-三视图A-Pose":  ("t2i", "threed_sheet_apose3"),
    "3D-角色表-三视图T-Pose":  ("t2i", "threed_sheet_tpose3"),
    "3D-角色表-四视图T-Pose":  ("t2i", "threed_sheet_tpose4"),
    # ===== 图像编辑（保持原样）=====
    "人物-属性":         ("edit", "person/attribute"),
    "人物-物件改色":     ("edit", "person/garment_color"),
    "人物-配饰-添加":    ("edit", "person/accessory_add"),
    "人物-配饰-移除":    ("edit", "person/accessory_remove"),
    "人物-配饰-替换":    ("edit", "person/accessory_replace"),
    "人物-手持物-添加":  ("edit", "person/holding_add"),
    "人物-手持物-移除":  ("edit", "person/holding_remove"),
    "人物-姿态":         ("edit", "person/pose"),
    "物体-添加":         ("edit", "object/add"),
    "物体-移除":         ("edit", "object/remove"),
    "物体-替换":         ("edit", "object/replace"),
    "文字-添加":         ("edit", "text/add"),
    "文字-移除":         ("edit", "text/remove"),
    "文字-替换":         ("edit", "text/replace"),
    "全局-背景":         ("edit", "global/background"),
    "全局-光照":         ("edit", "global/lighting"),
    "全局-风格":         ("edit", "global/style"),
    "全局-画质":         ("edit", "global/quality"),
    "全局-视角":         ("edit", "global/viewpoint"),
    "多图-角色互动":     ("edit", "multi/interaction_scene"),
    "多图-表情迁移":     ("edit", "multi/expression_transfer"),
    "多图-姿势迁移":     ("edit", "multi/pose_transfer"),
    "多图-换配饰":       ("edit", "multi/accessory_replace"),
    "多图-换装":         ("edit", "multi/outfit_compose"),
    "多图-场景合成":     ("edit", "multi/scene_compose"),
    "多图-参考融合":     ("edit", "multi/reference_fusion"),
    "多图-分镜故事板":   ("edit", "multi/storyboard"),
    "多图-换脸":         ("edit", "multi/faceswap"),
    "多图-换背景":       ("edit", "multi/bg_replace"),
    "多图-合影生成":     ("edit", "multi/scene_gen"),
    "画幅-扩图":         ("edit", "transform/outpaint"),
    "画幅-全景":         ("edit", "transform/panorama"),
    "画幅-三视图":       ("edit", "transform/multiview_grid"),
    "抠图-透明底":       ("edit", "transparent/cutout"),
    "3D-部件修复":       ("edit", "3d/part_repair"),
    "3D-转身表":         ("edit", "3d/turnaround_sheet"),
    # ===== 3D 角色设定表（基于参考图，新增）=====
    "3D-角色设定-特写+三视图":   ("edit", "3d/setting_closeup3"),
    "3D-角色设定-双特写+三视图": ("edit", "3d/setting_dualcloseup"),
    "3D-角色设定-三视图A-Pose":  ("edit", "3d/setting_apose3"),
    "3D-角色设定-三视图T-Pose":  ("edit", "3d/setting_tpose3"),
    "3D-角色设定-四视图T-Pose":  ("edit", "3d/setting_tpose4"),
    "3D-道具转身表":     ("edit", "3d/prop_turnaround"),
    "3D-角色拆件":       ("edit", "3d/character_breakdown"),
    "3D-场景拆件":       ("edit", "3d/scene_breakdown"),
}

SUBTASK_OPTIONS = list(SUBTASK_MAP.keys())


# ---------------------------------------------------------------------------
# 策略片段（角色扮演 / 思维链 / 精简输出）
# ---------------------------------------------------------------------------
ROLE_PREFIX_ZH = (
    "你是一位拥有十年经验的图像提示词专家，擅长把模糊的用户意图"
    "转译为下游扩散模型可精确执行的视觉描述。请严格按照以下规则执行。\n\n"
)
ROLE_PREFIX_EN = (
    "You are a prompt engineering expert with ten years of experience, "
    "skilled at translating vague user intent into precise visual descriptions "
    "that downstream diffusion models can execute directly. "
    "Strictly follow the rules below.\n\n"
)

COT_SUFFIX_ZH = (
    "\n\n【思维链】\n"
    "在输出最终 JSON 之前，先在 thinking 字段里完成推理："
    "梳理每张参考图分别提供什么、要迁移什么属性、哪些字段互斥。\n"
    "输出格式：\n"
    '{"thinking": "内部推理，不会被用户看到", '
    '"rewritten_prompt": "...", "wh_ratio": "...", "ratio_follow": "..."}\n'
    "thinking 字段只用于内部梳理，最终输出仍然是标准三字段 JSON。"
)
COT_SUFFIX_EN = (
    "\n\n[Chain of Thought]\n"
    "Before emitting the final JSON, complete your reasoning in a thinking field: "
    "summarize what each reference image provides, which attributes are being transferred, "
    "and which fields are mutually exclusive.\n"
    "Output format:\n"
    '{"thinking": "internal reasoning, not shown to the user", '
    '"rewritten_prompt": "...", "wh_ratio": "...", "ratio_follow": "..."}\n'
    "The thinking field is for internal reasoning only; the final output remains the standard three-field JSON."
)

CONCISE_SUFFIX_ZH = (
    "\n\n【精简输出】\n"
    "rewritten_prompt 控制在 150 词以内，保留核心信息，不堆砌修饰。"
)
CONCISE_SUFFIX_EN = (
    "\n\n[Concise Output]\n"
    "Keep rewritten_prompt under 150 words; retain core information, avoid padding."
)


# ---------------------------------------------------------------------------
# 图片 → data URI
# ---------------------------------------------------------------------------
def _image_to_base64(image_tensor, max_edge: int = 1024) -> list[str]:
    if image_tensor is None:
        return []
    try:
        batch = int(image_tensor.shape[0])
    except Exception:
        return []
    out: list[str] = []
    for i in range(batch):
        img = image_tensor[i].detach().cpu().numpy()
        img = np.clip(img * 255.0, 0, 255).astype(np.uint8)
        pil = Image.fromarray(img)
        w, h = pil.size
        if max(w, h) > max_edge:
            s = max_edge / float(max(w, h))
            pil = pil.resize(
                (max(1, int(round(w * s))), max(1, int(round(h * s)))),
                Image.BICUBIC,
            )
        if pil.mode != "RGB":
            pil = pil.convert("RGB")
        buf = _io.BytesIO()
        pil.save(buf, format="JPEG", quality=90)
        out.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode())
    return out


# ---------------------------------------------------------------------------
# LLM 调用（远程后端）
# ---------------------------------------------------------------------------
_REMOTE_SAMPLING_FIELDS = {
    "temperature", "top_p", "top_k", "min_p", "presence_penalty",
    "max_tokens", "seed", "stream", "stop", "response_format",
}


def _call_remote_backend(wrapper, messages: list[dict], params: dict) -> str:
    """处理 api / llamacpp_server 两种远程后端。"""
    backend = wrapper.backend_type
    config = wrapper.config

    if backend == "api":
        api_type = config.get("api_type", "openai")
        api_base = str(config.get("api_base", "")).rstrip("/")
        api_key = config.get("api_key", "")
        model_name = config.get("model_name", "")

        if api_type == "ollama":
            endpoint = f"{api_base}/api/chat"
            options = {}
            for key in ("temperature", "top_p", "seed"):
                if key in params:
                    options[key] = params[key]
            if "max_tokens" in params:
                options["num_predict"] = params["max_tokens"]
            payload = {
                "model": model_name,
                "messages": messages,
                "stream": False,
                "options": options,
            }
            headers = {"Content-Type": "application/json"}
        else:
            endpoint = f"{api_base}/chat/completions"
            filtered = {k: v for k, v in params.items() if k in _REMOTE_SAMPLING_FIELDS}
            if "stop" in filtered and filtered["stop"] == ["</s>"]:
                filtered.pop("stop", None)
            payload = {
                "model": model_name,
                "messages": messages,
                "stream": False,
            }
            payload.update(filtered)
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            raise RuntimeError(
                f"API 请求失败 (HTTP {e.code})。\n"
                f"服务商返回：{body[:800]}\n"
                f"请求 payload 摘要：model={payload.get('model')!r}, "
                f"messages条数={len(payload.get('messages', []))}, "
                f"其他字段={sorted(k for k in payload if k not in ('messages',))}"
            ) from e

        if api_type == "ollama":
            return (result.get("message", {}).get("content", "") or "").strip()
        return (result.get("choices", [{}])[0].get("message", {}).get("content", "") or "").strip()

    if backend == "llamacpp_server":
        server_url = str(config.get("server_url", "http://127.0.0.1:8080")).rstrip("/")
        model_name = config.get("model_name", "")
        endpoint = f"{server_url}/v1/chat/completions"

        filtered = {k: v for k, v in params.items() if k in _REMOTE_SAMPLING_FIELDS}
        if "stop" in filtered and filtered["stop"] == ["</s>"]:
            filtered.pop("stop", None)
        payload = {"messages": messages, "stream": False}
        payload.update(filtered)
        if model_name:
            payload["model"] = model_name

        headers = {"Content-Type": "application/json"}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        return (result.get("choices", [{}])[0].get("message", {}).get("content", "") or "").strip()

    raise RuntimeError(f"未知后端类型：{backend}")


# ---------------------------------------------------------------------------
# LLM 调用（统一入口）
# ---------------------------------------------------------------------------
def _call_llm(wrapper, messages: list[dict], max_tokens: int,
              temperature: float, seed: int = 0,
              top_p: float = 0.95, top_k: int = 20, min_p: float = 0.0,
              presence_penalty: float = 0.0,
              extra_params: dict | None = None) -> str:
    if wrapper is None:
        raise RuntimeError("请连接 LLM 加载器输出的模型（LLM_MODEL）。")

    wrapper.ensure_loaded()
    backend = getattr(wrapper, "backend_type", "local")

    params = {
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "top_k": top_k,
        "min_p": min_p,
        "presence_penalty": presence_penalty,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if seed and seed > 0:
        params["seed"] = min(int(seed), 2147483647)
    if extra_params:
        params.update(extra_params)

    if backend == "local":
        llm_obj = getattr(wrapper, "model_obj", None)
        if llm_obj is None:
            raise RuntimeError("本地模型未加载，请检查 LLM 加载器。")
        with wrapper.lock:
            result = llm_obj.create_chat_completion(**params)
        return (result["choices"][0]["message"]["content"] or "").strip()

    if backend in ("api", "llamacpp_server"):
        return _call_remote_backend(wrapper, messages, params)

    raise RuntimeError(f"未知后端类型：{backend}")


# ---------------------------------------------------------------------------
# 语言漂移检测（用于自我反思）
# ---------------------------------------------------------------------------
def _looks_english(text: str) -> bool:
    """粗略判断：中文占比 < 5% 且 英文单词 > 20 个。"""
    if not text:
        return False
    zh = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    en_words = len(re.findall(r"\b[a-zA-Z]{3,}\b", text))
    return zh < 5 and en_words > 20


# ---------------------------------------------------------------------------
# 自我反思：把 reason 翻译成给模型的具体纠正指令
# ---------------------------------------------------------------------------
CORRECTION_ZH = {
    "parse_failed": (
        "上一次输出不是合法 JSON。请只输出一个合法 JSON 对象，"
        "不要 markdown、不要解释、不要任何 JSON 之外的文字。"
    ),
    "language_drift": (
        "上一次输出是英文，但要求纯中文。请用纯中文重新输出刚才的 JSON，"
        "rewritten_prompt 字段必须是纯中文。"
    ),
    "ratio_in_prompt": (
        "上一次输出把比例或分辨率写进了 rewritten_prompt。"
        "比例只能放在 wh_ratio 字段里，正文中绝对不能出现 16:9、3:2、1920x1080、2K 之类的字眼。"
        "请修正后重新输出。"
    ),
    "missing_image_tag": (
        "上一次输出是单图输入格式，但本次是多图输入。"
        "多图必须用 <image1>、<image2> 等标签逐一指代每张参考图，"
        "禁止使用「图1」「第一张图」等自然语言指代。请修正后重新输出。"
    ),
    "unexpected_image_tag": (
        "上一次输出用了 <image1> 等标签，但本次只有 1 张输入图。"
        "单图输入必须用自然语言指代（「图像中」「画面中」），"
        "禁止使用 <image1> 标签。请修正后重新输出。"
    ),
    "mixed_quote_language": (
        "上一次输出的双引号内出现了中英混排。"
        "引号内的渲染文字必须单语，不能同时出现中文和英文。请修正后重新输出。"
    ),
    "ratio_mutual_exclusion": (
        "上一次输出的 wh_ratio 和 ratio_follow 不合规。"
        "这两个字段必须且只能有一个有值，另一个必须为空字符串。"
        "要么给 wh_ratio 一个比例、ratio_follow 留空，要么 wh_ratio 留空、ratio_follow 指向某张输入图。"
        "请修正后重新输出。"
    ),
}

CORRECTION_EN = {
    "parse_failed": (
        "Your previous output was not valid JSON. "
        "Output only one valid JSON object, no markdown, no explanation, no text outside the JSON."
    ),
    "language_drift": (
        "Your previous output was in English, but the description must be in the user's language. "
        "Please re-output the JSON with the description in the correct language."
    ),
    "ratio_in_prompt": (
        "Your previous output wrote a ratio or resolution into rewritten_prompt. "
        "Ratios live only in the wh_ratio field; the description body must never contain "
        "16:9, 3:2, 1920x1080, 2K, etc. Please fix and re-output."
    ),
    "missing_image_tag": (
        "Your previous output used single-image phrasing, but this is a multi-image input. "
        "Multi-image input requires <image1>, <image2>, ... tags for each reference; "
        "no \"image 1\", \"the first image\", etc. Please fix and re-output."
    ),
    "unexpected_image_tag": (
        "Your previous output used <image1> tags, but there is only 1 input image. "
        "Single-image input must refer naturally (\"the image\"), no <image1> tags. "
        "Please fix and re-output."
    ),
    "mixed_quote_language": (
        "Your previous output had a quoted string mixing two languages. "
        "Quoted text rendered in the image must be monolingual. Please fix and re-output."
    ),
    "ratio_mutual_exclusion": (
        "Your previous output violated the ratio mutual exclusion rule. "
        "wh_ratio and ratio_follow must have exactly one non-empty value: either wh_ratio set "
        "and ratio_follow empty, or wh_ratio empty and ratio_follow pointing to one input image. "
        "Please fix and re-output."
    ),
}


def _correction_for(reason: str, lang: str) -> str:
    table = CORRECTION_ZH if lang == "zh" else CORRECTION_EN
    return table.get(reason, table["parse_failed"])


# ---------------------------------------------------------------------------
# 节点
# ---------------------------------------------------------------------------
class TextGenerateQwen2_1PE2(io.ComfyNode):

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="TextGenerateQwen2_1PE2PGS",
            display_name="Qwen2.1 PE 2.0 提示词增强",
            category="text",
            search_aliases=["qwen", "prompt enhance", "pe", "pe2"],
            inputs=[
                io.Custom("LLM_MODEL").Input("llm", display_name="LLM模型"),
                io.String.Input("prompt", multiline=True, dynamic_prompts=True,
                                default="", display_name="提示词"),
                io.Combo.Input("mode", options=MODE_OPTIONS, default="自动",
                               display_name="模式"),
                io.Combo.Input("language", options=LANG_OPTIONS, default="自动",
                               display_name="语言"),
                io.Combo.Input("subtask", options=SUBTASK_OPTIONS,
                               default="自动判断", display_name="子任务"),
                io.Boolean.Input("upload_fewshot", default=True,
                                 display_name="上传示例"),
                io.Boolean.Input("self_reflect", default=True,
                                 display_name="自我反思"),
                io.Boolean.Input("role_play", default=False,
                                 display_name="角色扮演"),
                io.Boolean.Input("chain_of_thought", default=False,
                                 display_name="思维链"),
                io.Boolean.Input("concise_output", default=False,
                                 display_name="精简输出"),
                io.Boolean.Input("strict_schema", default=False,
                                 display_name="硬严格"),
                io.Image.Input("image", optional=True, display_name="输入图像"),
                io.Int.Input("max_new_tokens", default=1024, min=-1, max=32768,
                             display_name="最大生成长度(-1=跟随加载器)"),
                io.Float.Input("temperature", default=1.0, min=-1.0, max=2.0,
                               step=0.05, display_name="温度(-1=跟随加载器)"),
                io.Int.Input("seed", default=0, min=-1, max=2147483647,
                            display_name="随机种子(-1=跟随加载器, 0=每次随机)"),
            ],
            outputs=[
                io.String.Output(display_name="改写后提示词"),
                io.String.Output(display_name="宽高比"),
                io.String.Output(display_name="跟随图像"),
                io.String.Output(display_name="原始响应"),
            ],
        )

    @classmethod
    def execute(cls, llm, prompt, mode, language, subtask,
                upload_fewshot, self_reflect, role_play, chain_of_thought,
                concise_output, strict_schema,
                max_new_tokens, temperature, seed,
                image=None) -> io.NodeOutput:

        # ---------- 图片 ----------
        image_uris = _image_to_base64(image) if image is not None else []
        n_images = len(image_uris)

        # ---------- 模式 ----------
        if MODE_MAP.get(mode, "auto") == "auto":
            mode_en = "edit" if n_images > 0 else "t2i"
        else:
            mode_en = MODE_MAP[mode]

        # ---------- 子任务 ----------
        mode_pref, subtask_path = SUBTASK_MAP.get(subtask, ("auto", ""))
        if subtask_path == "":
            mode_en, subtask_path = rule_route(prompt, n_images)
            print(f"[Qwen2.1PE2.0] 自动路由 → {mode_en}/{subtask_path}")
        elif mode_pref != "auto":
            mode_en = mode_pref

        # ---------- 语言 ----------
        if LANG_MAP.get(language, "auto") == "auto":
            lang = pick_template(prompt)
        else:
            lang = LANG_MAP[language]

        # ---------- 组装 messages ----------
        loader = _get_loader()
        messages = loader.build_messages(
            lang, mode_en, subtask_path, prompt, image_uris,
            use_fewshot=upload_fewshot,
        )

        # ---------- 角色扮演 ----------
        if role_play:
            prefix = ROLE_PREFIX_ZH if lang == "zh" else ROLE_PREFIX_EN
            messages[0]["content"] = prefix + messages[0]["content"]

        # ---------- 思维链 ----------
        if chain_of_thought:
            suffix = COT_SUFFIX_ZH if lang == "zh" else COT_SUFFIX_EN
            messages[0]["content"] = messages[0]["content"] + suffix

        # ---------- 精简输出（仅 edit 模式生效） ----------
        if concise_output and mode_en == "edit":
            suffix = CONCISE_SUFFIX_ZH if lang == "zh" else CONCISE_SUFFIX_EN
            messages[0]["content"] = messages[0]["content"] + suffix
        elif concise_output and mode_en == "t2i":
            print("[Qwen2.1PE2.0] T2I 模式下精简输出自动忽略（与 t2i 的 300-500 词要求冲突）")

        # ---------- 硬严格（与思维链互斥） ----------
        effective_strict = strict_schema
        if strict_schema and chain_of_thought:
            print("[Qwen2.1PE2.0] 硬严格与思维链冲突，已自动关闭硬严格")
            effective_strict = False

        extra_params = None
        if effective_strict:
            try:
                sch = _get_schema_loader().get(mode_en, subtask_path)
                extra_params = {
                    "response_format": {
                        "type": "json_object",
                        "schema": json.dumps(sch, ensure_ascii=False),
                    }
                }
            except Exception as e:
                print(f"[Qwen2.1PE2.0] 加载 schema 失败，跳过硬严格：{e}")

        # ---------- 采样参数：widget 值即实际值；-1 = 跟随加载器 ----------
        profile = get_profile("generic_edit" if mode_en == "edit" else "generic_t2i")

        def _resolve(widget_val, loader_key, fallback):
            if widget_val == -1:
                loader_val = llm.config.get(loader_key) if llm and hasattr(llm, "config") else None
                return loader_val if loader_val is not None else fallback
            return widget_val

        eff_temperature = _resolve(temperature, "temperature", 1.0)
        eff_max_tokens = _resolve(max_new_tokens, "max_tokens", 24000)

        if seed == -1:
            loader_seed = llm.config.get("seed") if llm and hasattr(llm, "config") else None
            eff_seed = loader_seed if loader_seed is not None else 0
        else:
            eff_seed = seed

        print(
            f"[Qwen2.1PE2.0] 采样：temperature={eff_temperature} "
            f"presence_penalty={profile.presence_penalty} "
            f"top_p={profile.top_p} top_k={profile.top_k} min_p={profile.min_p} "
            f"max_new_tokens={eff_max_tokens} seed={eff_seed}",
            flush=True,
        )

        # ---------- 第一次生成 ----------
        raw = _call_llm(llm, messages,
                        max_tokens=eff_max_tokens,
                        temperature=eff_temperature,
                        seed=eff_seed,
                        top_p=profile.top_p,
                        top_k=profile.top_k,
                        min_p=profile.min_p,
                        presence_penalty=profile.presence_penalty,
                        extra_params=extra_params)

        raw = re.sub(r"<think>.*?(?:</think>|$)", "", raw or "",
                     flags=re.DOTALL).strip()

        parsed = parse_answer(raw, profile)

        result = {
            "rewritten_prompt": parsed["positive_prompt"],
            "wh_ratio": parsed["wh_ratio"],
            "ratio_follow": parsed["ratio_follow"] if mode_en == "edit" else "",
        }
        result = normalize(result, subtask_path)

        # ---------- 自我反思 ----------
        if self_reflect:
            if not parsed["parse_ok"]:
                reason = "parse_failed"
            else:
                reason = needs_retry(result, subtask_path, n_images)
                if (not reason
                        and mode_en == "edit"
                        and lang == "zh"
                        and _looks_english(result["rewritten_prompt"])):
                    reason = "language_drift"

            if reason:
                print(f"[Qwen2.1PE2.0] 自我反思触发：{reason}，准备重跑一次")

                reflect_messages = list(messages)
                reflect_messages.append({"role": "assistant", "content": raw})
                correction = _correction_for(reason, lang)
                reflect_messages.append({"role": "user", "content": correction})

                try:
                    raw2 = _call_llm(llm, reflect_messages,
                                     max_tokens=eff_max_tokens,
                                     temperature=eff_temperature,
                                     seed=eff_seed,
                                     top_p=profile.top_p,
                                     top_k=profile.top_k,
                                     min_p=profile.min_p,
                                     presence_penalty=profile.presence_penalty,
                                     extra_params=extra_params)
                    raw2 = re.sub(r"<think>.*?(?:</think>|$)", "", raw2 or "",
                                  flags=re.DOTALL).strip()
                    parsed2 = parse_answer(raw2, profile)
                    result2 = {
                        "rewritten_prompt": parsed2["positive_prompt"],
                        "wh_ratio": parsed2["wh_ratio"],
                        "ratio_follow": parsed2["ratio_follow"] if mode_en == "edit" else "",
                    }
                    result2 = normalize(result2, subtask_path)

                    if parsed2["parse_ok"] and result2["rewritten_prompt"]:
                        raw = raw2
                        result = result2
                        print(f"[Qwen2.1PE2.0] 自我反思完成，已采用第二次输出")
                    else:
                        print(f"[Qwen2.1PE2.0] 自我反思后仍不合格，保留第一次输出")
                except Exception as e:
                    print(f"[Qwen2.1PE2.0] 自我反思失败：{e}，保留第一次输出")

        # ---------- 兜底 ----------
        if not result["rewritten_prompt"]:
            result["rewritten_prompt"] = prompt
        if mode_en == "edit" and not result["wh_ratio"] and not result["ratio_follow"]:
            result["ratio_follow"] = "<image1>"

        return io.NodeOutput(
            result["rewritten_prompt"],
            result["wh_ratio"],
            result["ratio_follow"],
            raw or "",
        )


# ---------------------------------------------------------------------------
# 注册
# ---------------------------------------------------------------------------
class TextgenQwen2_1PE2Extension(ComfyExtension):
    @override
    async def get_node_list(self) -> list[type[io.ComfyNode]]:
        return [TextGenerateQwen2_1PE2]


async def comfy_entrypoint() -> TextgenQwen2_1PE2Extension:
    return TextgenQwen2_1PE2Extension()