"""API locale Senku Core.

Avvio sviluppo:
    uvicorn core.senku_core.api:app --reload
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from . import __version__
from .event_log import log_event, new_event_id
from .intent import route_turn
from .tools import TOOL_REGISTRY


app = FastAPI(title="Senku Core", version=__version__)


class TurnRequest(BaseModel):
    text: str = Field(..., min_length=1)
    source: str = "manual"
    language: str | None = None
    execute: bool = False
    confirmed: bool = False
    use_llm: bool = False


class TurnResponse(BaseModel):
    route: str
    speak: str
    needs_llm: bool
    confidence: float
    normalized: dict[str, Any]
    tool_call: dict[str, Any] | None = None
    tool_result: dict[str, Any] | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "senku-core",
        "version": __version__,
        "tools": sorted(TOOL_REGISTRY.keys()),
    }


@app.post("/turn", response_model=TurnResponse)
def turn(request: TurnRequest) -> dict[str, Any]:
    event_id = new_event_id()
    log_event(
        "turn_request",
        {
            "text": request.text,
            "source": request.source,
            "language": request.language,
            "execute": request.execute,
            "confirmed": request.confirmed,
            "use_llm": request.use_llm,
        },
        event_id=event_id,
    )
    decision = route_turn(
        request.text,
        execute=request.execute,
        confirmed=request.confirmed,
        use_llm=request.use_llm,
    )
    payload = decision.to_dict()
    log_event("turn_decision", payload, event_id=event_id)
    return payload
