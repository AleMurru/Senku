# Roadmap_pi.md — Senku come agente personale multi-agente

**Data:** 2026-06-24  
**Obiettivo:** costruire il miglior Senku possibile: assistente vocale operativo, multi-agente, con knowledge base personale, capacità di ricerca web, coding, controllo app locali, automazioni e sicurezza forte.

> Nota legacy: il progetto nasce come “Jarvis”, quindi alcuni script/file possono ancora contenere quel nome. La rinomina completa è cosmetica e può essere fatta più avanti.

## Aggiornamenti decisioni recenti

- Nome progetto/repository: **Senku**.
- Voice strategy: **ElevenLabs Agent come voice layer principale se supporta bene webhook/tool calling**, mantenendo STT locale come fallback e banco di prova.
- STT: prima di fine-tuning, fare benchmark su modelli più efficienti e aggiungere normalizzazione/fuzzy matching. Il fine-tuning sulla voce è opzionale e solo dopo dati reali.
- Router: passare da classificatore + risposta separati a **Intent Agent leggero a singola chiamata** con output JSON/tool-call.
- Tooling: introdurre **tool registry sicuro**. L’LLM sceglie solo tool registrati; non genera shell libera.
- Pi/pi-agent: usarlo come harness per agenti specializzati, soprattutto coding/research, non come layer audio.

---

## 0. Visione sintetica

Senku non deve essere “un chatbot vocale”. Deve diventare un **sistema operativo personale AI**:

```text
ElevenLabs Agent / voice layer
  ↓
Jarvis Core locale
  ↓
Router multi-agente
  ├─ Agente conversazione veloce
  ├─ Agente knowledge base
  ├─ Agente coding
  ├─ Agente web research
  ├─ Agente automazioni locali
  ├─ Agente email/calendar
  └─ Agente supervisor/sicurezza
```

### Scelta architetturale principale
Usare **ElevenLabs come front-end vocale premium** e **Jarvis Core come backend operativo locale**.

**Motivazione:** ElevenLabs è probabilmente superiore per qualità vocale, turn-taking, latenza audio e multilingua. Però non deve diventare il cervello unico, perché Jarvis deve avere accesso controllato a file locali, Obsidian, codice, Gmail, app Windows, stato persistente e modelli diversi.

---

## 1. Principi guida

1. **Voce ≠ cervello**  
   La voce è un’interfaccia. Il cervello è il backend operativo.

2. **Multi-agente, non modello unico**  
   Non usare sempre Claude Opus/Codex per tutto. Usare modelli diversi in base al task.

3. **Routing prima dell’esecuzione**  
   Ogni richiesta vocale/testuale passa da un router che decide: chat, lettura, codice, web, app, email, ecc.

4. **Tool sicuri, non shell libera**  
   L’LLM non deve generare comandi arbitrari. Deve scegliere strumenti registrati e validati.

5. **Conferma obbligatoria per azioni verso il mondo**  
   Invio email, pubblicazione, pagamenti, cancellazioni e modifiche irreversibili richiedono conferma esplicita.

6. **Knowledge base con fonti**  
   Jarvis deve rispondere citando file/documenti sorgente quando usa la knowledge base.

7. **Strati verticali testabili**  
   Ogni blocco deve produrre valore subito ed essere validabile end-to-end.

---

## 2. Stato attuale del progetto

Già presenti:

- `AGENTS.md` con regole operative e sicurezza.
- `ROADMAP.md` come roadmap tecnica corrente.
- `state/commissioni.md` e `state/tasks.md` come stato persistente.
- Corsia veloce con Cerebras/Ollama tramite `bin/jarvis-chat.ps1`.
- Corsia pesante Codex tramite `bin/jarvis.ps1`.
- STT locale con whisper.cpp in `stt/listen.ps1`.
- TTS ElevenLabs in `voice/speak.ps1`.
- Loop vocale continuo in `bin/jarvis-loop.ps1`.
- Router `chat/read/action` in `bin/jarvis-router.ps1`.
- Whitelist app locali in `config/apps.json`.
- Daily triage email in `agents/daily-triage.md`.

Problemi aperti principali:

- Rate limit Cerebras: il router fa troppe chiamate ravvicinate.
- STT base a volte trascrive male i nomi delle app.
- Matching app troppo fragile.
- Serve un backend stabile invece di una catena di script.
- Serve integrare meglio ElevenLabs Agent come voice layer premium.

---

## 3. Architettura target

