"""Intent routing deterministico minimale per Senku.

Questo e' il primo step prima dell'Intent Agent LLM: fast-path sicuri per i
comandi ovvi, output strutturato e tool registry.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

from .normalizer import NormalizedInput, normalize_text
from .tools import TOOL_REGISTRY, ToolCall, ToolResult, execute_tool, resolve_app


@dataclass(frozen=True)
class TurnDecision:
    route: str
    normalized: NormalizedInput
    speak: str
    tool_call: ToolCall | None = None
    tool_result: ToolResult | None = None
    needs_llm: bool = False
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        return payload


_SEARCH_MARKERS = ["cerca", "cercami", "search", "trova"]
_OPEN_MARKERS = ["apri", "vai su", "lancia", "open"]


def _extract_query_after_marker(text: str, markers: list[str]) -> str | None:
    for marker in markers:
        pattern = rf"\b{re.escape(marker)}\b\s+(?P<query>.+)$"
        match = re.search(pattern, text)
        if match:
            query = match.group("query").strip()
            # pulizia di prefissi residui comuni
            query = re.sub(r"^(su|in|nel|nella)\s+", "", query).strip()
            return query or None
    return None


def _strip_service_from_query(query: str, service: str) -> str:
    query = re.sub(rf"\b{re.escape(service)}\b", " ", query).strip()
    query = re.sub(r"\s+", " ", query).strip()
    return query


def _make_tool_call(tool: str, args: dict[str, Any]) -> ToolCall:
    spec = TOOL_REGISTRY[tool]
    return ToolCall(
        tool=tool,
        args=args,
        risk=spec.risk,
        requires_confirmation=spec.requires_confirmation,
    )


def route_turn(raw_text: str, *, execute: bool = False) -> TurnDecision:
    """Route deterministico di un turno utente.

    `execute=False` produce dry-run senza effetti collaterali. Se `execute=True`,
    i tool low-risk vengono eseguiti dal registry.
    """

    normalized = normalize_text(raw_text)
    text = normalized.text

    # Fast-path YouTube search: "vai su youtube e cerca NBA Finals 2026".
    if "youtube" in text and any(marker in text for marker in _SEARCH_MARKERS):
        query = _extract_query_after_marker(text, _SEARCH_MARKERS)
        if query:
            query = _strip_service_from_query(query, "youtube")
        if query:
            call = _make_tool_call("youtube_search", {"query": query})
            result = execute_tool(call, dry_run=not execute)
            return TurnDecision(
                route="tool",
                normalized=normalized,
                tool_call=call,
                tool_result=result,
                speak=result.message,
                needs_llm=False,
                confidence=0.95,
            )

    # Fast-path Spotify search.
    if "spotify" in text and any(marker in text for marker in _SEARCH_MARKERS):
        query = _extract_query_after_marker(text, _SEARCH_MARKERS)
        if query:
            query = _strip_service_from_query(query, "spotify")
        if query:
            call = _make_tool_call("spotify_search", {"query": query})
            result = execute_tool(call, dry_run=not execute)
            return TurnDecision(
                route="tool",
                normalized=normalized,
                tool_call=call,
                tool_result=result,
                speak=result.message,
                needs_llm=False,
                confidence=0.93,
            )

    # Fast-path open app: "apri chrome", "vai su spotify".
    if any(marker in text for marker in _OPEN_MARKERS):
        resolved = resolve_app(text)
        if resolved:
            app_key, _ = resolved
            call = _make_tool_call("open_app", {"app": app_key})
            result = execute_tool(call, dry_run=not execute)
            return TurnDecision(
                route="tool",
                normalized=normalized,
                tool_call=call,
                tool_result=result,
                speak=result.message,
                needs_llm=False,
                confidence=0.9,
            )

    # Nessun fast-path: in futuro qui entra Intent Agent LLM leggero.
    return TurnDecision(
        route="llm",
        normalized=normalized,
        speak="Non ho ancora collegato l'Intent Agent LLM per questa richiesta.",
        tool_call=None,
        tool_result=None,
        needs_llm=True,
        confidence=0.2,
    )
