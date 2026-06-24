"""CLI minimale per testare Senku Core senza avviare FastAPI.

Esempi:
    py -m core.senku_core.cli "vai su youtube e cerca NBA Finals 2026"
    py -m core.senku_core.cli "metti highlights NBA su youtube" --use-llm
    py -m core.senku_core.cli "apri chrome" --execute
"""

from __future__ import annotations

import argparse
import json

from .event_log import log_event, new_event_id
from .intent import route_turn


def main() -> int:
    parser = argparse.ArgumentParser(description="Testa un turno Senku Core.")
    parser.add_argument("text", help="Testo utente gia' trascritto.")
    parser.add_argument("--execute", action="store_true", help="Esegue davvero i tool low-risk invece del dry-run.")
    parser.add_argument("--confirmed", action="store_true", help="Marca il turno come confermato dall'utente per azioni rischiose.")
    parser.add_argument("--use-llm", action="store_true", help="Abilita fallback Intent Agent LLM via env.")
    parser.add_argument("--no-log", action="store_true", help="Non scrive eventi JSONL in logs/.")
    args = parser.parse_args()

    event_id = new_event_id()
    if not args.no_log:
        log_event(
            "turn_request",
            {
                "text": args.text,
                "source": "cli",
                "execute": args.execute,
                "confirmed": args.confirmed,
                "use_llm": args.use_llm,
            },
            event_id=event_id,
        )

    decision = route_turn(args.text, execute=args.execute, confirmed=args.confirmed, use_llm=args.use_llm)
    payload = decision.to_dict()
    if not args.no_log:
        log_event("turn_decision", payload, event_id=event_id)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
