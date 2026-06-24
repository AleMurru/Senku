"""Policy engine per le azioni di Senku.

La policy e' separata dal routing: anche se un Intent Agent propone un tool,
l'esecuzione passa sempre da queste regole.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


RISK_ORDER = {
    "none": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    risk: str
    requires_confirmation: bool
    dry_run: bool


def assess_tool_call(call: Any, registry: dict[str, Any], *, dry_run: bool, confirmed: bool = False) -> PolicyDecision:
    """Valuta se un tool puo' essere eseguito.

    Regole iniziali:
    - tool sconosciuto: deny;
    - dry-run: allowed, perche' non produce effetti collaterali;
    - tool con `requires_confirmation`: serve `confirmed=True`;
    - rischio high/critical: serve `confirmed=True` anche se il tool dimentica il flag;
    - low/medium senza conferma esplicita: allowed per ora.
    """

    spec = registry.get(call.tool)
    if spec is None:
        return PolicyDecision(
            allowed=False,
            reason=f"Tool non registrato: {call.tool}",
            risk="unknown",
            requires_confirmation=True,
            dry_run=dry_run,
        )

    risk = spec.risk
    requires_confirmation = spec.requires_confirmation or RISK_ORDER.get(risk, 99) >= RISK_ORDER["high"]

    if dry_run:
        return PolicyDecision(
            allowed=True,
            reason="Dry-run consentito: nessuna azione reale eseguita.",
            risk=risk,
            requires_confirmation=requires_confirmation,
            dry_run=True,
        )

    if requires_confirmation and not confirmed:
        return PolicyDecision(
            allowed=False,
            reason="Azione bloccata: serve conferma esplicita.",
            risk=risk,
            requires_confirmation=True,
            dry_run=False,
        )

    return PolicyDecision(
        allowed=True,
        reason="Azione consentita dalla policy.",
        risk=risk,
        requires_confirmation=requires_confirmation,
        dry_run=False,
    )
