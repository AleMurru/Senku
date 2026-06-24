"""Intent Agent leggero per Senku.

Obiettivo: una sola chiamata LLM che restituisce JSON strutturato, validato
contro il tool registry sicuro. Il fast-path deterministico resta sempre prima:
questo modulo viene usato solo quando le regole semplici non bastano.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
from typing import Any, Protocol
from urllib import error, request

from .tools import TOOL_REGISTRY


class IntentAgentError(RuntimeError):
    """Errore non fatale dell'Intent Agent."""


@dataclass(frozen=True)
class IntentPlan:
    type: str
    speak: str
    tool: str | None = None
    args: dict[str, Any] | None = None
    confidence: float = 0.0


class IntentAgent(Protocol):
    def decide(self, *, raw_text: str, normalized_text: str) -> IntentPlan:
        ...


_SYSTEM_PROMPT = """Sei l'Intent Agent di Senku.
Devi trasformare una richiesta utente in UNA decisione JSON.

Regole:
- Rispondi SOLO con JSON valido, senza markdown.
- Puoi scegliere solo tool presenti nella lista.
- Non inventare tool.
- Non generare comandi shell.
- Se la richiesta non richiede tool, usa type='answer' con una risposta breve.
- Se manca un dato essenziale, usa type='clarify'.
- Azioni verso il mondo esterno devono essere conservative.

Schema:
{
  "type": "tool_call" | "answer" | "clarify",
  "tool": "nome_tool_o_null",
  "args": {},
  "speak": "frase breve da dire all'utente",
  "confidence": 0.0
}
"""


def _tool_manifest() -> list[dict[str, Any]]:
    manifest: list[dict[str, Any]] = []
    for spec in TOOL_REGISTRY.values():
        manifest.append(
            {
                "name": spec.name,
                "description": spec.description,
                "risk": spec.risk,
                "requires_confirmation": spec.requires_confirmation,
                "args_schema": spec.args_schema,
            }
        )
    return manifest


def build_intent_messages(*, raw_text: str, normalized_text: str) -> list[dict[str, str]]:
    tools_json = json.dumps(_tool_manifest(), ensure_ascii=False, indent=2)
    user_payload = {
        "raw_text": raw_text,
        "normalized_text": normalized_text,
        "available_tools": _tool_manifest(),
    }
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Tool disponibili:\n"
            + tools_json
            + "\n\nRichiesta:\n"
            + json.dumps(user_payload, ensure_ascii=False),
        },
    ]


def _extract_json_object(content: str) -> dict[str, Any]:
    text = content.strip()

    # Tolleranza per modelli che ignorano "no markdown".
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    if not text.startswith("{"):
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise IntentAgentError("La risposta LLM non contiene un oggetto JSON.")
        text = text[start : end + 1]

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IntentAgentError(f"JSON Intent Agent non valido: {exc}") from exc

    if not isinstance(payload, dict):
        raise IntentAgentError("Il JSON Intent Agent non e' un oggetto.")
    return payload


def parse_intent_plan(content: str) -> IntentPlan:
    payload = _extract_json_object(content)

    plan_type = str(payload.get("type", "")).strip().lower()
    if plan_type not in {"tool_call", "answer", "clarify"}:
        raise IntentAgentError(f"type Intent Agent non valido: {plan_type}")

    tool = payload.get("tool")
    if tool is not None:
        tool = str(tool).strip()
        if not tool:
            tool = None

    args = payload.get("args") or {}
    if not isinstance(args, dict):
        raise IntentAgentError("args Intent Agent deve essere un oggetto.")

    speak = str(payload.get("speak", "")).strip()
    confidence_raw = payload.get("confidence", 0.0)
    try:
        confidence = float(confidence_raw)
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    if plan_type == "tool_call":
        if tool not in TOOL_REGISTRY:
            raise IntentAgentError(f"Tool non ammesso dall'Intent Agent: {tool}")
    else:
        tool = None
        args = {}

    if not speak:
        if plan_type == "tool_call" and tool:
            speak = f"Eseguo {tool}."
        elif plan_type == "clarify":
            speak = "Mi serve un dettaglio in piu'."
        else:
            speak = "Ho capito."

    return IntentPlan(type=plan_type, tool=tool, args=args, speak=speak, confidence=confidence)


@dataclass(frozen=True)
class OpenAICompatibleIntentAgent:
    """Intent Agent via endpoint OpenAI-compatible.

    Variabili ambiente supportate:
    - SENKU_INTENT_BASE_URL, default: https://api.cerebras.ai/v1
    - SENKU_INTENT_API_KEY
    - SENKU_INTENT_MODEL, default: gpt-oss-120b
    - SENKU_INTENT_TIMEOUT_SECONDS, default: 12
    """

    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 12.0

    @classmethod
    def from_env(cls) -> "OpenAICompatibleIntentAgent":
        api_key = os.environ.get("SENKU_INTENT_API_KEY") or os.environ.get("CEREBRAS_API_KEY")
        if not api_key:
            raise IntentAgentError("SENKU_INTENT_API_KEY/CEREBRAS_API_KEY mancante.")

        base_url = os.environ.get("SENKU_INTENT_BASE_URL") or os.environ.get("CEREBRAS_BASE_URL") or "https://api.cerebras.ai/v1"
        model = os.environ.get("SENKU_INTENT_MODEL") or os.environ.get("CEREBRAS_MODEL") or "gpt-oss-120b"
        timeout_raw = os.environ.get("SENKU_INTENT_TIMEOUT_SECONDS", "12")
        try:
            timeout = float(timeout_raw)
        except ValueError:
            timeout = 12.0

        return cls(base_url=base_url.rstrip("/"), api_key=api_key, model=model, timeout_seconds=timeout)

    def decide(self, *, raw_text: str, normalized_text: str) -> IntentPlan:
        payload = {
            "model": self.model,
            "messages": build_intent_messages(raw_text=raw_text, normalized_text=normalized_text),
            "temperature": 0.0,
            "max_tokens": 300,
        }

        # Alcuni reasoning model, incluso gpt-oss su Cerebras, possono restituire
        # contenuto vuoto se il budget token e' troppo basso senza reasoning_effort.
        if "gpt-oss" in self.model:
            payload["reasoning_effort"] = "low"

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise IntentAgentError(f"Errore HTTP Intent Agent {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise IntentAgentError(f"Errore rete Intent Agent: {exc}") from exc

        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"].get("content", "")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise IntentAgentError("Risposta provider Intent Agent non riconosciuta.") from exc

        if not content:
            raise IntentAgentError("Risposta Intent Agent vuota.")

        return parse_intent_plan(content)
