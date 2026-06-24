"""Structured event logging per Senku Core.

Scrive JSONL append-only in `logs/senku-core.jsonl` di default.
Il logger e' best-effort: non deve mai rompere il turno utente.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import os
from typing import Any
from uuid import uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_PATH = PROJECT_ROOT / "logs" / "senku-core.jsonl"


def new_event_id() -> str:
    return uuid4().hex


def get_log_path() -> Path:
    raw_path = os.environ.get("SENKU_LOG_PATH")
    if raw_path:
        return Path(raw_path).expanduser().resolve()
    return DEFAULT_LOG_PATH


def log_event(event_type: str, payload: dict[str, Any], *, event_id: str | None = None) -> None:
    """Scrive un evento JSONL.

    Non solleva eccezioni verso il chiamante: un problema di logging non deve
    impedire a Senku di rispondere.
    """

    event = {
        "id": event_id or new_event_id(),
        "ts": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        "payload": payload,
    }

    try:
        log_path = get_log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
    except Exception:
        # Logging best-effort intenzionale.
        return
