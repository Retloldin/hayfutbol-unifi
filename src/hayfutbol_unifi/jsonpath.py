from __future__ import annotations

from copy import deepcopy
from typing import Any


def get_path(document: Any, path: str) -> Any:
    if not path:
        return document
    current = document
    for part in path.split("."):
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current[part]
    return current


def set_path(document: Any, path: str, value: Any) -> Any:
    if not path:
        return value
    clone = deepcopy(document)
    current = clone
    parts = path.split(".")
    for part in parts[:-1]:
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current.setdefault(part, {})
    last = parts[-1]
    if isinstance(current, list):
        current[int(last)] = value
    else:
        current[last] = value
    return clone
