#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后处理 + 重试判定。"""

from __future__ import annotations

import re

RATIO_IN_PROMPT = re.compile(r"\b\d+:\d+\b|\b\d{3,4}[x×]\d{3,4}\b|\b[248]K\b", re.I)
IMAGE_TAG = re.compile(r"<image\d+>")
MIXED_QUOTE = re.compile(
    r'"[^"]*[\u4e00-\u9fff][^"]*[a-zA-Z][^"]*"'
    r'|"[^"]*[a-zA-Z][^"]*[\u4e00-\u9fff][^"]*"'
)


def needs_retry(result: dict, subtask: str, n_images: int) -> str | None:
    prompt = result.get("rewritten_prompt", "")
    if RATIO_IN_PROMPT.search(prompt):
        return "ratio_in_prompt"
    if n_images >= 2 and not IMAGE_TAG.search(prompt):
        return "missing_image_tag"
    if n_images == 1 and IMAGE_TAG.search(prompt):
        return "unexpected_image_tag"
    if MIXED_QUOTE.search(prompt):
        return "mixed_quote_language"
    wh = result.get("wh_ratio", "")
    rf = result.get("ratio_follow", "")
    if bool(wh) == bool(rf):
        return "ratio_mutual_exclusion"
    return None


def normalize(result: dict, subtask: str) -> dict:
    wh = (result.get("wh_ratio") or "").strip()
    rf = (result.get("ratio_follow") or "").strip()
    if wh and rf:
        wh = ""
    result["wh_ratio"] = wh
    result["ratio_follow"] = rf

    if subtask in ("transparent", "transparent/cutout"):
        p = result["rewritten_prompt"]
        if "This is an RGBA image with transparency" not in p:
            p = "This is an RGBA image with transparency. " + p
        if "The image has alpha channel and the background is transparent" not in p:
            p = p.rstrip(". ") + ". The image has alpha channel and the background is transparent."
        result["rewritten_prompt"] = p
    return result