```text
[Utente parla]
  ↓
[ElevenLabs Agent oppure STT locale]
  ↓
[Jarvis Core API locale]
  ↓
[Supervisor + Router]
  ↓
[Agenti specializzati]
  ├─ Conversation Agent
  ├─ Knowledge Agent
  ├─ Coding Agent
  ├─ Research Agent
  ├─ Local Actions Agent
  ├─ Email/Calendar Agent
  └─ Memory/State Agent
  ↓
[Risposta testuale]
  ↓
[ElevenLabs TTS / Agent voice]
  ↓
[Jarvis parla]
```

### Motivazione
Questa architettura separa bene:

- latenza vocale;
- ragionamento pesante;
- accesso ai dati personali;
- automazioni locali;
- sicurezza;
- scelta dinamica del modello migliore.

È più robusta di un singolo agente monolitico.

---

## 4. Stack consigliato

### 4.1 Voice layer

**Scelta consigliata:** ElevenLabs Agent come front-end vocale principale, mantenendo lo STT locale come fallback.

**Motivazione:** la voce è una parte difficile da fare bene: latenza, naturalezza, interruzioni, multilingua, turn-taking. ElevenLabs può accelerare molto questa parte.

Fallback:

- `stt/listen.ps1` + whisper.cpp;
- `voice/speak.ps1` + ElevenLabs TTS diretto.

### 4.2 Jarvis Core

**Scelta consigliata:** servizio locale con API HTTP/WebSocket.

Possibili stack:

- **Python/FastAPI**: preferito per AI, RAG, embeddings, automazioni.
- TypeScript/Node: valido per API/web tooling, ma meno comodo per AI locale.

**Decisione consigliata:** Python/FastAPI come core, PowerShell solo per azioni Windows specifiche.

**Motivazione:** oggi gli script PowerShell sono ottimi per MVP, ma un agente ambizioso richiede uno stato runtime, logging, API, queue, retry, memoria e tool registry.

### 4.3 Modelli

Non usare un solo modello.

| Uso | Modello/servizio consigliato | Motivazione |
|---|---|---|
| Chat veloce | Cerebras / modello low-latency | Risposte rapide, costo basso |
| Coding operativo | Codex | Già integrato con filesystem, comandi, patch |
| Architettura/review complessa | Claude Opus 4.8 | Forte su ragionamento e design |
| Task medi | Claude Sonnet/Haiku o equivalente | Meno costoso di Opus |
| Knowledge base | modello + RAG | Deve citare fonti, non inventare |
| Web research | agente research dedicato | Ricerca, fonti, sintesi verificabile |

### 4.4 Knowledge base

**Scelta consigliata:** RAG locale su Obsidian vault + documenti.

Componenti:

- ingestion file `.md`, `.pdf`, `.txt`, codice;
- chunking;
- embeddings;
- vector DB;
- retrieval con citazioni.

Opzioni:

- Chroma: semplice per iniziare;
- LanceDB: buono locale/file-based;
- Qdrant: più robusto se il progetto cresce.

**Decisione consigliata iniziale:** LanceDB o Chroma locale.

**Motivazione:** passare tutta la vault nel prompt non scala. Serve recuperare solo i frammenti rilevanti e citare le fonti.

### 4.5 STT migliore + normalizzazione

**Scelta consigliata:** mantenere due ingressi possibili:

```text
A) Microfono → ElevenLabs Agent → testo → Senku Core
B) Microfono → STT locale → normalizzazione → Senku Core
```

Il ramo locale serve come fallback, controllo e benchmark. Prima di fine-tuning sulla voce, implementare:

- benchmark con frasi reali di Alessandro;
- confronto tra Whisper attuale, faster-whisper/CTranslate2, Parakeet/NeMo, eventuale cloud STT come ElevenLabs Scribe;
- normalizzazione post-STT:
  - alias app: `crommo/crome` → `chrome`, `iutub/you tube` → `youtube`;
  - numeri: `duemilaventisei` / `twenty twenty six` → `2026`;
  - comandi frequenti: `a pre crommo` → `apri chrome`;
  - fuzzy matching su app/tool registrati.

**Motivazione:** per Senku conta il successo del comando finale più della trascrizione perfetta. Il fine-tuning è costoso da mantenere e va valutato solo dopo un benchmark: potrebbe non servire se normalizzazione + modello migliore bastano.

### 4.6 Intent Agent leggero a singola chiamata

**Scelta consigliata:** sostituire il doppio passaggio `classifica → rispondi/esegui` con una sola chiamata a un modello leggero che produce JSON strutturato.

