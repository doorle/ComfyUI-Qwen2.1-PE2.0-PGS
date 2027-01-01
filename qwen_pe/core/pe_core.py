#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen2.1 PE 2.0 核心 profile 与输出记录。采样参数对齐官方 production setting。"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import json_repair  # type: ignore
except ImportError:
    json_repair = None


@dataclass(frozen=True)
class Profile:
    name: str
    takes_images: bool
    has_ratio_follow: bool
    temperature: float = 1.0
    top_p: float = 0.95
    top_k: int = 20
    min_p: float = 0.0
    presence_penalty: float = 0.0
    max_new_tokens: int = 4096
    image_max_pixels: int = 1024 * 1024


PROFILES: dict[str, Profile] = {
    "generic_t2i": Profile(
        name="generic_t2i",
        takes_images=False,
        has_ratio_follow=False,
        temperature=1.0,
        top_p=0.95,
        top_k=20,
        min_p=0.0,
        presence_penalty=1.5,
        max_new_tokens=16256,
    ),
    "generic_edit": Profile(
        name="generic_edit",
        takes_images=True,
        has_ratio_follow=True,
        temperature=1.0,
        top_p=0.95,
        top_k=20,
        min_p=0.0,
        presence_penalty=0.0,
        max_new_tokens=24000,
    ),
}


def get_profile(task: str) -> Profile:
    try:
        return PROFILES[task]
    except KeyError:
        raise SystemExit(f"unknown task {task!r}; choose {sorted(PROFILES)}")


def load_system_prompt(explicit: str | None, ckpt: str | None) -> str:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise SystemExit(f"--system-prompt {explicit!r} is not a file")
        return p.read_text(encoding="utf-8").strip()
    if ckpt:
        p = Path(ckpt) / "system_prompt.txt"
        if p.is_file():
            return p.read_text(encoding="utf-8").strip()
    raise SystemExit("no system prompt: pass --system-prompt <file>")


def load_cases(input_path: Path, limit: int = 0) -> list[dict[str, Any]]:
    with open(input_path, encoding="utf-8") as f:
        cases = [json.loads(line) for line in f if line.strip()]
    if limit:
        cases = cases[:limit]
    for i, case in enumerate(cases):
        if "prompt" not in case:
            raise SystemExit(f"line {i+1} of {input_path} has no 'prompt'")
        case.setdefault("id", str(i))
        case.setdefault("input_images", [])
        case.setdefault("task_type", "")
    return cases


def resolve_image_paths(case: dict[str, Any], base_dir: Path,
                        profile: Profile) -> list[Path]:
    raw = case.get("input_images") or []
    if not profile.takes_images:
        if raw:
            raise SystemExit(f"case {case['id']!r}: t2i takes no images")
        return []
    if not raw:
        raise SystemExit(f"case {case['id']!r}: edit needs >=1 image")
    paths = [Path(p) if Path(p).is_absolute() else base_dir / p for p in raw]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise SystemExit(f"case {case['id']!r}: missing {missing}")
    return paths


def load_image(path: Path, max_pixels: int):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if max_pixels and w * h > max_pixels:
        s = (max_pixels / float(w * h)) ** 0.5
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    return im


def build_messages(system_prompt: str, user_prompt: str,
                   images: list[Any] | None = None) -> list[dict[str, Any]]:
    user_content: list[dict[str, Any]] = []
    for im in images or []:
        if isinstance(im, str):
            user_content.append({"type": "image_url", "image_url": {"url": im}})
        else:
            user_content.append({"type": "image", "image": im})
    user_content.append({"type": "text", "text": user_prompt})
    return [
        {"role": "system", "content": [{"type": "text", "text": system_prompt}]},
        {"role": "user", "content": user_content},
    ]


def split_thinking(text: str) -> tuple[str, str]:
    if "</think>" in text:
        think, _, answer = text.partition("</think>")
        if "<think>" in think:
            think = think.partition("<think>")[2]
        return think.strip(), answer.strip()
    if "<think>" in text:
        return text.partition("<think>")[2].strip(), ""
    return "", text.strip()


def _balanced_spans(answer: str) -> list[str]:
    spans: list[str] = []
    depth = 0
    start = -1
    in_str = False
    escaped = False
    for i, ch in enumerate(answer):
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start >= 0:
                spans.append(answer[start:i + 1])
    return spans


def _as_obj(candidate: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError:
        if json_repair is None:
            return None
        obj = json_repair.repair_json(candidate, return_objects=True)
        if isinstance(obj, list):
            obj = obj[0] if obj else None
    return obj if isinstance(obj, dict) else None


def parse_answer(answer: str, profile: Profile) -> dict[str, Any]:
    answer = (answer or "").strip()
    candidates = list(reversed(_balanced_spans(answer)))
    for candidate in candidates:
        obj = _as_obj(candidate)
        if obj is None:
            continue
        rewritten = obj.get("rewritten_prompt") or obj.get("rewrited_prompt")
        if not isinstance(rewritten, str) or not rewritten.strip():
            continue
        return {
            "positive_prompt": rewritten.strip(),
            "wh_ratio": str(obj.get("wh_ratio") or "").strip(),
            "ratio_follow": (str(obj.get("ratio_follow") or "").strip()
                             if profile.has_ratio_follow else ""),
            "parse_ok": True,
        }
    return {"positive_prompt": answer, "wh_ratio": "", "ratio_follow": "",
            "parse_ok": False}


OUTPUT_FIELDS = (
    "id", "task", "raw_prompt", "input_images", "task_type", "thinking",
    "positive_prompt", "negative_prompt", "wh_ratio", "ratio_follow", "parse_ok",
)


def build_record(case: dict[str, Any], thinking: str, answer: str,
                 profile: Profile) -> dict[str, Any]:
    parsed = parse_answer(answer, profile)
    record = {
        "id": case["id"],
        "task": profile.name,
        "raw_prompt": case["prompt"],
        "input_images": case.get("input_images", []),
        "task_type": case.get("task_type", ""),
        "thinking": thinking,
        "positive_prompt": parsed["positive_prompt"],
        "negative_prompt": "",
        "wh_ratio": parsed["wh_ratio"],
        "ratio_follow": parsed["ratio_follow"],
        "parse_ok": parsed["parse_ok"],
    }
    return {k: record[k] for k in OUTPUT_FIELDS}


def write_records(out_path: Path, records: list[dict[str, Any]]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + f".{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, out_path)


def report_parse_failures(records: list[dict[str, Any]]) -> int:
    bad = [r for r in records if not r.get("parse_ok")]
    if bad:
        ids = ", ".join(str(r["id"]) for r in bad[:10])
        more = f", ... (+{len(bad)-10})" if len(bad) > 10 else ""
        print(f"WARNING: {len(bad)}/{len(records)} failed to parse. ids: {ids}{more}",
              flush=True)
    else:
        print(f"Parsed {len(records)}/{len(records)} cleanly.", flush=True)
    return len(bad)