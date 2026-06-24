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
- `bin/` — script launcher/router.
- `stt/listen.ps1` — input vocale locale con whisper.cpp.
- `voice/speak.ps1` — output vocale ElevenLabs.
- `config/apps.json` — whitelist app locali.
- `state/` — stato persistente sanitizzato.

## Nota sul nome

Il progetto nasce come Jarvis e viene rinominato in Senku. Alcuni riferimenti legacy a “Jarvis” possono essere ancora presenti nei file tecnici e saranno ripuliti in una fase successiva.
