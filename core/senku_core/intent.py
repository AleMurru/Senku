"""Intent routing deterministico minimale per Senku.

Questo e' il primo step prima dell'Intent Agent LLM: fast-path sicuri per i
comandi ovvi, output strutturato e tool registry.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

from .intent_agent import IntentAgent, IntentAgentError, OpenAICompatibleIntentAgent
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


def route_turn(
    raw_text: str,
    *,
    execute: bool = False,
    confirmed: bool = False,
    use_llm: bool = False,
    intent_agent: IntentAgent | None = None,
) -> TurnDecision:
    """Route di un turno utente.

    Ordine:
    1. fast-path deterministici per comandi ovvi;
    2. se `use_llm=True`, Intent Agent leggero a singola chiamata;
    3. fallback sicuro `needs_llm=True`.

    `execute=False` produce dry-run senza effetti collaterali. Se `execute=True`,
    i tool vengono valutati dal policy engine. `confirmed=True` serve per azioni
    rischiose o marcate con conferma obbligatoria.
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
            result = execute_tool(call, dry_run=not execute, confirmed=confirmed)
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
            result = execute_tool(call, dry_run=not execute, confirmed=confirmed)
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
            result = execute_tool(call, dry_run=not execute, confirmed=confirmed)
            return TurnDecision(
                route="tool",
                normalized=normalized,
                tool_call=call,
                tool_result=result,
                speak=result.message,
                needs_llm=False,
                confidence=0.9,
            )

    # Nessun fast-path: opzionalmente entra Intent Agent LLM leggero.
    if use_llm:
        try:
            agent = intent_agent or OpenAICompatibleIntentAgent.from_env()
            plan = agent.decide(raw_text=raw_text, normalized_text=text)

            if plan.type == "tool_call" and plan.tool:
                call = _make_tool_call(plan.tool, plan.args or {})
                result = execute_tool(call, dry_run=not execute, confirmed=confirmed)
                speak = result.message if result.success else f"Non sono riuscito: {result.message}"
                return TurnDecision(
                    route="tool",
                    normalized=normalized,
                    tool_call=call,
                    tool_result=result,
                    speak=speak,
                    needs_llm=False,
                    confidence=plan.confidence,
                )

            return TurnDecision(
                route=plan.type,
                normalized=normalized,
                speak=plan.speak,
                tool_call=None,
                tool_result=None,
                needs_llm=False,
                confidence=plan.confidence,
            )
        except IntentAgentError as exc:
            return TurnDecision(
                route="llm_error",
                normalized=normalized,
                speak="Ho avuto un problema con l'Intent Agent. Posso riprovare o usare un comando piu' diretto.",
                tool_call=None,
                tool_result=ToolResult(False, str(exc), {"stage": "intent_agent"}),
                needs_llm=True,
                confidence=0.0,
            )

    return TurnDecision(
        route="llm",
        normalized=normalized,
        speak="Questa richiesta richiede l'Intent Agent LLM, ma al momento non e' abilitato.",
        tool_call=None,
        tool_result=None,
        needs_llm=True,
        confidence=0.2,
    )