Esempio:

```json
{
  "type": "tool_call",
  "tool": "youtube_search",
  "args": { "query": "NBA Finals 2026" },
  "risk": "low",
  "requires_confirmation": false,
  "speak": "Ho aperto YouTube e cercato NBA Finals 2026."
}
```

Modelli candidati:

- Claude Haiku/Sonnet per intenti robusti;
- Cerebras o altro low-latency per costo/latenza;
- fallback deterministico per comandi ovvi (`youtube` + `cerca`, `apri` + app nota).

**Motivazione:** una sola chiamata riduce latenza, token, rate limit e punti di errore. Opus resta riservato a ragionamento alto, non al routing quotidiano.

### 4.7 Tool registry sicuro

**Scelta consigliata:** ogni azione deve essere un tool registrato con schema, rischio e policy di conferma.

Esempio:

```json
{
  "youtube_search": {
    "args_schema": { "query": "string" },
    "risk": "low",
    "requires_confirmation": false
  },
  "send_email": {
    "args_schema": { "to": "string", "subject": "string", "body": "string" },
    "risk": "high",
    "requires_confirmation": true
  }
}
```

**Motivazione:** l’LLM non deve mai generare comandi shell arbitrari. Deve scegliere solo tool validati. Il codice nostro esegue l’azione reale e applica permessi/conferme.

### 4.8 Pi/pi-agent come harness specializzato

**Scelta consigliata:** usare Pi dove porta valore: agenti di coding, research, sessioni persistenti, RPC/SDK e tool orchestration. Non usarlo come STT o voice layer.

**Motivazione:** Pi può evitare spawn continui e dare una struttura migliore ad agenti specializzati, ma non rende magicamente più veloce un modello pesante. Va usato come harness operativo, non come sostituto di ElevenLabs/STT.

---

## 5. Roadmap per fasi

## Fase 1 — Stabilizzare il Jarvis attuale

**Obiettivo:** rendere affidabile il prototipo esistente prima di aggiungere nuovi strati.

### Task

- [x] Ridurre il router a **una sola chiamata modello per turno** quando possibile — base implementata in `core/senku_core/intent.py`.
- [x] Introdurre **Intent Agent leggero** con output JSON/tool-call — contratto e backend OpenAI-compatible opzionale in `core/senku_core/intent_agent.py`.
- [x] Aggiungere fast-path deterministici per comandi ovvi: YouTube search, open app, Spotify search.
- [ ] Aggiungere retry/backoff su errori Cerebras/API `429`.
- [ ] In caso di errore, Senku deve parlare: “Ho avuto un problema di connessione/modello”, non stampare stack trace.
- [ ] Aggiungere fuzzy matching per app locali e tool.
- [x] Migliorare normalizzazione STT: `a pre crommo` → `apri chrome` — prima versione in `core/senku_core/normalizer.py`.
- [ ] Creare mini benchmark STT con 50–100 frasi reali di Alessandro.
- [ ] Confrontare Whisper attuale con almeno una alternativa più efficiente: faster-whisper, Parakeet/NeMo o ElevenLabs Scribe.
- [ ] Validare live: chat, lettura mail, apertura Chrome/Spotify/YouTube.

### Motivazione
Prima di migrare verso un sistema più ambizioso, il loop base deve essere stabile. Se il prototipo fallisce su rate limit o trascrizioni sporche, anche il sistema grande erediterà fragilità.

### Output atteso

- Router più robusto.
- Azioni locali affidabili.
- Error handling parlato.
- Test live superato.

---

## Fase 2 — Creare Jarvis Core locale

**Obiettivo:** trasformare gli script in un backend locale stabile.

### Task

- [x] Creare cartella `core/`.
- [~] Implementare API locale FastAPI:
  - [x] `POST /turn`
  - [x] `GET /health`
  - [ ] endpoint tool dedicati se serviranno (`/tool/open_app`, `/tool/web_search`, `/tool/kb_search`)
- [x] Spostare il router logico base da PowerShell a Python.
- [ ] Mantenere PowerShell solo come adapter per azioni Windows.
- [x] Introdurre logging strutturato JSONL (`core/senku_core/event_log.py`, output in `logs/senku-core.jsonl`).
- [x] Introdurre tool registry sicuro in Python (`core/senku_core/tools.py`).
- [x] Esporre endpoint unico `POST /turn` che riceve testo da qualunque input layer:
  - ElevenLabs Agent;
  - STT locale;
  - CLI/test manuali.

