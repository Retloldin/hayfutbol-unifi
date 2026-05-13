from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SyncState:
    last_destinations: list[str]


def load_state(path: str | Path) -> SyncState:
    state_path = Path(path)
    if not state_path.exists():
        return SyncState(last_destinations=[])
    data: dict[str, Any] = json.loads(state_path.read_text(encoding="utf-8"))
    return SyncState(last_destinations=list(data.get("last_destinations", [])))


def save_state(path: str | Path, state: SyncState) -> None:
    state_path = Path(path)
    state_path.write_text(
        json.dumps({"last_destinations": state.last_destinations}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
