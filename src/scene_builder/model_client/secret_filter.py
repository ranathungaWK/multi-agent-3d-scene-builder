"""Removes API keys from any text before it is saved or shown."""

from __future__ import annotations

import os
import re
from typing import Any

_KEY = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._-]{8,})")


def clean(text: str) -> str:
    text = _KEY.sub("[key removed]", text)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    return text.replace(key, "[key removed]") if len(key) >= 8 else text


def clean_all(value: Any) -> Any:
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, dict):
        return {k: clean_all(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_all(v) for v in value]
    return value