### Motivazione
Un backend API rende Jarvis collegabile a ElevenLabs Agent, script locali, UI futura, CLI, dashboard e altri agenti. È il passaggio da “script” a “sistema”.

### Output atteso

```text
ElevenLabs / CLI / loop locale → Jarvis Core API → agenti/tool
```

---

## Fase 3 — Integrare ElevenLabs Agent come front-end vocale

**Obiettivo:** usare ElevenLabs per la parte vocale premium, lasciando Jarvis Core come cervello operativo.

### Task

- [ ] Verificare capacità effettive di ElevenLabs Agent:
  - webhook/tool calling;
  - latenza;
  - multilingua;
  - interruption/barge-in;
  - gestione contesto.
- [ ] Creare endpoint Jarvis Core richiamabile da ElevenLabs.
- [ ] Definire schema tool:
  - `jarvis_ask`
  - `jarvis_open_app`
  - `jarvis_search_web`
  - `jarvis_search_kb`
  - `jarvis_code_task`
- [ ] Testare conversazione vocale completa ElevenLabs → Jarvis Core → ElevenLabs.
- [ ] Mantenere fallback locale se ElevenLabs non è disponibile.

### Motivazione
È il modo più probabile per ottenere voce fluida e naturale senza reinventare tutta la parte audio. Jarvis resta indipendente perché il cervello operativo è nostro.

### Output atteso

- Conversazione vocale naturale.
- Backend Jarvis richiamato come tool.
- Fallback locale preservato.

---

## Fase 4 — Knowledge Base personale con RAG

**Obiettivo:** Jarvis deve conoscere Obsidian e documenti personali con risposte citate.

### Task

- [ ] Creare indice locale della vault Obsidian in sola lettura.
- [ ] Supportare `.md`, `.txt`, `.pdf`.
- [ ] Implementare chunking e metadata:
  - path file;
  - titolo;
  - data modifica;
  - sezione;
  - tag se disponibili.
- [ ] Scegliere vector DB locale: Chroma/LanceDB/Qdrant.
- [ ] Implementare `kb_search(query)`.
- [ ] Implementare risposta con citazioni ai file.
- [ ] Aggiungere comando: “Da dove lo sai?” → mostra fonti.

### Motivazione
La knowledge base è uno dei vantaggi principali rispetto a un semplice agente vocale. Senza RAG, Jarvis o non sa nulla o inventa.

### Output atteso

- Jarvis risponde usando la vault.
- Ogni risposta importante cita fonti.
- Nessuna scrittura nella vault senza autorizzazione.

---

## Fase 5 — Sistema multi-agente

**Obiettivo:** specializzare gli agenti e ridurre uso inutile di modelli costosi.

### Agenti consigliati

#### 5.1 Supervisor / Intent Agent
Decide quale agente usare, applica policy di sicurezza, chiede conferma e produce decisioni strutturate in una singola chiamata quando serve.

**Motivazione:** evita che ogni agente decida autonomamente azioni rischiose e riduce latenza rispetto a classificatore + risposta separati.

#### 5.2 Conversation Agent
Risposte rapide, chiarimenti, dialogo naturale.

**Modello:** Cerebras o modello low-latency.  
**Motivazione:** non sprecare Opus/Codex per battute semplici.

#### 5.3 Knowledge Agent
Ricerca nella KB, sintesi, citazioni.

**Motivazione:** separa memoria personale da conversazione generica.

#### 5.4 Coding Agent
Scrive/modifica codice, legge repository, esegue test.

**Modello/harness:** Codex operativo o Pi/pi-agent via RPC/SDK; Claude Opus per review/architettura.  
**Motivazione:** il coding richiede strumenti filesystem, capacità di patch, sessioni persistenti e controllo dei tool. Pi può essere utile come harness specializzato, mentre Opus non va sprecato per micro-task.

#### 5.5 Research Agent
Web search, lettura fonti, sintesi citata.

**Motivazione:** web e KB sono due problemi diversi. Il web richiede verifica fonti.

#### 5.6 Local Actions Agent
Apre app, YouTube, Spotify, browser, file.

**Motivazione:** azioni locali devono essere whitelistate, non generate liberamente.

#### 5.7 Email/Calendar Agent
Legge Gmail/Calendar, prepara bozze, propone agenda.

**Motivazione:** area sensibile; invio e modifiche calendario richiedono conferma.

