#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""加载子任务 JSON Schema。"""

from __future__ import annotations

import json
from pathlib import Path


class SchemaLoader:
    def __init__(self, root: str = "schemas"):
        self.root = Path(root)
        self._cache: dict[str, dict] = {}

    def get(self, mode: str, subtask: str) -> dict:
        key = f"{mode}/{subtask}"
        if key in self._cache:
            return self._cache[key]
        path = self.root / mode / f"{subtask}.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        self._cache[key] = schema
        return schema