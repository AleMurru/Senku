# Senku

Assistente personale AI vocale e operativo.

## Obiettivo

Senku è pensato come un assistente personale modulare:

- voce naturale tramite ElevenLabs o STT/TTS locale;
- router multi-agente;
- knowledge base personale;
- coding agent;
- web research;
- automazioni locali sicure;
- stato persistente in `state/`;
- conferma obbligatoria per azioni verso il mondo.

## Stato

Questo repository contiene solo i file essenziali del progetto e le roadmap.
Sono esclusi intenzionalmente:

- `.env` e segreti;
- modelli STT binari;
- log/test audio;
- briefing personali;
- handoff e diario completi;
- PDF/immagini di riferimento non necessari.

## File principali

- `Roadmap_pi.md` — roadmap nuova per Senku multi-agente.
- `ROADMAP.md` — roadmap tecnica storica del prototipo.
- `AGENTS.md` — regole operative dell'agente.
- `core/senku_core/` — Senku Core API, normalizer, intent routing e tool registry sicuro.
- `bin/` — script launcher/router legacy.
- `stt/listen.ps1` — input vocale locale con whisper.cpp.
- `voice/speak.ps1` — output vocale ElevenLabs.
- `config/apps.json` — whitelist app locali.
- `state/` — stato persistente sanitizzato.

## Senku Core — avvio sviluppo

Installa dipendenze:

```powershell
cd "C:\Users\aless\OneDrive\Desktop\Senku"
py -m pip install -r requirements.txt
```

Esegui i test core:

```powershell
py -m unittest discover -s tests
```

Avvia API locale:

```powershell
py -m uvicorn core.senku_core.api:app --reload
```

Endpoint principali:

- `GET /health`
- `POST /turn`

Esempio dry-run, senza aprire davvero il browser:

```json
{
  "text": "vai su youtube e cerca NBA Finals 2026",
  "execute": false,
  "confirmed": false
}
```

Test rapido senza API HTTP:

```powershell
py -m core.senku_core.cli "vai su youtube e cerca NBA Finals 2026"
```

Fallback Intent Agent LLM opzionale:

```powershell
# richiede SENKU_INTENT_API_KEY oppure CEREBRAS_API_KEY nell'ambiente
py -m core.senku_core.cli "metti highlights nba finals su youtube" --use-llm
```

Esecuzione reale di tool low-risk:

```powershell
py -m core.senku_core.cli "vai su youtube e cerca NBA Finals 2026" --execute
```

Per azioni future rischiose o marcate come conferma obbligatoria:

```powershell
py -m core.senku_core.cli "azione rischiosa" --execute --confirmed
```

Ogni turno CLI/API viene loggato in JSONL in:

```text
logs/senku-core.jsonl
```

`logs/` e' ignorata da Git.

Regola di sicurezza: anche con LLM attivo, Senku accetta solo tool registrati nel tool registry. Il modello non puo' generare comandi shell arbitrari.

## Nota sul nome

Il progetto nasce come Jarvis e viene rinominato in Senku. Alcuni riferimenti legacy a “Jarvis” possono essere ancora presenti nei file tecnici e saranno ripuliti in una fase successiva.
