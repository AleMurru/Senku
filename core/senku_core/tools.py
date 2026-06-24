"""Tool registry sicuro per Senku.

L'LLM/Intent Agent puo' scegliere solo tool dichiarati qui. L'esecuzione reale
rimane codice deterministico nostro, con schema e policy esplicite.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import os
import platform
import subprocess
from typing import Any
from urllib.parse import quote_plus

from .policy import assess_tool_call


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_APPS_PATH = PROJECT_ROOT / "config" / "apps.json"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    risk: str = "low"
    requires_confirmation: bool = False
    args_schema: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: dict[str, Any]
    risk: str = "low"
    requires_confirmation: bool = False


@dataclass(frozen=True)
class ToolResult:
    success: bool
    message: str
    data: dict[str, Any] = field(default_factory=dict)


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "open_app": ToolSpec(
        name="open_app",
        description="Apre una app locale presente nella whitelist config/apps.json.",
        risk="low",
        requires_confirmation=False,
        args_schema={"app": "string"},
    ),
    "youtube_search": ToolSpec(
        name="youtube_search",
        description="Apre YouTube sui risultati di ricerca per una query.",
        risk="low",
        requires_confirmation=False,
        args_schema={"query": "string"},
    ),
    "spotify_search": ToolSpec(
        name="spotify_search",
        description="Apre Spotify Web sui risultati di ricerca per una query.",
        risk="low",
        requires_confirmation=False,
        args_schema={"query": "string"},
    ),
}


def load_apps(apps_path: Path = DEFAULT_APPS_PATH) -> dict[str, Any]:
    with apps_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return payload.get("apps", {})


def resolve_app(text: str, apps: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]] | None:
    """Risolve una app dalla whitelist usando key e alias.

    Se piu' alias matchano, vince il match piu' lungo.
    """

    apps = apps or load_apps()
    lowered = f" {text.lower()} "
    candidates: list[tuple[int, str, dict[str, Any]]] = []

    for key, spec in apps.items():
        aliases = [key, *spec.get("aliases", [])]
        for alias in aliases:
            alias_norm = f" {str(alias).lower()} "
            if alias_norm in lowered:
                candidates.append((len(alias_norm), key, spec))

    if not candidates:
        return None

    _, key, spec = max(candidates, key=lambda item: item[0])
    return key, spec


def build_youtube_url(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query.strip())}"


def build_spotify_url(query: str) -> str:
    return f"https://open.spotify.com/search/{quote_plus(query.strip())}"


def _open_target(target: str) -> None:
    system = platform.system().lower()
    if system == "windows":
        os.startfile(target)  # type: ignore[attr-defined]
    elif system == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


def _start_process(target: str) -> None:
    subprocess.Popen([target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def execute_tool(call: ToolCall, *, dry_run: bool = True, confirmed: bool = False) -> ToolResult:
    """Esegue un tool registrato dopo policy check.

    Default `dry_run=True` per sicurezza: l'API puo' pianificare senza effetti
    collaterali. Il voice layer potra' passare `execute=true` quando l'azione e'
    intenzionale e autorizzata.
    """

    policy = assess_tool_call(call, TOOL_REGISTRY, dry_run=dry_run, confirmed=confirmed)
    policy_payload = {
        "allowed": policy.allowed,
        "reason": policy.reason,
        "risk": policy.risk,
        "requires_confirmation": policy.requires_confirmation,
        "dry_run": policy.dry_run,
    }

    if not policy.allowed:
        return ToolResult(False, policy.reason, {"tool": call.tool, "policy": policy_payload})

    if call.tool not in TOOL_REGISTRY:
        return ToolResult(False, f"Tool non registrato: {call.tool}", {"tool": call.tool, "policy": policy_payload})

    if call.tool == "youtube_search":
        query = str(call.args.get("query", "")).strip()
        if not query:
            return ToolResult(False, "Query YouTube vuota.", {})
        url = build_youtube_url(query)
        if not dry_run:
            _open_target(url)
        return ToolResult(True, f"Ho {'preparato' if dry_run else 'aperto'} YouTube e cercato {query}.", {"url": url, "query": query, "policy": policy_payload})

    if call.tool == "spotify_search":
        query = str(call.args.get("query", "")).strip()
        if not query:
            return ToolResult(False, "Query Spotify vuota.", {})
        url = build_spotify_url(query)
        if not dry_run:
            _open_target(url)
        return ToolResult(True, f"Ho {'preparato' if dry_run else 'aperto'} Spotify e cercato {query}.", {"url": url, "query": query, "policy": policy_payload})

    if call.tool == "open_app":
        app = str(call.args.get("app", "")).strip().lower()
        apps = load_apps()
        if app not in apps:
            return ToolResult(False, f"App non presente nella whitelist: {app}", {"app": app})
        spec = apps[app]
        target = str(spec.get("target", "")).strip()
        label = str(spec.get("label", app))
        if not target:
            return ToolResult(False, f"Target mancante per app: {app}", {"app": app})
        if not dry_run:
            _start_process(target)
        return ToolResult(True, f"Ho {'preparato' if dry_run else 'aperto'} {label}.", {"app": app, "target": target, "label": label, "policy": policy_payload})

    return ToolResult(False, f"Tool non implementato: {call.tool}", {"tool": call.tool})
