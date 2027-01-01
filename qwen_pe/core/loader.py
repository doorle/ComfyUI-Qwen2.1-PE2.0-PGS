#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""加载 system prompt + few-shot，构建发给 PE 的 messages。

不缓存 system：每次从磁盘读取。
`.txt` 改动立即生效，不需要重启 ComfyUI。
"""

from __future__ import annotations

import json
from pathlib import Path


class PromptLoader:
    def __init__(self, root: str = "prompts"):
        self.root = Path(root)

    def load_system(self, lang: str, mode: str, subtask: str) -> str:
        base = (self.root / lang / mode / "_base.txt").read_text(encoding="utf-8").strip()
        # 支持 "person/accessory_replace" 这类带子目录的 subtask
        parts = subtask.split("/")
        sub_path = self.root / lang / mode / Path(*parts).with_suffix(".txt")
        sub = sub_path.read_text(encoding="utf-8").strip()
        return base + "\n\n" + sub

    def load_fewshot(self, lang: str, mode: str, subtask: str) -> list[dict]:
        """加载 few-shot，只保留文本，不带图片。逐行容错，坏行跳过不中断。"""
        parts = subtask.split("/")
        name = parts[-1]
        sub_dir = Path(*parts[:-1]) if len(parts) > 1 else Path()
        path = self.root / lang / mode / sub_dir / "fewshot" / f"{name}.jsonl"
        if not path.is_file():
            return []
        msgs: list[dict] = []
        bad_lines: list[int] = []
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                ex = json.loads(line)
                user_text = ex["input"]["prompt"]
                output_obj = ex["output"]
            except Exception:
                bad_lines.append(i)
                continue
            msgs.append({"role": "user", "content": user_text})
            msgs.append({
                "role": "assistant",
                "content": json.dumps(output_obj, ensure_ascii=False),
            })
        if bad_lines:
            print(
                f"[PromptLoader] WARNING: {path.name} 有 {len(bad_lines)} 行解析失败，"
                f"已跳过：{bad_lines[:5]}",
                flush=True,
            )
        return msgs

    def _image_hint(self, lang: str, n: int) -> str:
        """本次输入图数量的硬提示。"""
        if n == 0:
            return ""
        if lang == "en":
            if n == 1:
                return ("[Input: 1 image this round. Refer to it naturally "
                        "(\"the image\"), do NOT use <image1> tags.]\n\n")
            tags = ", ".join(f"<image{i}>" for i in range(1, n + 1))
            return (f"[Input: {n} images this round, in the given order. "
                    f"Refer to them strictly as {tags}. "
                    f"Image 1 is <image1>, image 2 is <image2>, and so on. "
                    f"NEVER write every image as <image1>. "
                    f"NEVER skip any image -- every single one of the {n} images "
                    f"must be explicitly declared in the output with its own <imageN> tag.]\n\n")
        # zh
        if n == 1:
            return "[本次输入：1 张图。用自然指代（「图像」「画面中」），不要用 <image1> 标签。]\n\n"
        tags = "、".join(f"<image{i}>" for i in range(1, n + 1))
        return (f"[本次输入：{n} 张图，按传入顺序分别用 {tags} 指代。"
                f"第 1 张图是 <image1>，第 2 张图是 <image2>，以此类推。"
                f"禁止把所有图都写成 <image1>；"
                f"禁止遗漏任何一张——{n} 张图的每一张都必须在输出里被明确声明它提供什么。]\n\n")

    def build_messages(self, lang: str, mode: str, subtask: str,
                       user_prompt: str, image_uris: list[str],
                       use_fewshot: bool = True) -> list[dict]:
        system = self.load_system(lang, mode, subtask)

        # 把图片数量提示拼到 system 末尾（约束力最强）
        hint = self._image_hint(lang, len(image_uris))
        if hint:
            system = system + "\n\n" + hint

        messages = [{"role": "system", "content": system}]
        if use_fewshot:
            messages += self.load_fewshot(lang, mode, subtask)

        user_content: list[dict] = []
        for u in image_uris:
            user_content.append({"type": "image_url", "image_url": {"url": u}})
        user_content.append({"type": "text", "text": user_prompt})

        if len(user_content) == 1:
            messages.append({"role": "user", "content": user_prompt})
        else:
            messages.append({"role": "user", "content": user_content})
        return messages