"""CLI minimale per testare Senku Core senza avviare FastAPI.

Esempi:
    py -m core.senku_core.cli "vai su youtube e cerca NBA Finals 2026"
    py -m core.senku_core.cli "metti highlights NBA su youtube" --use-llm
    py -m core.senku_core.cli "apri chrome" --execute
"""

from __future__ import annotations

import argparse
import json

from .intent import route_turn


def main() -> int:
    parser = argparse.ArgumentParser(description="Testa un turno Senku Core.")
    parser.add_argument("text", help="Testo utente gia' trascritto.")
    parser.add_argument("--execute", action="store_true", help="Esegue davvero i tool low-risk invece del dry-run.")
    parser.add_argument("--use-llm", action="store_true", help="Abilita fallback Intent Agent LLM via env.")
    args = parser.parse_args()

    decision = route_turn(args.text, execute=args.execute, use_llm=args.use_llm)
    print(json.dumps(decision.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