#### 5.8 Memory/State Agent
Aggiorna `state/*.md`, task, commissioni, preferenze.

**Motivazione:** separa memoria persistente da output conversazionale.

### Output atteso

- Ogni richiesta passa dal Supervisor.
- Ogni agente ha strumenti e limiti chiari.
- Modelli costosi usati solo quando servono.

---

## Fase 6 — Web, YouTube e Spotify

**Obiettivo:** Jarvis deve aprire, cercare e navigare servizi comuni.

### YouTube

Step 1:

- [ ] Tool `youtube_search(query)` che apre:
  `https://www.youtube.com/results?search_query=<query>`

Step 2:

- [ ] Con Playwright, leggere risultati e proporre:
  “Ho trovato questi 3 video. Quale apro?”

### Spotify

Step 1:

- [ ] Aprire Spotify da whitelist.
- [ ] Cercare via URL/browser se sufficiente.

Step 2:

- [ ] Integrare Spotify Web API:
  - search;
  - play;
  - pause;
  - next;
  - device selection.

### Web research

- [ ] Tool `web_search(query)`.
- [ ] Lettura pagine rilevanti.
- [ ] Risposta con fonti.
- [ ] Salvataggio appunti solo dopo conferma.

### Motivazione
Aprire siti è semplice; fare ricerca utile richiede parsing, selezione fonti e sintesi. Conviene implementare in due livelli: prima apertura rapida, poi navigazione intelligente.

---

## Fase 7 — Coding avanzato

**Obiettivo:** Jarvis deve poter scrivere codice davvero, non solo suggerirlo.

### Task

- [ ] Comando vocale: “modifica questo progetto…” → passa a Coding Agent.
- [ ] Coding Agent crea piano.
- [ ] Richiede conferma prima di modifiche ampie.
- [ ] Applica patch.
- [ ] Esegue test/lint.
- [ ] Riassume modifiche.
- [ ] Salva note in diario/handoff se richiesto.

### Modelli

- Codex: implementazione e patch.
- Claude Opus: architettura, debugging difficile, review.
- Modello veloce: spiegazione breve all’utente.

### Motivazione
Il coding operativo richiede accesso controllato a filesystem e shell. Un agente vocale puro non basta.

---

## Fase 8 — Routine personali e automazioni

**Obiettivo:** Jarvis diventa proattivo ma controllato.

### Task

- [ ] Routine mattutina:
  - Gmail;
  - Calendar;
  - commissioni;
  - task;
  - meteo/web se utile;
  - briefing parlato.
- [ ] Routine serale:
  - cosa è stato fatto;
  - cosa rimane;
  - priorità domani.
- [ ] Desk staging:
  - apri app utili;
  - prepara tab/browser;
  - mostra briefing.

### Motivazione
Il valore reale di Jarvis non è solo rispondere, ma preparare il contesto operativo della giornata.

---

## Fase 9 — Sicurezza e permessi

**Obiettivo:** evitare azioni accidentali o pericolose.

### Classi di rischio

| Classe | Esempi | Conferma |
|---|---|---|
| Lettura | file, KB, email | No |
| Locale reversibile | apri Chrome, Spotify | No o conferma leggera |
| Scrittura locale | modifica file/codice | Conferma se rilevante |
| Mondo esterno | invia email, pubblica, paga | Conferma obbligatoria |
| Distruttiva | cancella, sovrascrive, revoca | Conferma forte |

### Task

- [x] Implementare policy engine base (`core/senku_core/policy.py`).
- [ ] Conferma vocale standard: Senku ripete azione e aspetta “Confermo”.
- [x] Log strutturato dei turni API/CLI e delle decisioni.
- [x] Modalità dry-run.
- [ ] Disabilitare strutturalmente tool Gmail di invio nei contesti autonomi.

### Motivazione
Più Jarvis diventa potente, più la sicurezza deve essere strutturale, non solo affidata al prompt.

---

## Fase 10 — UI/Dashboard

**Obiettivo:** creare dashboard solo quando il motore funziona.

### Task

- [ ] Dashboard che legge stato e log da Jarvis Core.
- [ ] Pannelli:
  - stato agenti;
  - briefing;
  - task;
  - ultima conversazione;
  - azioni recenti;
  - health check modelli/tool.
- [ ] Nessuna logica critica nella UI.

### Motivazione
La dashboard è utile, ma non deve guidare l’architettura. Prima il motore, poi la faccia.

---

## 6. Sequenza consigliata immediata

Ordine operativo consigliato:

