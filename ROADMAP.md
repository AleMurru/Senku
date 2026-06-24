# ROADMAP — Progetto Jarvis

> Assistente AI personale di Alessandro: supervisione lavoro/automazioni, studio, ricerca, organizzazione giornate.
> Questo file è la **traccia unica** del progetto: cosa è fatto, cosa manca, in quale ordine. Aggiornarlo a ogni avanzamento.
> Dettaglio cronologico delle sessioni: vedi `Diario_di_lavoro.md`. Spec comportamentale: `AGENTS.md`.

**Ultimo aggiornamento:** 2026-06-22

> **DOVE SIAMO ORA (per chi riparte):** corsia voce completa + **ROUTER a 3 classi** (`bin/jarvis-router.ps1`): `chat`→cervello veloce, `read`→Codex read-only (parla il risultato), `action`→apre app dalla whitelist `config/apps.json` via Start-Process. Validato via testo; **da validare dal vivo col mic** (incl. gate di conferma vocale).
> **PROSSIMO BLOCCO (scegliere con l'utente):** (A) **azioni-mondo via connettore** (invio mail/eventi) con gate di conferma vocale — IRREVERSIBILI; (B) **wake word** ("Jarvis…", componente Python in conda env 3.12). Prima di tutto: TEST LIVE col microfono.
> Handoff di consegna più recente: `handoffs/handoff_2026-06-22_1341_jarvis-corsia-voce.md`. Metodo di lavoro: batch pre-autorizzati + punti-decisione anticipati.

---

## 1. Principi guida (NON derogabili)

- **Due corsie di latenza**, esigenze opposte, NON servibili dallo stesso modello:
  - **Corsia VELOCE (conversazione)** → modello veloce (locale Ollama o cloud Cerebras). Chiacchiera, legge lo stato, instrada. Obiettivo < 3s.
  - **Corsia PESANTE (task/azioni)** → Codex headless (gpt-5.5). Mail, triage, ricerca, ragionamento, azioni reali. ~11s accettabili.
- **L'intelligenza vive in Codex + strumenti + stato**, NON nel modello che chiacchiera. Il modello veloce è un front-end, non il cervello.
- **Conferma sempre prima** di azioni verso il mondo (invio mail, social, pagamenti). In headless: solo lettura e bozze.
- **Costruire a strati verticali testabili**, dal motore verso la UI. La dashboard (`jarv3.png`) è l'ultima cosa, non la prima.
- **Anti-allucinazione**: temperature bassa + prompt che impone "se non sai, dillo"; il modello veloce non è fonte di conoscenza.
- **Segreti** solo in `.env` (gitignored), MAI in `.env.example` o nel codice.

---

## 2. Architettura (a colpo d'occhio)

```
  [ Tu parli ]  --STT-->  [ testo ]
                              |
                   +----- ROUTER -----+
                   |                  |
          conversazione/stato      task pesante / azione
                   |                  |
        CORSIA VELOCE            CORSIA PESANTE
     (Ollama o Cerebras)        (Codex exec, gpt-5.5)
                   |                  |
                   +----- testo ------+
                              |
                        speak.ps1 (ElevenLabs TTS)  --> [ Jarvis parla ]
```

Componenti chiave:
- `bin/jarvis.ps1` — launcher corsia pesante (Codex): `-Task` (read-only), `-Agent <nome>` (subagent), `-Ask` (Codex+voce), interattivo.
- `bin/jarvis-chat.ps1` — launcher corsia veloce: `-Backend ollama|cerebras`, `-Ask`, `-Warm`. Inietta `state/*.md`, persona Jarvis, output→voce.
- `voice/speak.ps1` — TTS ElevenLabs.
- `agents/daily-triage.md` — subagent che fonde Gmail + commissioni → `briefing.md`.
- `state/` — stato persistente (`commissioni.md`, `tasks.md`): la fonte di verità sugli impegni.
- Codex CLI: `C:\Users\aless\AppData\Local\OpenAI\Codex\bin\codex.exe` (gpt-5.5, auth = abbonamento ChatGPT). Config `~/.codex/config.toml`.

---

## 3. FATTO ✅

- [x] **Scaffold progetto** — `AGENTS.md`, `state/`, `bin/jarvis.ps1`, `.gitignore`, `.env.example`.
- [x] **Strato 1 — Motore Codex headless** — `codex exec` legge AGENTS.md, risponde IT, legge vault Obsidian, legge Gmail, prepara bozze senza inviare. Regola sicurezza validata.
  - Gmail abilitato via `[plugins."gmail@openai-curated"] enabled=true` in `config.toml` (NON via override `-c`). Backup: `config.toml.jarvis-bak`.
- [x] **Strato 2 (parziale) — Subagent Daily Triage** — `agents/daily-triage.md` + modalità `-Agent`. Genera `briefing.md` da Gmail + `commissioni.md`. `commissioni.md` popolato (4 voci, DA VERIFICARE da Alessandro).
- [x] **Voce OUTPUT (TTS)** — `voice/speak.ps1` (ElevenLabs, voce George provvisoria). `jarvis.ps1 -Ask` risponde a voce.
- [x] **Corsia veloce — scelta architetturale risolta** — NON Codex (cold-start strutturale ~11-16s), NON API OpenAI a pagamento (auth = abbonamento ChatGPT). → modello veloce dedicato.
- [x] **`bin/jarvis-chat.ps1` dual-backend** — `ollama` (qwen2.5:7b locale, ~0,6s a caldo) e `cerebras` (cloud, OpenAI-compatibile). Persona + stato iniettato + voce + mitigazioni anti-allucinazione (temp 0.15, prompt).

---

## 4. IN CORSO / BLOCCHI 🟡

- [ ] **Scelta del modello della corsia veloce** — il 7B locale allucina troppo. Confronto in corso:
  - [x] **Cerebras (opzione preferita) FUNZIONA**: key in `.env`, backend testato — `gpt-oss-120b`, ~1,2-1,9s, legge lo stato correttamente. Fix encoding applicato (decodifica risposta UTF-8 + normalizzazione spazi unicode) per non sporcare il TTS.
  - [in corso] **Test Qwen3.5-9B locale** (`qwen3.5:9b`, 6.6GB) — download in corso. Al termine: confronto vs qwen2.5:7b/Cerebras su compiti reali. Serve solo come fallback offline; l'opzione di default resta Cerebras.
- [ ] **Verifiche pendenti a basso costo**:
  - [ ] Ritest Google Calendar dopo RIAVVIO app Desktop Codex (connettore non espone ancora i tool).
  - [ ] Far validare ad Alessandro le 4 voci in `state/commissioni.md`.

---

## 5. DA FARE ⬜ (in ordine di priorità)

### Priorità ALTA — completare la corsia voce
- [x] **STT (input) FATTO** — whisper.cpp locale (v1.9.1, modello `ggml-base` multilingue) + cattura mic via ffmpeg/DirectShow. `stt/listen.ps1` (registra→trascrive, `-FromWav` per test). Trascrizione ~1,2s su CPU, accurata in IT. **Loop vocale completo** in `bin/jarvis-voice.ps1` (ascolta→Cerebras→voce): round-trip ascolto+cervello ~2,1s.
- [x] **VAD / fine-frase automatica FATTO** — `stt/listen.ps1` (default VAD): registrazione continua con ffmpeg `silencedetect` che si ferma dopo ~1s di silenzio post-parlato (cap a `MaxSeconds`). `-NoVad` per durata fissa. *Da validare dal vivo col mic.*
- [x] **Conversazione continua + memoria FATTO** — `bin/jarvis-loop.ps1`: ciclo ascolta→risponde→riascolta, esci a voce ("esci/stop/basta"). Multi-turno via `jarvis-chat.ps1 -HistoryFile` (ricorda i turni; testato: ricorda "Pixel"). Fix encoding console (UTF-8) per il display.
- [ ] **Wake word + barge-in** — attivazione a parola chiave ("Jarvis...") e possibilità di interrompere Jarvis mentre parla.
- [x] **Router corsia-pesante (chat/read/action) FATTO** — `bin/jarvis-router.ps1` si infila tra loop e cervello. Classifica con Cerebras (`reasoning_effort=low`, max_tokens 30, prompt conciso senza few-shot): `chat`→`jarvis-chat.ps1`; `read`→filler vocale + `jarvis.ps1 -Ask` (Codex read-only) + pronuncia + history condivisa; `action`→apre app da whitelist `config/apps.json` via `Start-Process` (sopravvive: NON figlia di Codex). Sicurezza: niente comandi arbitrari (l'LLM sceglie solo una chiave del registro); gate `Confirm-Action` (vocale, riutilizzabile) attivo solo su app con `confirm:true` e in futuro sulle azioni irreversibili. Limite noto: free tier Cerebras → 429 sotto raffica (degrada a chat, ora con warning). **Da validare dal vivo col mic** (loop + lettura reale + apertura app + conferma vocale).
- [ ] **(Opz.) STT più accurato su GPU** — modello `base` confermato come scelta attuale: ~1,4s su CPU e Cerebras (120B) compensa gli errori di trascrizione (verificato nel test dal vivo). `small` su CPU è troppo lento (~4s, sfora i 3s). Per avere `small` accurato E veloce serve la GPU, MA la RTX 5060 è Blackwell (sm_120) → la build `cublas-12.4` non basta, serve CUDA 12.8+ (possibile build da sorgente). Affrontare solo se/quando l'accuratezza STT diventa un problema reale; riscaricare `ggml-small.bin` da HuggingFace al momento.
- [ ] **Warm-on-boot** — lanciare `jarvis-chat.ps1 -Warm` all'avvio (solo backend ollama, per il fallback) per evitarne il cold-load.

### Priorità MEDIA — robustezza e autonomia
- [ ] **Indurire il no-send (strutturale)** — prima di qualsiasi routine autonoma. Soluzione trovata: in `config.toml` disattivare i tool di invio: `[apps.gmail.tools."send_email"] enabled = false` (idem `send_draft`, `create_draft`); tenere i tool di lettura. (Il sandbox read-only NON basta: non blocca i tool dei connettori.)
- [ ] **Strato 3 — Routine mattutina** (cron) → `briefing.md` (executive briefing) + desk-staging. Dopo aver indurito il no-send.
- [ ] **Google Calendar** integrato nel Daily Triage (sblocco dopo autorizzazione connettore).

### Priorità BASSA — cosmesi e integrazioni extra
- [ ] **Strato 5 — Dashboard** (mockup `jarv3.png`) che legge lo stato/JSON prodotti dal motore.
- [ ] **Customizzazione voce** ElevenLabs (voce italiana nativa, richiede piano a pagamento).
- [ ] **Integrazioni parcheggiate**: RevenueCat, Buffer (social), HeyGen (avatar), trigger doppio-clap.

---

## 6. Gotcha tecnici da ricordare (per non rifare errori)

- `codex exec`: prompt via **stdin** (come argomento si appende); serve `--skip-git-repo-check`; `-a`/`--search` sono SOLO top-level (non in exec); `-o <file>` cattura solo il messaggio finale pulito.
- I connettori collegati nell'app Desktop NON sono visti da `codex exec` finché non abilitati in `config.toml`. L'override `-c` NON abilita i plugin.
- Cold-start `codex exec` ~11-16s strutturale (init + ~16k token di system/tool-schemas + reasoning), non riducibile col tuning → mai per la conversazione.
- PS 5.1: inviare il body JSON come **byte UTF-8** (gli accenti rompono il JSON); leggere i file con `-Encoding UTF8`.
- In Git Bash `python` punta all'alias Microsoft Store e fallisce → usare PowerShell.
- Cerebras: `llama-3.3-70b` e `qwen-3-32b` DEPRECATI → default `gpt-oss-120b`. Free tier 1M token/giorno.