1. **Fix router attuale**
   - Intent Agent a singola chiamata;
   - fast-path deterministici per YouTube/app/Spotify;
   - retry 429;
   - fuzzy matching app/tool;
   - messaggi vocali su errore.

2. **Benchmark STT + normalizzazione**
   - dataset 50–100 frasi reali;
   - confronto Whisper/faster-whisper/Parakeet/ElevenLabs Scribe;
   - normalizzatore comandi e alias.

3. **Creare Senku Core API minimale**
   - `/turn`, `/ask`, `/route`, `/open_app`, `/health`.

4. **Collegare ElevenLabs Agent a Senku Core**
   - validare se può diventare voice layer principale.

5. **Costruire Knowledge Agent RAG**
   - Obsidian in sola lettura;
   - citazioni fonti.

6. **Aggiungere Research Agent e YouTube/Spotify tools**

7. **Integrare Pi/pi-agent per coding/research specializzati, se conviene**

8. **Formalizzare sistema multi-agente**

9. **Solo dopo: dashboard**

---

## 7. Decisioni da prendere con Alessandro

1. **Jarvis Core in Python/FastAPI o TypeScript?**  
   Raccomandazione: Python/FastAPI.

2. **ElevenLabs Agent come voice layer principale?**  
   Raccomandazione: sì, se supporta bene tool/webhook verso backend locale.

3. **Vector DB per Knowledge Base?**  
   Raccomandazione iniziale: Chroma o LanceDB locale.

4. **Quanto potere dare alle azioni locali senza conferma?**  
   Raccomandazione: aprire app e ricerche semplici senza conferma; mondo esterno sempre con conferma.

5. **Claude Opus 4.8 quando usarlo?**  
   Raccomandazione: solo per architettura, review, ragionamento difficile. Non per ogni turno vocale.

6. **Intent Agent: Haiku, Sonnet, Cerebras o modello locale?**  
   Raccomandazione: test comparativo su latenza/costo/accuratezza. Haiku/Sonnet per robustezza, Cerebras per velocità, fast-path deterministico quando possibile.

7. **Fine-tuning STT sulla voce di Alessandro?**  
   Raccomandazione: non subito. Prima benchmark + normalizzazione + modello migliore. Fine-tuning solo se il command success rate resta insufficiente.

---

## 8. Rischi principali

### Rischio 1 — Monolite ingestibile
Se tutto viene messo in un unico agente, diventa difficile capire errori, costi e permessi.

**Mitigazione:** architettura multi-agente con tool registry.

### Rischio 2 — Latenza
Troppe chiamate modello per ogni frase rendono Jarvis lento.

**Mitigazione:** router efficiente, cache, modelli veloci, chiamate aggregate.

### Rischio 3 — Allucinazioni sulla Knowledge Base
Jarvis potrebbe inventare risposte personali.

**Mitigazione:** RAG con citazioni e “non lo so” quando manca fonte.

### Rischio 4 — Sicurezza
Azioni email/social/pagamenti sono rischiose.

**Mitigazione:** conferma vocale obbligatoria + tool disabilitati nei contesti autonomi.

### Rischio 5 — Dipendenza da provider
ElevenLabs/Cerebras/Claude/Codex possono cambiare limiti o prezzi.

**Mitigazione:** backend modulare e fallback locali.

---

## 9. Definizione di “Senku v1”

Senku v1 è completo quando:

- [ ] puoi parlargli naturalmente;
- [ ] risponde a voce in modo fluido;
- [ ] conosce la tua knowledge base con fonti;
- [ ] legge email/calendar e prepara briefing;
- [ ] apre Chrome, YouTube, Spotify e cerca contenuti;
- [ ] può delegare coding a Codex/Claude;
- [ ] aggiorna `state/*.md` quando serve;
- [ ] non esegue azioni verso il mondo senza conferma;
- [ ] ha log e fallback quando qualcosa fallisce.

---

## 10. Nota finale di direzione

La scelta migliore non è “ElevenLabs o Senku”, “Codex o Claude”, “locale o cloud”.

La scelta migliore è:

```text
ElevenLabs per la voce,
Senku Core per controllo e stato,
Intent Agent leggero per routing/tool-call,
Codex/Claude/Cerebras/Pi come cervelli o harness specializzati,
RAG locale per la knowledge base,
tool sicuri per agire.
```

Questo è più ambizioso di un agente vocale standard, ma anche molto più potente e realistico per l’obiettivo: un vero assistente personale operativo.
